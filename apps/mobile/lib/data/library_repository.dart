import 'dart:async';
import 'dart:convert';
import 'dart:typed_data';
import 'package:http/http.dart' as http;
import '../contracts/library_models.g.dart';
import '../domain/course.dart';
import '../domain/court_fee.dart';
import '../domain/forum.dart';
import '../domain/limits.dart';
import 'sse.dart';

export 'sse.dart' show SseEvent;

/// A 503's detail in words (D-364): when the models are down the server says which, and nothing stands in for them.
String unavailableMessage(Map detail) {
  final message = '${detail['message'] ?? 'The service is not available right now.'}';
  return detail['code'] == 'MODELS_UNAVAILABLE' && detail['model'] != null ? '$message Down: ${detail['model']}.' : message;
}

class LibraryFailure implements Exception {
  final String message;
  final bool offline;
  final bool refreshRequired;
  final bool modelsDown;   // D-364: the GPU models are down; an outcome said plainly, not a failure of the page
  const LibraryFailure(
    this.message, {
    this.offline = false,
    this.refreshRequired = false,
    this.modelsDown = false,
  });
  @override
  String toString() => message;
}

/// Network-only preview. No unsigned cache masquerades as the future offline pack.
class LibraryRepository {
  final http.Client _client;
  final String baseUrl;
  LibraryRepository(this._client, this.baseUrl);

  /// A read that meets a dropped or refused connection is tried again twice, after 0.4 s and 1.2 s, before the
  /// reader is told the library cannot be reached: a server restart or a network blip should not end a reading
  /// (18 Nov 2026). Only connection failures are retried -- a 4xx/5xx answer or a timeout is reported at once.
  Future<Map<String, dynamic>> _get(String path, Map<String, String> query) async {
    const waits = [Duration(milliseconds: 400), Duration(milliseconds: 1200)];
    for (var attempt = 0;; attempt++) {
      try {
        return await _getOnce(path, query);
      } on LibraryFailure catch (e) {
        if (!e.offline || attempt >= waits.length) rethrow;
        await Future<void>.delayed(waits[attempt]);
      }
    }
  }

  Future<Map<String, dynamic>> _getOnce(
    String path,
    Map<String, String> query,
  ) async {
    try {
      final response = await _client
          .get(Uri.parse('$baseUrl$path').replace(queryParameters: query))
          .timeout(const Duration(seconds: 18));
      if (response.statusCode == 404 && path.startsWith('/v1/precedent/judgments/')) {
        // a judgment decided after the research date did not exist on that day (D-184)
        throw const LibraryFailure(
          'This judgment was not decided on or before the chosen date, or is no longer held. Change the date or return to the list.',
        );
      }
      if (response.statusCode == 404) {
        throw const LibraryFailure(
          'This revision is no longer available. Return to the library to find the current record.',
        );
      }
      if (response.statusCode == 503 || response.statusCode == 429) {   // 429: too many requests, said as it is (D-467)
        // D-364: the judgment search says when its GPU models are down (D-416); nothing stands in for them
        Object? decoded;
        try {
          decoded = jsonDecode(utf8.decode(response.bodyBytes));
        } on FormatException {
          decoded = null;
        }
        if (decoded is Map && decoded['detail'] is Map) {
          throw LibraryFailure(unavailableMessage(decoded['detail'] as Map),
              modelsDown: (decoded['detail'] as Map)['code'] == 'MODELS_UNAVAILABLE');
        }
      }
      if (response.statusCode == 400 && query.containsKey('after')) {
        throw const LibraryFailure(
          'This list has expired. Refresh to continue.',
          refreshRequired: true,
        );
      }
      if (response.statusCode != 200) {
        throw const LibraryFailure(
          'The library could not complete this request. Please try again.',
        );
      }
      return jsonDecode(utf8.decode(response.bodyBytes))
          as Map<String, dynamic>;
    } on TimeoutException {
      throw const LibraryFailure(
        'The library is taking longer than expected. Please try again.',
      );
    } on http.ClientException {
      throw const LibraryFailure(
        'The server cannot be reached. An offline law pack is not installed.',
        offline: true,
      );
    } on FormatException {
      throw const LibraryFailure('The server returned an unreadable response.');
    }
  }

  Future<InstrumentPage> instruments({
    required String asOf,
    String q = '',
    String jurisdiction = '',
    String kind = '',
    String? after,
  }) async => InstrumentPage.fromJson(
    await _get('/v1/law/instruments', {
      'as_of': asOf,
      'q': q,
      'jurisdiction': jurisdiction,
      'kind': kind,
      if (after != null) 'after': after,
    }),
  );
  Future<InstrumentResult> instrument(String id, String asOf) async =>
      InstrumentResult.fromJson(
        await _get('/v1/law/instruments/$id', {'as_of': asOf}),
      );
  Future<NodePage> children(
    String id,
    String asOf, {
    String? parent,
    String? after,
  }) async => NodePage.fromJson(
    await _get('/v1/law/instruments/$id/children', {
      'as_of': asOf,
      if (parent != null) 'parent': parent,
      if (after != null) 'after': after,
    }),
  );
  Future<ProvisionResult> provision(String id, String asOf) async =>
      ProvisionResult.fromJson(
        await _get('/v1/law/provisions/$id', {'as_of': asOf}),
      );

  /// A page of a law's served sections, in printed order (the law page's lazy list).
  /// Every served section in printed order; with [find], only those it names: a number or words (D-468).
  Future<SectionPage> sections(String id, String asOf, {String territory = '', String find = '', String? after}) async =>
      SectionPage.fromJson(
        await _get('/v1/law/instruments/$id/sections', {
          'as_of': asOf,
          'limit': '40',
          if (find.isNotEmpty) 'q': find,
          if (territory.isNotEmpty) 'territory': territory,
          if (after != null) 'after': after,
        }),
      );

  /// The home page's editorial collection of most-consulted laws.
  Future<CollectionPage> popular(String asOf) async =>
      CollectionPage.fromJson(await _get('/v1/law/collections/popular', {'as_of': asOf}));

  /// Laws dealing with a subject ('robbery', 'bail'), from section headings, with the units that say it (D-075).
  Future<SubjectPage> subjectSearch(String q, String asOf, {String jurisdiction = '', String kind = ''}) async =>
      SubjectPage.fromJson(await _get('/v1/law/search', {
        'q': q,
        'as_of': asOf,
        if (jurisdiction.isNotEmpty) 'jurisdiction': jurisdiction,
        if (kind.isNotEmpty) 'kind': kind,
      }));

  /// The units either side of [id] in its law's printed order, at [asOf] in [territory].
  Future<Neighbours> neighbours(String id, String asOf, {String territory = ''}) async => Neighbours.fromJson(
        await _get('/v1/law/provisions/$id/neighbours', {
          'as_of': asOf,
          if (territory.isNotEmpty) 'territory': territory,
        }),
      );

  /// The Constitution and the texts around it, grouped by how they relate (D-070).
  Future<ConstitutionPage> constitution(String asOf) async =>
      ConstitutionPage.fromJson(await _get('/v1/law/collections/constitution', {'as_of': asOf}));

  /// Pakistan's heritage law region by region, and questions answered by sections (D-077).
  Future<HeritagePage> heritage(String asOf) async =>
      HeritagePage.fromJson(await _get('/v1/law/collections/heritage', {'as_of': asOf}));

  // ------------------------------------------------------------------------------------------ precedent (D-184)
  // Network-required content (docs/08: precedent and judgments have no offline substitute). Every read carries the
  // research date: a judgment decided after it did not exist on that day and is never returned.

  /// Every recorded court, with how many of its judgments are held and the years they span.
  Future<CourtsPage> courts() async => CourtsPage.fromJson(await _get('/v1/precedent/courts', {}));

  /// A court's judgments, newest first, undated last; [after] is the previous page's cursor.
  Future<JudgmentList> courtJudgments(String court, String asOf, {String? after}) async =>
      JudgmentList.fromJson(await _get('/v1/precedent/courts/$court/judgments', {
        'as_of': asOf,
        'limit': '20',
        if (after != null) 'after': after,
      }));

  /// One judgment: its text with withheld names replaced, the laws it cites and the cases around it.
  Future<JudgmentPage> judgment(String id, String asOf) async =>
      JudgmentPage.fromJson(await _get('/v1/precedent/judgments/$id', {'as_of': asOf}));

  /// Later judgments that cite this one's case.
  Future<JudgmentList> citedBy(String id, String asOf) async =>
      JudgmentList.fromJson(await _get('/v1/precedent/judgments/$id/cited-by', {'as_of': asOf, 'limit': '20'}));

  /// What the courts above did with this judgment's case, as far as the corpus holds.
  Future<HistoryPage> history(String id, String asOf) async =>
      HistoryPage.fromJson(await _get('/v1/precedent/judgments/$id/history', {'as_of': asOf}));

  /// The judgment's stored, verified summary and its records (D-293). Reading never generates one: its state says
  /// whether one is held, being prepared, or could not be shown.
  Future<SummaryPage> summary(String id, String asOf) async =>
      SummaryPage.fromJson(await _get('/v1/precedent/judgments/$id/summary', {'as_of': asOf}));

  /// The decisions citing a section ([scope] 'provision') or a whole law ([scope] 'instrument'), [order] 'recent'
  /// (newest first) or 'relevant' (those construing it first, D-161), [offset] for the next page.
  Future<CitingPage> citing(String scope, String id, String asOf,
          {String order = 'recent', int offset = 0, int limit = 20}) async =>
      CitingPage.fromJson(await _get(
        scope == 'instrument' ? '/v1/law/instruments/$id/judgments' : '/v1/law/provisions/$id/judgments',
        {'as_of': asOf, 'order': order, 'limit': '$limit', if (offset > 0) 'offset': '$offset'},
      ));

  Future<Map<String, dynamic>> _post(String path, Map<String, Object?> body, Duration timeout) async {
    try {
      final response = await _client
          .post(Uri.parse('$baseUrl$path'), headers: {'Content-Type': 'application/json'}, body: jsonEncode(body))
          .timeout(timeout);
      final decoded = response.bodyBytes.isEmpty ? <String, dynamic>{} : jsonDecode(utf8.decode(response.bodyBytes));
      if ((response.statusCode == 503 || response.statusCode == 429) && decoded is Map && decoded['detail'] is Map) {
        throw LibraryFailure(unavailableMessage(decoded['detail'] as Map),
            modelsDown: (decoded['detail'] as Map)['code'] == 'MODELS_UNAVAILABLE');
      }
      if (response.statusCode == 422 && decoded is Map && decoded['detail'] is Map && decoded['detail']['message'] is String) {
        throw LibraryFailure(decoded['detail']['message'] as String);      // two dates that cannot both be true
      }
      if (response.statusCode != 200) {
        throw const LibraryFailure('The library could not complete this request. Please try again.');
      }
      return decoded as Map<String, dynamic>;
    } on TimeoutException {
      throw const LibraryFailure('This is taking longer than expected. Please try again.');
    } on http.ClientException {
      throw const LibraryFailure('The library cannot be reached. Check the connection and try again.', offline: true);
    }
  }

  // ------------------------------------------------------------------- the court fee (docs/06 §8, D-476)
  Future<List<FeeKind>> feeKinds() async => FeeKind.list(await _get('/v1/court-fee/kinds', {}));

  Future<CourtFee> courtFee(String kind, String area, String amount) async => CourtFee.fromJson(
      await _post('/v1/court-fee', {'kind': kind, 'area': area, if (amount.isNotEmpty) 'amount': amount}, const Duration(seconds: 20)));

  // ------------------------------------------------------------------- where to go (docs/06 §8, D-477)
  Future<List<TroubleGroup>> troubles() async => troubleGroups(await _get('/v1/forum/troubles', {}));

  Future<ForumAnswer> place(String trouble, String area) async => ForumAnswer.fromJson(await _get('/v1/forum', {'trouble': trouble, 'area': area}));

  // ------------------------------------------------------------------- how a case goes (docs/06 §10, D-495)
  Future<List<CourseAbout>> courses() async => coursesOf(await _get('/v1/courses', {}));

  Future<Course> course(String key, String area) async => Course.fromJson(await _get('/v1/courses/$key', {'area': area}));

  // ------------------------------------------------------------------- time limits (docs/06 §7)

  Future<List<LimitGroup>> limitSituations() async => LimitGroup.list(await _get('/v1/limitation/situations', {}));

  Future<LimitCases> limitCases(String area, {String about = '', String q = ''}) async =>
      LimitCases.fromJson(await _get('/v1/limitation/cases', {'area': area, if (about.isNotEmpty) 'situation': about else 'q': q}));

  /// The last day, as the law stands today. The dates say what happened to a person: they go in the body, never in an address,
  /// and nothing keeps them.
  Future<LastDay> limitLastDay(String id, String area, Map<String, String> dates) async =>
      LastDay.fromJson(await _post('/v1/limitation/last-day', {'provision_id': id, 'area': area, ...dates}, const Duration(seconds: 20)));

  /// The combined law search (D-179, D-334): lexical BM25, the dense space and the citation path, fused and reranked
  /// by L3, most relevant first. Discovery, not an answer.
  Future<SearchPage> lawSearch(String q, String asOf, {String territory = '', int limit = 10}) async =>
      SearchPage.fromJson(await _post('/v1/search', {'q': q, 'as_of': asOf, 'territory': territory, 'limit': limit},
          const Duration(seconds: 40)));

  /// A grounded answer (D-334): the gate, then the writer, then the checks; an abstention comes back as one. The
  /// writer is a 35B model, so this waits up to ten minutes.
  Future<Map<String, dynamic>> answer(String q, String asOf,
          {String territory = '', String readingLevel = 'citizen', String language = 'en', Map<String, Object?>? followUp}) =>
      _post('/v1/answers', {
        'q': q, 'as_of': asOf, 'territory': territory, 'reading_level': readingLevel, 'language': language,
        if (followUp != null) 'follow_up': followUp,
      }, const Duration(minutes: 10));

  /// Whether a spoken question can be written down now (D-437). No reply means no: the reader types, as before.
  Future<bool> speechAvailable() async {
    try {
      final r = await _client.get(Uri.parse('$baseUrl/v1/speech')).timeout(const Duration(seconds: 12));
      return r.statusCode == 200 && (jsonDecode(r.body) as Map)['available'] == true;
    } on Exception {
      return false;
    }
  }

  /// The words in a recording, '' when nobody spoke. They are for the reader to check: nothing is asked or searched.
  Future<String> spokenWords(Uint8List recording, String kind) async {
    final http.Response r;
    try {
      r = await _client.post(Uri.parse('$baseUrl/v1/speech'), headers: {'Content-Type': kind}, body: recording)
          .timeout(const Duration(seconds: 40));
    } on TimeoutException {
      throw const LibraryFailure('This is taking longer than expected. Please try again, or type your question.');
    } on http.ClientException {
      throw const LibraryFailure('The library cannot be reached. Check the connection and try again.', offline: true);
    }
    Object? body;
    try {
      body = jsonDecode(utf8.decode(r.bodyBytes));
    } on FormatException {
      body = null;
    }
    if (r.statusCode == 200 && body is Map) return '${body['text'] ?? ''}'.trim();
    final detail = body is Map ? body['detail'] : null;
    throw LibraryFailure(detail is Map && detail['message'] != null ? '${detail['message']}'
        : detail is String ? detail : 'Your question could not be taken by voice. Please type it.');
  }

  /// The same answer, step by step as the server takes them (D-358): `scope`, then `found` (the sections that passed
  /// the gate, from the records), `precedent` (what the judgment search found) and `answer` last, the checked
  /// outcome; or `error` if the stream broke after it opened. Nothing the writer wrote arrives before the checks have
  /// passed it. A server without the stream route is asked the plain way and its reply is the one `answer` event.
  /// `followUp` (D-361): {previous, facts: [{question, answer}]}, what the reader asked and said before; the server
  /// retrieves afresh for every turn and nothing of the thread is kept there.
  Stream<SseEvent> answerStream(String q, String asOf,
      {String territory = '', String readingLevel = 'citizen', String language = 'en', Map<String, Object?>? followUp}) async* {
    final body = {
      'q': q, 'as_of': asOf, 'territory': territory, 'reading_level': readingLevel, 'language': language,
      if (followUp != null) 'follow_up': followUp,
    };
    final http.StreamedResponse response;
    try {
      final req = http.Request('POST', Uri.parse('$baseUrl/v1/answers/stream'))
        ..headers['Content-Type'] = 'application/json'
        ..headers['Accept'] = 'text/event-stream'
        ..body = jsonEncode(body);
      response = await _client.send(req).timeout(const Duration(minutes: 2));
    } on TimeoutException {
      throw const LibraryFailure('This is taking longer than expected. Please try again.');
    } on http.ClientException {
      throw const LibraryFailure('The library cannot be reached. Check the connection and try again.', offline: true);
    }
    if (response.statusCode == 404 || response.statusCode == 405) {
      await response.stream.drain<void>();
      yield SseEvent('answer',
          await answer(q, asOf, territory: territory, readingLevel: readingLevel, language: language, followUp: followUp));
      return;
    }
    if (response.statusCode != 200) {
      final raw = await response.stream.bytesToString();
      Object? decoded;
      try {
        decoded = raw.isEmpty ? null : jsonDecode(raw);
      } on FormatException {
        decoded = null;
      }
      if ((response.statusCode == 503 || response.statusCode == 429) && decoded is Map && decoded['detail'] is Map) {
        throw LibraryFailure(unavailableMessage(decoded['detail'] as Map),
            modelsDown: (decoded['detail'] as Map)['code'] == 'MODELS_UNAVAILABLE');
      }
      throw const LibraryFailure('The library could not complete this request. Please try again.');
    }
    // yield* and handlers, not a loop: stopping the answer closes the connection at once (D-436)
    var ended = false;
    yield* parseSse(sseLines(response.stream)).timeout(const Duration(minutes: 10)).transform(StreamTransformer.fromHandlers(
        handleData: (e, sink) {
          if (e.event == 'answer' || e.event == 'error') ended = true;
          sink.add(e);
        },
        handleError: (e, trace, sink) => sink.addError(
            switch (e) {
              TimeoutException() => const LibraryFailure('This is taking longer than expected. Please try again.'),
              http.ClientException() =>
                const LibraryFailure('The connection was lost before the answer arrived. Please try again.', offline: true),
              _ => e,
            },
            trace),
        handleDone: (sink) {
          if (!ended) sink.addError(const LibraryFailure('The connection was lost before the answer arrived. Please try again.'));
          sink.close();
        }));
  }

  /// Judgments bearing on a question (discovery, not an answer: no gate is passed).
  Future<PrecedentSearchPage> precedentSearch(String q, String asOf, {String court = ''}) async =>
      PrecedentSearchPage.fromJson(await _get('/v1/precedent/search', {
        'q': q,
        'as_of': asOf,
        'limit': '10',
        if (court.isNotEmpty) 'court': court,
      }));

  /// A unit with everything under it, as operative_provision serves it at [asOf] in [territory] (INV-5): one
  /// request for a whole section instead of one per sub-section.
  Future<UnitText> unitText(String id, String asOf, {String territory = ''}) async => UnitText.fromJson(
        await _get('/v1/law/provisions/$id/text', {
          'as_of': asOf,
          if (territory.isNotEmpty) 'territory': territory,
        }),
      );
}
