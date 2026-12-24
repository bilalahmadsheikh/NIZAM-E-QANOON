import 'dart:convert';
import 'package:http/http.dart' as http;

/// Nomosphere runs as its own service (simulation/service); this app only talks to it over HTTP.
/// The default reaches the host machine from an Android emulator.
const nomosphereBaseUrl = String.fromEnvironment('NOMOSPHERE_BASE_URL', defaultValue: 'http://10.0.2.2:8100');

class NomosphereFailure implements Exception {
  final String message;
  const NomosphereFailure(this.message);
  @override
  String toString() => message;
}

class NomosphereTurn {
  final String speaker, text;
  const NomosphereTurn(this.speaker, this.text);
  String get label => switch (speaker) {
        'student' => 'You',
        'state_counsel' => 'State counsel',
        'judge' => 'The Court',
        _ => speaker.replaceAll('_', ' '),
      };
}

class NomosphereClient {
  final http.Client _client;
  final String baseUrl;
  NomosphereClient(this._client, [this.baseUrl = nomosphereBaseUrl]);

  /// The model that will answer, as the service reports it.
  Future<({bool ready, String model, String provider})> status() async {
    final body = await _send(() => _client.get(Uri.parse('$baseUrl/ready')), const Duration(seconds: 20));
    return (
      ready: body['ready'] == true,
      model: '${body['model'] ?? 'unknown'}',
      // D-419: where the model runs ("modal", "kaggle") when the service says, else its provider
      provider: '${body['host'] ?? body['provider'] ?? body['mode'] ?? 'unknown'}',
    );
  }

  Future<String> openHearing() async => '${(await _post('/diaries', {'user_side': 'appellant'}))['diary_id']}';

  /// Replies from the bench and State counsel, and the round the hearing has reached.
  Future<({List<NomosphereTurn> turns, String status})> submit(String diaryId, String text) async {
    final body = await _post('/diaries/$diaryId/turns', {'text': text, 'advance': true});
    final turns = [
      for (final t in (body['new_turns'] as List? ?? const []))
        if (t['speaker'] != 'student') NomosphereTurn('${t['speaker']}', '${t['text']}')
    ];
    return (turns: turns, status: '${(body['diary'] as Map?)?['status'] ?? 'in_hearing'}');
  }

  /// A cited authority in the corpus's own words, or a plain statement that the corpus does not hold it.
  Future<String> authorityText(String id) async {
    final body = await _send(
        () => _client.get(Uri.parse('$baseUrl/cases/ahmed_appeal/authorities/$id/text')), const Duration(minutes: 5));
    return [
      '${body['title']}',
      for (final p in body['passages'] as List? ?? const []) '${p['section']}. ${p['heading']}: "${p['text']}"',
      '${body['notice']}',
    ].join(String.fromCharCode(10));
  }

  /// Authority ids written as [ID] markers in a reply.
  static Set<String> citedIds(Iterable<NomosphereTurn> turns) => {
        for (final turn in turns)
          for (final match in RegExp(r'\[([A-Z]+(?:-[A-Z0-9]+)+)\]').allMatches(turn.text)) match[1]!
      };

  Future<String> verdict(String diaryId) async {
    final body = await _post('/diaries/$diaryId/verdict', const {});
    final verdict = body['verdict'] ?? body;
    return readableVerdict(verdict as Map<String, dynamic>);
  }

  /// The order, the reasons and the service's own review warning, as plain text.
  static String readableVerdict(Map<String, dynamic> verdict) => [
        verdict['order'],
        verdict['explanation'],
        for (final reason in verdict['reasons'] as List? ?? const []) reason['text'],
        verdict['review_status'],
      ].where((part) => part != null && '$part'.isNotEmpty).join(String.fromCharCodes([10, 10]));

  Future<Map<String, dynamic>> _post(String path, Map<String, dynamic> body) => _send(
      () => _client.post(Uri.parse('$baseUrl$path'),
          headers: const {'content-type': 'application/json'}, body: jsonEncode(body)),
      // a checked reply from the model can take minutes
      const Duration(minutes: 12));

  Future<Map<String, dynamic>> _send(Future<http.Response> Function() request, Duration limit) async {
    final http.Response response;
    try {
      response = await request().timeout(limit);
    } catch (_) {
      throw const NomosphereFailure('Nomosphere cannot be reached. Start its service and try again.');
    }
    final decoded = jsonDecode(utf8.decode(response.bodyBytes));
    if (response.statusCode >= 300) {
      final detail = decoded is Map ? decoded['detail'] : null;
      throw NomosphereFailure(detail is String ? detail : 'Nomosphere could not complete the request.');
    }
    return decoded as Map<String, dynamic>;
  }
}
