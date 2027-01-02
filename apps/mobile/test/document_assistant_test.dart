import 'dart:convert';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:nizam_app/data/documents_repository.dart';
import 'package:nizam_app/data/library_repository.dart';
import 'package:nizam_app/main.dart';
import 'package:nizam_app/presentation/document_assistant.dart';
import 'package:nizam_app/state/documents_state.dart';
import 'package:nizam_app/state/library_state.dart';

/// D-462: a document asked for in the chat is filled there, one message at a time, and opens made. What the person writes
/// for it never reaches the answer route, which keeps questions for 30 days.
const _cnic = {
  'id': 'affidavit-for-cnic-loss', 'category': 'affidavits', 'category_name': 'Affidavits', 'title': 'Affidavit for CNIC Loss',
  'purpose': 'Declaring a lost CNIC', 'language': 'en', 'status': 'approved', 'document_kind': 'affidavit', 'needs_lawyer': false,
};
Map<String, dynamic> _f(String key, String label, [String type = 'text', String? value]) =>
    {'key': key, 'label': label, 'type': type, 'required': true, 'help': null, if (value != null) 'value': value};

void main() {
  late List<Map<String, dynamic>> assisted, rendered;
  late List<String> questions;
  late List<Map<String, dynamic>> replies;

  Future<void> open(WidgetTester t, {double textScale = 1}) async {
    t.view.physicalSize = const Size(390, 844);
    t.view.devicePixelRatio = 1;
    t.platformDispatcher.textScaleFactorTestValue = textScale;
    addTearDown(t.view.reset);
    addTearDown(t.platformDispatcher.clearAllTestValues);
    assisted = [];
    rendered = [];
    questions = [];
    final documents = DocumentsRepository(MockClient((req) async {
      http.Response json(Object o) => http.Response.bytes(utf8.encode(jsonEncode(o)), 200);
      final path = req.url.path;
      if (path.endsWith('/assist')) {
        assisted.add(jsonDecode(req.body) as Map<String, dynamic>);
        return json(replies.removeAt(0));
      }
      if (path.endsWith('/render')) {
        rendered.add(jsonDecode(req.body) as Map<String, dynamic>);
        return http.Response.bytes([80, 75], 200);
      }
      if (path.endsWith('/checklist')) {
        return json({'covered': true, 'covered_provinces': ['punjab'], 'open_questions': [], 'needs_lawyer': false, 'steps': [
          for (final (i, s) in const [('before', 'Before you start', 'An application is enough.', 'sourced'), ('fill', 'Fill in the form', 'x', 'info'),
            ('stamp', 'Get stamp paper and print', 'Print on e-Stamp paper of Rs 300.', 'sourced'), ('witness', 'Witnesses', 'Not confirmed.', 'check'),
            ('submit', 'Where to submit', 'A NADRA Registration Centre.', 'sourced')].indexed)
            {'order': i + 1, 'id': s.$1, 'title': s.$2, 'detail': s.$3, 'status': s.$4, 'applicability': null, 'verified': true, 'items': [], 'links': [], 'sources': []},
        ]});
      }
      return json({..._cnic, 'keywords': [], 'estamp_margin_default': false, 'estamp_top_margin_mm': 90,
        'fields': [for (final f in [_f('deponent_name', 'Your full name'), _f('age', 'Age (years)', 'number')]) {...f, 'validation': {}}]});
    }), 'http://x');
    final library = LibraryRepository(MockClient.streaming((req, body) async {
      if (!req.url.path.endsWith('/answers/stream')) {
        return http.StreamedResponse(Stream.value(utf8.encode(jsonEncode(
            {'as_of': '2027-01-02', 'mode': 'x', 'notice': 'x', 'items': [], 'next_cursor': null, 'name': 'x'}))), 200);
      }
      questions.add((jsonDecode(utf8.decode(await body.toBytes())) as Map)['q'] as String);
      return http.StreamedResponse(Stream.value(utf8.encode('event: answer\ndata: ${jsonEncode({
        'outcome': 'abstained', 'code': 'INSUFFICIENT_EVIDENCE', 'reason': 'Nothing held answers this.', 'suggestions': [], 'nearest': [],
        'scope': {'as_of': '2027-01-02', 'all_areas': true}, 'mode': {}})}\n\n')), 200);
    }), 'http://x');
    final c = ProviderContainer(overrides: [
      repositoryProvider.overrideWithValue(library),
      documentsRepositoryProvider.overrideWithValue(documents),
      asOfProvider.overrideWith((ref) => '2027-01-02'),
      areaChosenProvider.overrideWith((ref) => true),
    ]);
    addTearDown(c.dispose);
    await t.pumpWidget(UncontrolledProviderScope(container: c, child: const NizamApp()));
    await t.pumpAndSettle();
    c.read(routerProvider).push('/chat');
    await t.pumpAndSettle();
  }

  Future<void> say(WidgetTester t, String text) async {
    await t.enterText(find.byType(TextField).last, text);
    await t.testTextInput.receiveAction(TextInputAction.send);
    await t.pumpAndSettle();
  }

  final asking = {
    'status': 'collect', 'template': _cnic, 'before': 'NADRA lists only an application.', 'values': <String, String>{}, 'left': 2,
    'ask': [_f('deponent_name', 'Your full name')],
  };

  testWidgets('a document is filled in the chat, made, and its next steps are shown', (t) async {
    replies = [
      asking,
      {'status': 'collect', 'template': _cnic, 'values': {'deponent_name': 'Ayesha Khan'}, 'left': 1,
        'filled': [{..._f('deponent_name', 'Your full name', 'text', 'Ayesha Khan'), 'check': true}], 'ask': [_f('age', 'Age (years)', 'number')]},
      {'status': 'ready', 'template': _cnic, 'values': {'deponent_name': 'Ayesha Khan', 'age': '34'}, 'left': 0,
        'filled': [_f('deponent_name', 'Your full name', 'text', 'Ayesha Khan'), _f('age', 'Age (years)', 'number', '34')], 'ask': []},
    ];
    await open(t);
    await say(t, 'Draft an affidavit for my lost CNIC');
    expect(find.textContaining('NADRA lists only an application'), findsOneWidget);
    expect(find.text('• Your full name'), findsOneWidget);
    await say(t, 'Ayesha Khan');
    expect(find.textContaining('please check'), findsOneWidget);
    await say(t, '34');                                        // two letters are enough while a document is being filled
    expect(assisted.last['asked'], ['age']);
    expect(assisted.last['values'], {'deponent_name': 'Ayesha Khan'});
    expect(assisted.last['template_id'], 'affidavit-for-cnic-loss');
    expect(questions, isEmpty);
    expect(find.textContaining('Print on e-Stamp paper of Rs 300.'), findsOneWidget);
    expect(find.textContaining('Not confirmed.'), findsNothing);
    await t.ensureVisible(find.byKey(const Key('assist-make')));
    await t.tap(find.byKey(const Key('assist-make')));
    await t.pumpAndSettle();
    expect(rendered.single['values'], {'deponent_name': 'Ayesha Khan', 'age': '34'});
    expect(find.byKey(const Key('document-ready')), findsOneWidget);
  });

  testWidgets('a question that names a paper is answered as law, with the paper offered beneath', (t) async {
    replies = [{'status': 'question', 'templates': [_cnic]}, asking];
    await open(t);
    await say(t, 'Is an affidavit needed for a lost CNIC?');
    expect(questions, ['Is an affidavit needed for a lost CNIC?']);
    await t.ensureVisible(find.text('Affidavit for CNIC Loss'));
    await t.tap(find.text('Affidavit for CNIC Loss'));
    await t.pumpAndSettle();
    expect(assisted.last['template_id'], 'affidavit-for-cnic-loss');
    expect(find.text('• Your full name'), findsOneWidget);
  });

  testWidgets('an answer offers the time there is to file, and opens its page', (t) async {
    String? opened;
    final router = GoRouter(routes: [
      GoRoute(path: '/', builder: (_, __) => const Scaffold(body: BeforeFiling(limits: [{'key': 'wages', 'say': 'Wages were not paid'}], places: [{'key': 'wages', 'say': 'Wages not paid, or cut'}]))),
      GoRoute(path: '/where/:k', builder: (_, s) { opened = 'where ${s.pathParameters['k']}'; return const SizedBox(); }),
      GoRoute(path: '/limits/cases', builder: (_, s) { opened = s.uri.queryParameters['about']; return const SizedBox(); }),
    ]);
    await t.pumpWidget(MaterialApp.router(routerConfig: router));
    expect(find.text('How long is there to file?'), findsOneWidget);
    await t.tap(find.text('Wages were not paid'));
    await t.pumpAndSettle();
    expect(opened, 'wages');
    router.pop();
    await t.pumpAndSettle();
    await t.tap(find.text('Wages not paid, or cut'));
    await t.pumpAndSettle();
    expect(opened, 'where wages');
  });

  testWidgets('a choice, and putting the document aside', (t) async {
    replies = [{'status': 'choose', 'templates': [_cnic]}, asking];
    await open(t, textScale: 1.6);
    await say(t, 'make me an affidavit');
    await t.tap(find.byKey(const Key('choose-affidavit-for-cnic-loss')));
    await t.pumpAndSettle();
    expect(assisted.last['message'], 'make me an affidavit');
    expect(find.textContaining('Filling: Affidavit'), findsOneWidget);
    await t.tap(find.byTooltip('Put this document aside'));
    await t.pumpAndSettle();
    await say(t, 'What is the punishment for theft?');
    expect(questions, ['What is the punishment for theft?']);
    expect(t.takeException(), isNull);
  });

  test('which messages the document service is asked about', () {
    for (final s in ['Mujhe CNIC gum hone ka halafnama bana do', 'write a notice', 'حلف نامہ بنا دیں', 'darkhwast likh do']) {
      expect(mayNameDocument(s), isTrue, reason: s);
    }
    expect(mayNameDocument('What is the punishment for theft?'), isFalse);
  });
}
