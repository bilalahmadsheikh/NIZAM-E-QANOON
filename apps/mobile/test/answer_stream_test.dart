import 'dart:convert';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:nizam_app/data/library_repository.dart';
import 'package:nizam_app/data/sse.dart';
import 'package:nizam_app/presentation/chat.dart';
import 'package:nizam_app/presentation/thinking.dart';

/// D-358 (C2): the answer's steps over one stream. The found event is records only; nothing written arrives before
/// the checked answer; a broken stream is a failure, never a partial answer.
String frame(String event, Object data) => 'event: $event\ndata: ${jsonEncode(data)}\n\n';

void main() {
  test('the event-stream reader takes names and JSON data and skips what it cannot read', () async {
    final text = ': a comment\n${frame('scope', {'as_of': '2026-12-14'})}'
        'event: found\ndata: not json\n\n${frame('answer', {'outcome': 'answer'})}';
    final events = await parseSse(Stream.fromIterable(const LineSplitter().convert(text))).toList();
    expect(events.map((e) => e.event), ['scope', 'answer']);
    expect(events.last.data['outcome'], 'answer');
  });

  test('the repository yields each step in order', () async {
    final body = frame('scope', {}) +
        frame('found', {'items': [{'unit_id': 'u1', 'citation': 'PPC, s. 161'}]}) +
        frame('precedent', {'outcome': 'none', 'judgments': 0}) +
        frame('answer', {'outcome': 'answer', 'blocks': []});
    final client = MockClient.streaming((req, _) async {
      expect(req.url.path, '/v1/answers/stream');
      return http.StreamedResponse(Stream.value(utf8.encode(body)), 200,
          headers: {'content-type': 'text/event-stream'});
    });
    final events = await LibraryRepository(client, 'http://x').answerStream('bribery', '2026-12-14').toList();
    expect(events.map((e) => e.event), ['scope', 'found', 'precedent', 'answer']);
  });

  test('a stream that ends before the answer is a failure, not an answer', () async {
    final client = MockClient.streaming((req, _) async =>
        http.StreamedResponse(Stream.value(utf8.encode(frame('scope', {}) + frame('found', {'items': []}))), 200));
    final events = <SseEvent>[];
    await expectLater(
        LibraryRepository(client, 'http://x').answerStream('bribery', '2026-12-14').forEach(events.add),
        throwsA(isA<LibraryFailure>()));
    expect(events.map((e) => e.event), ['scope', 'found']);
  });

  test('a server without the stream route is asked the plain way', () async {
    final client = MockClient.streaming((req, _) async {
      if (req.url.path == '/v1/answers/stream') return http.StreamedResponse(const Stream.empty(), 404);
      return http.StreamedResponse(Stream.value(utf8.encode(jsonEncode({'outcome': 'abstained'}))), 200);
    });
    final events = await LibraryRepository(client, 'http://x').answerStream('moon law', '2026-12-14').toList();
    expect(events.single.event, 'answer');
    expect(events.single.data['outcome'], 'abstained');
  });

  test('a writer that is not connected is said in the server\'s words', () async {
    final client = MockClient.streaming((req, _) async => http.StreamedResponse(
        Stream.value(utf8.encode(jsonEncode({'detail': {'code': 'WRITER_UNAVAILABLE', 'message': 'Not connected.'}}))),
        503));
    await expectLater(LibraryRepository(client, 'http://x').answerStream('bribery', '2026-12-14').toList(),
        throwsA(isA<LibraryFailure>().having((f) => f.message, 'message', 'Not connected.')));
  });

  test('D-364: models that are down are said, and which, on the plain reply and on the stream', () async {
    const detail = {'code': 'MODELS_UNAVAILABLE', 'which': 'writer', 'model': 'the answer writer',
        'message': 'The models are down, so no answer can be given now.'};
    final client = MockClient.streaming((req, _) async =>
        http.StreamedResponse(Stream.value(utf8.encode(jsonEncode({'detail': detail}))), 503));
    await expectLater(LibraryRepository(client, 'http://x').answerStream('bribery', '2026-12-14').toList(),
        throwsA(isA<LibraryFailure>().having((f) => f.message, 'message',
            'The models are down, so no answer can be given now. Down: the answer writer.')));
    final streamed = MockClient.streaming((req, _) async => http.StreamedResponse(
        Stream.value(utf8.encode(frame('scope', {'as_of': '2026-12-14'}) + frame('error', detail))), 200));
    final events = await LibraryRepository(streamed, 'http://x').answerStream('bribery', '2026-12-14').toList();
    expect(events.map((e) => e.event), ['scope', 'error']);
    expect(unavailableMessage(events.last.data), endsWith('Down: the answer writer.'));
    expect(unavailableMessage({'code': 'ANSWER_FAILED', 'message': 'Could not complete.'}), 'Could not complete.');
  });

  test('the waiting steps say what each step found and what is at work now (D-358, D-398)', () {
    expect(thinkingSteps(null, null, null).map((s) => s.label), ['Searching the law']);
    final found = {'items': [{'unit_id': 'a'}, {'unit_id': 'b'}]};
    final one = thinkingSteps(found, null, null, marks: {'found': 31});
    expect(one.map((s) => s.label), ['2 sections passed the check', 'Searching the judgments that apply them']);
    expect(one.first.done && one.first.secs == 31 && !one.last.done, isTrue);
    final writing = thinkingSteps(found, {'outcome': 'joined', 'judgments': 1},
        {'sections': 2, 'judgments': 1, 'language': 'en'}, marks: {'found': 31, 'precedent': 40, 'writing': 40});
    expect(writing.map((s) => s.label),
        ['2 sections passed the check', '1 judgment applies them', 'Writing the answer from 2 sections and 1 judgment']);
    expect(writing[1].secs, 9);                       // each finished step's own time, not the time since the question
    expect(thinkingSteps(found, {'outcome': 'unavailable'}, null)[1].label, 'The judgment search did not complete');
    expect(thinkingSteps(found, {'outcome': 'none'}, {'sections': 1, 'judgments': 0, 'language': 'ur'}).last.label,
        'Writing the answer from 1 section, then in Urdu');
    // an answer from the judgments alone (D-359): no law step, the writer still says what it writes from
    expect(thinkingSteps(null, {'outcome': 'joined', 'judgments': 2}, {'sections': 0, 'judgments': 2}).last.label,
        'Writing the answer from 2 judgments');
  });

  test('while the writer streams: how far it has read, then its points and words (D-399)', () {
    final found = {'items': [{'unit_id': 'a'}, {'unit_id': 'b'}]};
    final w = {'sections': 2, 'judgments': 0, 'language': 'en'};
    expect(thinkingSteps(found, {'outcome': 'none'}, w, reading: {'percent': 45}).last.label,
        'Reading 2 sections (45%)');
    final d = thinkingSteps(found, {'outcome': 'none'}, w,
        reading: {'percent': 100}, drafting: {'points': 3, 'words': 410, 'sections': ['a'], 'current': 'a'},
        marks: {'found': 10, 'precedent': 20, 'writing': 20, 'drafting': 41});
    expect(d.map((s) => s.label), [
      '2 sections passed the check', 'No judgment applies them to a situation like this', 'Read 2 sections',
      'Writing the answer: point 3 · 410 words'
    ]);
    expect(d[2].secs, 21);                            // the writer's reading, from the writing event to its first word
    final u = thinkingSteps(found, {'outcome': 'none'}, {...w, 'language': 'ur'},
        drafting: {'points': 4, 'words': 300}, explaining: true);
    expect(u.map((s) => s.label).skip(3), ['Wrote and checked 4 points', 'Explaining it in Urdu']);
  });

  test('the sections the writer cites are marked, and one past the first five is shown too (D-399)', () {
    final found = {'items': [for (var i = 1; i <= 7; i++) {'unit_id': 'u$i'}]};
    final drafting = {'sections': ['u2', 'u7'], 'current': 'u7'};
    expect(shownFound(found, null).map((i) => i['unit_id']), ['u1', 'u2', 'u3', 'u4', 'u5']);
    expect(shownFound(found, drafting).map((i) => i['unit_id']), ['u1', 'u2', 'u3', 'u4', 'u5', 'u7']);
    expect([for (final u in ['u1', 'u2', 'u7']) citingOf(drafting, u)], [null, 'cited', 'now']);
    expect(citingOf(null, 'u2'), isNull);
  });

  testWidgets('a section being cited says so in words, not by colour alone (D-399)', (tester) async {
    await tester.pumpWidget(MaterialApp(
        home: Scaffold(
            body: Column(children: [
      FoundRow(const {'unit_id': 'u1', 'citation': 'PPC s. 161', 'heading': 'Gratification'}, citing: 'now'),
      FoundRow(const {'unit_id': 'u2', 'citation': 'PPC s. 162', 'heading': 'Taking gratification'}, citing: 'cited'),
      FoundRow(const {'unit_id': 'u3', 'citation': 'PPC s. 163', 'heading': 'Other'}),
    ]))));
    expect(find.text('Citing now'), findsOneWidget);
    expect(find.text('Cited'), findsOneWidget);
    expect(find.text('PPC s. 163: Other'), findsOneWidget);
  });

  testWidgets('the loader shows the finished steps with their times and holds still under reduced motion',
      (tester) async {
    final steps = thinkingSteps({'items': [{'unit_id': 'a'}]}, {'outcome': 'none'}, {'sections': 1, 'judgments': 0},
        marks: {'found': 12, 'precedent': 20, 'writing': 20});
    await tester.pumpWidget(MaterialApp(
        home: MediaQuery(
            data: const MediaQueryData(disableAnimations: true),
            child: Scaffold(body: ThinkingIndicator(steps, 47, writing: true)))));
    expect(find.text('1 section passed the check'), findsOneWidget);
    expect(find.text('12s'), findsOneWidget);
    expect(find.text('8s'), findsOneWidget);
    expect(find.text('Writing the answer from 1 section…'), findsOneWidget);
    expect(find.text('47s'), findsOneWidget);
    expect(find.text('Every sentence is checked against the law before it is shown.'), findsOneWidget);
    expect(tester.hasRunningAnimations, isFalse);     // reduced motion: nothing moves
  });

  testWidgets('a found section shows its Parts and Chapters and a law that is not current says so', (tester) async {
    await tester.pumpWidget(MaterialApp(
        home: Scaffold(
            body: Column(children: [
      FoundRow(const {
        'unit_id': 'u1', 'citation': 'Pakistan Penal Code, 1860, s. 161', 'heading': 'Public servant taking gratification',
        'divisions': ['Chapter IX (Of Offences by or relating to Public Servants)'],
        'status': 'in_force', 'currency': 'current',
      }),
      FoundRow(const {
        'unit_id': 'u2', 'citation': 'Income Tax Ordinance, 1979, s. 2', 'heading': null, 'divisions': [],
        'status': 'repealed', 'currency': 'not_current',
      }),
    ]))));
    expect(find.text('Pakistan Penal Code, 1860, s. 161: Public servant taking gratification'), findsOneWidget);
    expect(find.text('Chapter IX (Of Offences by or relating to Public Servants)'), findsOneWidget);
    expect(find.textContaining('In force'), findsNothing);
    expect(find.text('Recorded as repealed: check its standing before relying on it'), findsOneWidget);
  });
}
