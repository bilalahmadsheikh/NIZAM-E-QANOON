import 'dart:convert';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:nizam_app/data/library_repository.dart';
import 'package:nizam_app/data/sse.dart';
import 'package:nizam_app/presentation/chat.dart';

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

  test('the waiting line says what has been found at each step', () {
    expect(progressLine(null, null, 3), 'Searching the law…');
    final found = {'items': [{'unit_id': 'a'}, {'unit_id': 'b'}]};
    expect(progressLine(found, null, 5), startsWith('2 sections passed the check. Searching the judgments'));
    expect(progressLine(found, {'outcome': 'joined', 'judgments': 1}, 9),
        startsWith('2 sections passed the check; 1 judgment joins them. Writing the answer'));
    expect(progressLine(found, {'outcome': 'unavailable'}, 9), contains('the judgment search did not complete'));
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
