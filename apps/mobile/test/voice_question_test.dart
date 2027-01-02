import 'dart:async';
import 'dart:convert';
import 'dart:typed_data';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:nizam_app/data/library_repository.dart';
import 'package:nizam_app/main.dart';
import 'package:nizam_app/platform/voice_recorder.dart';
import 'package:nizam_app/presentation/voice_question.dart';
import 'package:nizam_app/state/library_state.dart';

/// D-437: a question asked aloud is written into the box for the reader to check. It is never asked by itself, the reader
/// is told where the recording goes while they speak, and the microphone is offered only when it will be read.
class _Microphone implements VoiceRecorder {
  bool allowed = true;
  Completer<void>? asking;   // the phone's own permission question, still on screen
  final said = <String>[];
  final heard = StreamController<double>.broadcast(sync: true);
  @override
  Future<bool> start() async {
    said.add('start');
    await asking?.future;
    return allowed;
  }

  @override
  Stream<double> get level => heard.stream;
  @override
  Future<Recording?> stop() async {
    said.add('stop');
    return (bytes: Uint8List.fromList([1, 2, 3]), kind: 'audio/ogg');
  }

  @override
  Future<void> cancel() async => said.add('cancel');
}

void main() {
  late _Microphone mic;
  late List<http.Request> sent;
  late http.Response Function() words;
  final box = find.byType(TextField), press = find.byTooltip('Ask by voice, in English or Urdu');
  String typed(WidgetTester t) => t.widget<TextField>(box).controller!.text;

  Future<void> open(WidgetTester t, {bool available = true, double width = 430, double text = 1}) async {
    t.view.physicalSize = Size(width, 932);
    t.view.devicePixelRatio = 1;
    t.platformDispatcher.textScaleFactorTestValue = text;
    addTearDown(t.view.reset);
    addTearDown(t.platformDispatcher.clearAllTestValues);
    mic = _Microphone();
    sent = [];
    final repo = LibraryRepository(MockClient((req) async {
      if (req.url.path == '/v1/speech' && req.method == 'GET') return http.Response(jsonEncode({'available': available}), 200);
      if (req.method == 'POST') {
        sent.add(req);
        return words();
      }
      return http.Response(jsonEncode({'as_of': '2026-12-28', 'mode': 'x', 'notice': 'x', 'items': [], 'next_cursor': null, 'name': 'x'}), 200);
    }), 'http://x');
    final c = ProviderContainer(overrides: [
      repositoryProvider.overrideWithValue(repo),
      voiceRecorderProvider.overrideWithValue(mic),
      asOfProvider.overrideWith((ref) => '2026-12-28'),
      areaChosenProvider.overrideWith((ref) => true),
    ]);
    addTearDown(c.dispose);
    await t.pumpWidget(UncontrolledProviderScope(container: c, child: const NizamApp()));
    await t.pumpAndSettle();
    expect(t.takeException(), isNull, reason: 'home');
    c.read(routerProvider).push('/chat');
    await t.pumpAndSettle();
  }

  http.Response reply(Object body, [int status = 200]) =>
      http.Response.bytes(utf8.encode(jsonEncode(body)), status, headers: {'content-type': 'application/json; charset=utf-8'});

  testWidgets('the words go into the box beside what was typed, and nothing is asked', (t) async {
    words = () => reply({'text': 'میرے مالک مکان نے نوٹس دیا ہے', 'language': 'ur'});
    await open(t);
    await t.tap(press);
    await t.pump();
    await t.pump();
    expect(find.textContaining('Listening'), findsOneWidget);
    expect(find.textContaining('goes to our server to be written down, and is not kept'), findsOneWidget);
    await t.tap(find.text('Done'));
    await t.pumpAndSettle();
    expect(mic.said, ['start', 'stop']);
    expect(sent.single.url.path, '/v1/speech');
    expect(sent.single.headers['Content-Type'], 'audio/ogg');
    expect(sent.single.bodyBytes, [1, 2, 3]);
    expect(typed(t), 'میرے مالک مکان نے نوٹس دیا ہے');
    expect(t.widget<TextField>(box).textDirection, TextDirection.rtl);
  });

  testWidgets('no microphone is offered when no server can read speech', (t) async {
    await open(t, available: false);
    expect(press, findsNothing);
    expect(box, findsOneWidget);
  });

  testWidgets('a phone that refuses the microphone says how to allow it', (t) async {
    await open(t);
    mic.allowed = false;
    await t.tap(press);
    await t.pumpAndSettle();
    expect(find.textContaining('allow the microphone'), findsOneWidget);
    expect(box, findsOneWidget);
    expect(sent, isEmpty);
  });

  testWidgets('Cancel sends nothing, and leaves the box as it was', (t) async {
    await open(t);
    await t.enterText(box, 'My landlord');
    await t.tap(press);
    await t.pump();
    await t.pump();
    await t.tap(find.text('Cancel'));
    await t.pumpAndSettle();
    expect(mic.said, ['start', 'cancel']);
    expect(sent, isEmpty);
    expect(typed(t), 'My landlord');
  });

  testWidgets('leaving the page while speaking throws the recording away', (t) async {
    await open(t);
    await t.tap(press);
    await t.pump();
    await t.pump();
    await t.pumpWidget(const SizedBox());
    expect(mic.said, ['start', 'cancel']);
    expect(sent, isEmpty);
  });

  testWidgets('allowing the microphone after leaving the page records nothing', (t) async {
    await open(t);
    mic.asking = Completer();
    await t.tap(press);
    await t.pump();
    await t.tap(find.text('Cancel'));
    await t.pumpAndSettle();
    mic.said.clear();
    mic.asking!.complete();
    await t.pumpAndSettle();
    expect(mic.said, ['cancel']);
    expect(sent, isEmpty);
  });

  testWidgets('the server\'s reason is shown when it cannot read the recording', (t) async {
    words = () => reply({'detail': {'error': 'MODELS_UNAVAILABLE', 'message': 'Voice is not available now.', 'which': 'speech'}}, 503);
    await open(t);
    await t.tap(press);
    await t.pump();
    await t.pump();
    await t.tap(find.text('Done'));
    await t.pumpAndSettle();
    expect(find.byType(SnackBar), findsOneWidget);
    expect(box, findsOneWidget);
  });

  testWidgets('silence with no words says so rather than leaving an empty box', (t) async {
    words = () => reply({'text': '', 'language': 'en'});
    await open(t);
    await t.tap(press);
    await t.pump();
    await t.pump();
    await t.tap(find.text('Done'));
    await t.pumpAndSettle();
    expect(find.textContaining('No words were heard'), findsOneWidget);
  });

  testWidgets('the recording row fits a small phone at twice the text size', (t) async {
    await open(t, width: 320, text: 2);
    expect(t.takeException(), isNull, reason: 'before');
    await t.tap(press);
    await t.pump();
    await t.pump();
    expect(find.text('Done'), findsOneWidget);
    expect(t.takeException(), isNull);
    await t.tap(find.text('Cancel'));
    await t.pumpAndSettle();
  });

  test('speech is over after quiet that follows words, never before them', () {
    final room = Hush();
    expect([for (var ms = 0; ms < 9000; ms += 150) room.add(-55, ms)], everyElement(isFalse));
    final said = Hush();
    var over = -1;
    for (var ms = 0; ms < 12000 && over < 0; ms += 150) {
      // two seconds of words, a breath of a second and a half, two more seconds of words, then the room
      final words = ms < 2000 || (ms >= 3500 && ms < 5500);
      if (said.add(words ? -18 : -52, ms)) over = ms;
    }
    expect(over, inInclusiveRange(8000, 8300));
  });
}
