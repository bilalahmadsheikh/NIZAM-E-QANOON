import 'dart:async';
import 'dart:convert';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:nizam_app/data/library_repository.dart';
import 'package:nizam_app/main.dart';
import 'package:nizam_app/platform/share_text.dart';
import 'package:nizam_app/presentation/answer_text.dart';
import 'package:nizam_app/presentation/chat.dart';
import 'package:nizam_app/state/library_state.dart';

/// D-436: an answer belongs to the conversation, not to the page that asked for it; it can be stopped, asked again, and
/// sent as text that says what the screen says.
Map<String, dynamic> _reply() => {
      'outcome': 'answer',
      'scope': {'as_of': '2026-12-28', 'territory': 'punjab', 'all_areas': false},
      'mode': {},
      'blocks': [
        {'kind': 'short_answer', 'claims': [{'text': 'The claim itself.', 'ur': 'دعویٰ', 'citations': ['E1'], 'quotes': []}]},
        {'kind': 'interpretation', 'claims': [{'text': 'The court read it narrowly.', 'citations': ['E2'], 'quotes': []}]},
      ],
      'citations': {
        'E1': {'handle': 'E1', 'kind': 'provision', 'key': 'p1', 'label': 'Rent Act, 1963, s. 17', 'law_title': 'Rent Act, 1963',
          'pinpoint': 's. 17', 'heading': 'Eviction of tenant',
          'law': {'status': 'repealed', 'currency': 'not_current', 'as_of': '2026-12-28'}},
        'E2': {'handle': 'E2', 'kind': 'judgment_paragraph', 'key': 'q', 'judgment_id': 'j1', 'authority': 'binding',
          'label': 'Lahore High Court, W.P. 1 of 2020, para 4',
          'judgment': {'parties': 'A. v. B.', 'reported_as': ['2020 LHC 9'], 'bench': []}},
      },
      'missing_facts': [], 'conflicts': [], 'disclaimer': 'x',
      'escalate': {'about': ['eviction'], 'question': false, 'note': 'An advocate can say what applies.'},
      'withheld': {'note': 'One statement about a judgment was withheld.'},
      'reply': {
        'short': [{'text': 'Notice must be given.', 'citations': ['E1'], 'by': 'reply'}],
        'sections': [{'heading': 'What the landlord must show', 'lines': [{'text': 'A ground in the list.', 'citations': ['E1'], 'by': 'reply'}]}],
        'times': [{'text': 'within fifteen days', 'citations': ['E1'], 'by': 'record'}],
        'next_steps': [], 'changes_if': [],
        'limits': [{'text': 'Provided that he may give time.', 'citations': ['E1'], 'by': 'record'}],
        'lists': [{'citation': 'E1', 'opener': 'An order if—', 'items': [for (var i = 1; i < 15; i++) {'label': '$i', 'depth': 0, 'text': 'ground $i;'}], 'tail': []}],
        'not_found': ['The laws found do not say who pays.'],
        'question': {'text': 'Is the lease in writing?', 'options': ['Yes', 'No']},
      },
    };

/// A library that answers every plain request with nothing, and whose answers are fed by the test.
class _Library {
  final asked = <Map<String, dynamic>>[];
  late StreamController<List<int>> answering;
  late final repo = LibraryRepository(MockClient.streaming((req, body) async {
    if (!req.url.path.endsWith('/answers/stream')) {
      return http.StreamedResponse(Stream.value(utf8.encode(jsonEncode(
          {'as_of': '2026-12-28', 'mode': 'x', 'notice': 'x', 'items': [], 'next_cursor': null, 'name': 'x'}))), 200);
    }
    asked.add(jsonDecode(utf8.decode(await body.toBytes())) as Map<String, dynamic>);
    answering = StreamController();
    return http.StreamedResponse(answering.stream, 200);
  }), 'http://x');
  void send(String event, Object data) => answering.add(utf8.encode('event: $event\ndata: ${jsonEncode(data)}\n\n'));
}

void main() {
  late _Library library;
  late List<String> shared;

  Future<ProviderContainer> open(WidgetTester t) async {
    t.view.physicalSize = const Size(430, 932);
    t.view.devicePixelRatio = 1;
    addTearDown(t.view.reset);
    library = _Library();
    shared = [];
    final c = ProviderContainer(overrides: [
      repositoryProvider.overrideWithValue(library.repo),
      asOfProvider.overrideWith((ref) => '2026-12-28'),
      areaChosenProvider.overrideWith((ref) => true),
      shareTextProvider.overrideWithValue((text) async => shared.add(text)),
    ]);
    addTearDown(c.dispose);
    await t.pumpWidget(UncontrolledProviderScope(container: c, child: const NizamApp()));
    await t.pumpAndSettle();
    c.read(routerProvider).push('/chat');
    await t.pumpAndSettle();
    return c;
  }

  // the waiting indicator moves for as long as an answer is made, so time is stepped rather than settled
  Future<void> pass(WidgetTester t, [int seconds = 1]) async {
    for (var i = 0; i < seconds * 4; i++) {
      await t.pump(const Duration(milliseconds: 250));
    }
  }

  // the connection ends; its last signal comes on the real event loop, which the test's own clock does not turn
  Future<void> end(WidgetTester t) async {
    await library.answering.close();
    await t.runAsync(() => Future<void>.delayed(const Duration(milliseconds: 20)));
    await pass(t);
  }

  Future<void> ask(WidgetTester t, String q) async {
    await t.enterText(find.byType(TextField), q);
    await t.testTextInput.receiveAction(TextInputAction.send);
    await pass(t);
  }

  testWidgets('leaving and coming back shows the answer still being made, then the answer', (t) async {
    final c = await open(t);
    await ask(t, 'Can my landlord evict me?');
    expect(library.asked.single['q'], 'Can my landlord evict me?');
    c.read(routerProvider).pop();
    await pass(t);
    expect(find.byType(ChatScreen), findsNothing);
    c.read(routerProvider).push('/chat');
    await pass(t);
    expect(find.text('Stop'), findsOneWidget);
    library.send('answer', _reply());
    await end(t);
    await pass(t, 2);
    expect(find.textContaining('Notice must be given.'), findsOneWidget);
    expect(find.text('Stop'), findsNothing);
    expect(find.text('Your answer is ready.'), findsNothing);        // they are looking at it
    expect(t.takeException(), isNull);
  });

  testWidgets('a reader on another page is told the answer is ready, and Open brings them to it', (t) async {
    final c = await open(t);
    await ask(t, 'Can my landlord evict me?');
    c.read(routerProvider).pop();
    await pass(t);
    library.send('answer', _reply());
    await end(t);
    await pass(t);
    expect(find.text('Your answer is ready.'), findsOneWidget);
    await t.tap(find.text('Open'));
    await pass(t, 2);
    expect(find.textContaining('Notice must be given.'), findsOneWidget);
  });

  testWidgets('the page comes to the start of a long answer, not to its last source', (t) async {
    await open(t);
    await ask(t, 'Can my landlord evict me?');
    library.send('answer', _reply());
    await end(t);
    await pass(t, 2);
    final y = t.getTopLeft(find.textContaining('Notice must be given.')).dy;
    expect(y, inInclusiveRange(100, 600));
  });

  testWidgets('a question can be stopped and asked again, exactly as it was', (t) async {
    await open(t);
    await ask(t, 'Can my landlord evict me?');
    await t.tap(find.text('Stop'));
    await pass(t);
    expect(find.text('You stopped this question before it was answered.'), findsOneWidget);
    await t.tap(find.text('Ask this again'));
    await pass(t);
    expect(library.asked.length, 2);
    expect(library.asked[1], library.asked[0]);
    library.send('error', {'code': 'MODELS_UNAVAILABLE', 'message': 'x'});
    await end(t);
    await pass(t);
    expect(find.text('Ask this again'), findsNWidgets(2));
  });

  testWidgets('a connection that closes early says so, and a new conversation starts empty', (t) async {
    final c = await open(t);
    await ask(t, 'Can my landlord evict me?');
    await end(t);
    await pass(t);
    expect(c.read(chatProvider).single.error, isNotNull);
    await t.tap(find.byTooltip('New conversation'));
    await pass(t);
    expect(c.read(chatProvider), isEmpty);
    expect(find.text('Ask about the law'), findsOneWidget);
  });

  testWidgets('Share sends the answer as text', (t) async {
    await open(t);
    await ask(t, 'Can my landlord evict me?');
    library.send('answer', _reply());
    await end(t);
    await pass(t, 2);
    await t.ensureVisible(find.text('Share'));
    await pass(t);
    await t.tap(find.text('Share'));
    expect(shared.single, startsWith('Can my landlord evict me?'));
  });

  test('the shared text carries every part, the conditions, the standing and the disclaimer', () {
    for (final mode in ReadingMode.values) {
      final text = answerText('Can my landlord evict me?', _reply(), mode: mode);
      for (final said in [
        'Read from Punjab law and federal law, as it stood on 28 Dec 2026.',
        'This answer concerns eviction. An advocate can say what applies.',
        'Notice must be given. [1]', 'A ground in the list. [1]', '“within fifteen days” [1]',
        '“Provided that he may give time.” [1]', '(14) ground 14;', 'The laws found do not say who pays.',
        'A. v. B.: Binding on the courts', 'The court read it narrowly. [2]', 'Is the lease in writing?',
        'One statement about a judgment was withheld.', '[1] Rent Act, 1963, s. 17: Eviction of tenant',
        'Recorded as repealed', '[2] A. v. B., Lahore High Court, W.P. 1 of 2020, para 4 (reported as 2020 LHC 9)',
        'Legal information, not legal advice.',
      ]) {
        expect(text, contains(said), reason: mode.name);
      }
    }
    final urdu = answerText('سوال', {..._reply(), 'urdu': {'note': 'Some statements are in English only.'}});
    expect(urdu, contains('دعویٰ [1]'));
    expect(urdu, contains('The court read it narrowly. [2]'));
    expect(urdu, isNot(contains('Notice must be given.')));
  });
}
