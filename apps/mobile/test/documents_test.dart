// The document factory in the app (D-320): the repository against recorded real responses, the screens against that
// repository, and the privacy and management rules. No network: a MockClient answers from
// test/fixtures/documents-responses.json, which was recorded from the running backend.
import 'dart:convert';
import 'dart:io';
import 'dart:typed_data';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:nizam_app/data/documents_repository.dart';
import 'package:nizam_app/domain/documents_models.dart';
import 'package:nizam_app/domain/documents_validators.dart';
import 'package:nizam_app/main.dart';
import 'package:nizam_app/platform/document_files.dart';
import 'package:nizam_app/state/documents_state.dart';

final _fixture = jsonDecode(File('test/fixtures/documents-responses.json').readAsStringSync()) as Map<String, dynamic>;
const _base = 'http://fixture.invalid';
const _id = 'affidavit-for-cnic-loss';
// a one-pixel PNG, standing in for a page of the preview
const _pixel = 'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==';

String _key(Uri uri) => uri.path + (uri.hasQuery ? '?${uri.query}' : '');

http.Response _json(Object? body, [int status = 200]) =>
    http.Response.bytes(utf8.encode(jsonEncode(body)), status, headers: {'content-type': 'application/json; charset=utf-8'});

class Backend {
  final requests = <http.Request>[];
  var managementEnabled = false;
  var statuses = <String, String>{};
  var removed = <String>{};
  Map<String, Object?>? renderError;
  int renderStatus = 200;

  static Map<String, dynamic> _summary(Map<String, dynamic> d) => Map.of(d)..remove('fields');

  List<Object?> get _all => [
        for (final id in [_id, 'criminal-complaint'])
          if (!removed.contains(id)) _summary(_fixture['/v1/documents/templates/$id'] as Map<String, dynamic>),
      ];

  Map<String, Object?> _managed(Map<String, dynamic> d) => {
        ..._summary(d),
        'status': statuses[d['id']] ?? d['status'],
        'origin': 'LegalDocs.pk (footer printed on the PDF); provided by FYP supervisor',
        'licence': 'unknown',
        'field_count': (d['fields'] as List?)?.length ?? 0,
        'has_process_data': true,
        'reviewed_by': null,
        'reviewed_on': null,
        'review_note': null,
      };

  http.Client client() => MockClient((request) async {
        requests.add(request);
        final path = request.url.path;
        final key = _key(request.url);
        if (path.endsWith('/preview')) {
          if (renderError != null) return _json(renderError, renderStatus);
          return _json({'pages': [_pixel], 'page_count': 1, 'paper_size': (jsonDecode(request.body) as Map)['paper_size']});
        }
        if (path.endsWith('/render')) {
          if (renderError != null) return _json(renderError, renderStatus);
          return http.Response.bytes(Uint8List.fromList(request.url.queryParameters['format'] == 'pdf' ? [37, 80, 68, 70] : [80, 75, 3, 4]), 200);
        }
        if (path == '/v1/documents/health') {
          return _json({...(_fixture['/v1/documents/health'] as Map<String, dynamic>), 'management_enabled': managementEnabled});
        }
        if (path.startsWith('/v1/documents/admin')) {
          if (request.headers['X-Documents-Admin-Token'] != 'right-token') {
            return _json({'detail': {'code': 'unauthorised', 'message': 'The management token is missing or wrong.', 'fields': []}}, 401);
          }
          if (request.method == 'GET') {
            return _json([
              for (final id in [_id, 'criminal-complaint'])
                if (!removed.contains(id)) _managed(_fixture['/v1/documents/templates/$id'] as Map<String, dynamic>),
            ]);
          }
          if (request.method == 'DELETE') {
            removed.add(path.split('/').last);
            return http.Response('', 204);
          }
          if (path.endsWith('/review')) {
            final body = jsonDecode(request.body) as Map<String, dynamic>;
            final id = path.split('/')[path.split('/').length - 2];
            statuses[id] = body['status'] as String;
            return _json({..._managed(_fixture['/v1/documents/templates/$id'] as Map<String, dynamic>), 'reviewed_by': body['reviewer']});
          }
          return _json({
            'template': _managed(_fixture['/v1/documents/templates/$_id'] as Map<String, dynamic>),
            'warnings': [],
            'replaced': false,
          });
        }
        if (key == '/v1/documents/templates') return _json(_all);
        final found = _fixture[key];
        return found == null ? http.Response('{}', 404) : _json(found);
      });
}

class FakeFiles implements DocumentFiles {
  final saved = <String>[];
  final opened = <String>[];
  final shared = <String>[];
  var cleared = 0;
  ({String name, Uint8List bytes})? toPick;
  @override
  Future<bool> save(String fileName, Uint8List bytes) async {
    saved.add(fileName);
    return true;
  }

  @override
  Future<String?> open(String fileName, Uint8List bytes) async {
    opened.add(fileName);
    return null;
  }

  @override
  Future<void> share(String fileName, Uint8List bytes) async => shared.add(fileName);
  @override
  Future<({String name, Uint8List bytes})?> pickTemplate() async => toPick;
  @override
  Future<void> clear() async => cleared++;
}

Future<ProviderContainer> _open(WidgetTester tester, Backend backend, FakeFiles files, {String at = '/documents'}) async {
  tester.view.physicalSize = const Size(900, 3000);
  tester.view.devicePixelRatio = 1;
  addTearDown(tester.view.reset);
  final container = ProviderContainer(overrides: [
    documentsRepositoryProvider.overrideWithValue(DocumentsRepository(backend.client(), _base)),
    documentFilesProvider.overrideWithValue(files),
  ]);
  addTearDown(container.dispose);
  // open the page asked for straight away, so the library's home page is not built when it is not wanted
  container.read(routerProvider).go(at);
  await tester.pumpWidget(UncontrolledProviderScope(container: container, child: const NizamApp()));
  await tester.pumpAndSettle();
  return container;
}

const _values = {
  'deponent_name': 'Ayesha Khan',
  'father_name': 'Bilal Khan',
  'age': '34',
  'cnic': '35202-1234567-8',
  'address': 'House 1, Lahore',
  'loss_place': 'Lahore',
};

Future<void> _fill(WidgetTester tester, [Map<String, String> values = _values]) async {
  final fields = (_fixture['/v1/documents/templates/$_id'] as Map<String, dynamic>)['fields'] as List;
  for (final f in fields.cast<Map<String, dynamic>>()) {
    final value = values[f['key']];
    if (value == null) continue;
    final box = find.descendant(of: find.byKey(ValueKey('field-${f['key']}')), matching: find.byType(TextFormField));
    await tester.ensureVisible(box);
    await tester.enterText(box, value);
  }
  // the one date field
  await tester.tap(find.descendant(of: find.byKey(const ValueKey('field-loss_date')), matching: find.byType(TextField)));
  await tester.pumpAndSettle();
  await tester.tap(find.text('OK'));
  await tester.pumpAndSettle();
}

void main() {
  group('repository against recorded real responses', () {
    final repo = DocumentsRepository(Backend().client(), _base);

    test('categories, search, detail and checklist decode', () async {
      final categories = await repo.categories();
      expect(categories.length, 10);
      expect(categories.first.name, 'Affidavits');
      expect(categories.first.icon, 'description');
      final found = await repo.templates(q: 'cnic');
      expect(found.single.id, _id);
      final detail = await repo.detail(_id);
      expect(detail.fields.map((f) => f.type), contains(FieldType.cnic));
      expect(detail.lawyerNotice, isNull);
      expect((await repo.detail('criminal-complaint')).lawyerNotice, contains('usually drafted, signed and filed by an advocate'));
      final checklist = await repo.checklist(_id);
      expect(checklist.covered, isTrue);
      expect(checklist.steps.map((s) => s.id), containsAll(['fill', 'sign', 'submit']));
      expect(checklist.steps.every((s) => s.status != 'sourced' || s.sources.isNotEmpty), isTrue);
    });

    test('a refused render carries field messages and never the typed value', () async {
      final backend = Backend()
        ..renderStatus = 422
        ..renderError = {
          'detail': {
            'code': 'validation_failed',
            'message': 'Some fields need attention.',
            'fields': [
              {'field': 'cnic', 'message': 'Use the format 12345-1234567-1.'},
            ],
          },
        };
      final failing = DocumentsRepository(backend.client(), _base);
      await expectLater(
        failing.render(_id, {'cnic': 'SECRET'}),
        throwsA(isA<DocumentFailure>()
            .having((e) => e.fieldErrors['cnic'], 'cnic', 'Use the format 12345-1234567-1.')
            .having((e) => e.message, 'message', isNot(contains('SECRET')))),
      );
    });

    test('an unreachable server is an offline failure, a missing document a plain sentence', () async {
      final offline = DocumentsRepository(MockClient((_) async => throw http.ClientException('no route')), _base);
      await expectLater(offline.render(_id, {}), throwsA(isA<DocumentFailure>().having((e) => e.offline, 'offline', true)));
      await expectLater(repo.detail('no-such-document'), throwsA(isA<DocumentFailure>().having((e) => e.status, 'status', 404)));
    });

    test('values are sent once, in the body, never in the address', () async {
      final backend = Backend();
      await DocumentsRepository(backend.client(), _base).render(_id, {'cnic': '35202-1234567-8'}, estampMargin: true);
      final sent = backend.requests.single;
      expect(sent.method, 'POST');
      expect(sent.url.toString(), isNot(contains('35202')));
      expect(jsonDecode(sent.body), {'values': {'cnic': '35202-1234567-8'}, 'estamp_margin': true});
    });
  });

  group('the same rules as the server', () {
    final detail = DocumentDetail.fromJson(_fixture['/v1/documents/templates/$_id'] as Map<String, dynamic>);
    FieldSpec field(String key) => detail.fields.firstWhere((f) => f.key == key);

    test('required, CNIC and date', () {
      expect(validateField(field('deponent_name'), ''), 'This field is required.');
      expect(validateField(field('cnic'), '12345'), isNotNull);
      expect(validateField(field('cnic'), '35202-1234567-8'), isNull);
      expect(isoDate('2026-02-30'), isNull);
      expect(isoDate('2026-02-28'), isNotNull);
    });
  });

  group('the Documents tab', () {
    testWidgets('lists categories and documents and opens one', (tester) async {
      final backend = Backend();
      await _open(tester, backend, FakeFiles());
      expect(find.text('PREPARE A LEGAL DOCUMENT'), findsOneWidget);
      expect(find.byKey(const Key('category-affidavits')), findsOneWidget);
      expect(find.text('Affidavit for CNIC Loss'), findsWidgets);
      expect(find.textContaining('It is not legal advice'), findsOneWidget);
      // the library's scope band is not shown here
      expect(find.text('PREVIEW'), findsNothing);
      await tester.tap(find.text('Affidavit for CNIC Loss').first);
      await tester.pumpAndSettle();
      expect(find.byKey(const Key('create-document')), findsOneWidget);
    });

    testWidgets('has its own place in the bottom navigation, beside the four that were there', (tester) async {
      await _open(tester, Backend(), FakeFiles());
      final bar = tester.widget<NavigationBar>(find.byType(NavigationBar));
      expect(bar.destinations.length, 5);
      expect(bar.selectedIndex, 4);
      final labels = [for (final d in bar.destinations.cast<NavigationDestination>()) d.label];
      expect(labels, ['Discover', 'Library', 'Judgments', 'Simulation', 'Documents']);   // D-336
    });

    testWidgets('the home page offers the way in, and the tab opens it', (tester) async {
      // the library's own home page overflows under the test font (it does in the existing heritage test too); that
      // is not what this test is about, so overflow reports are set aside here
      final original = FlutterError.onError;
      FlutterError.onError = (details) {
        if (!details.exceptionAsString().contains('overflowed')) original?.call(details);
      };
      addTearDown(() => FlutterError.onError = original);
      await _open(tester, Backend(), FakeFiles(), at: '/');
      await tester.tap(find.text('Documents').last);
      await tester.pumpAndSettle();
      expect(find.text('PREPARE A LEGAL DOCUMENT'), findsWidgets);
      expect(find.byKey(const Key('category-all')), findsOneWidget);
    });

    testWidgets('searching asks the server with the typed words', (tester) async {
      final backend = Backend();
      await _open(tester, backend, FakeFiles());
      await tester.enterText(find.byType(TextField).first, 'cnic');
      await tester.testTextInput.receiveAction(TextInputAction.search);
      await tester.pumpAndSettle();
      expect(backend.requests.any((r) => r.url.path == '/v1/documents/templates' && r.url.query == 'q=cnic'), isTrue);
    });
  });

  group('the form', () {
    testWidgets('shows what is wrong before anything is sent', (tester) async {
      final backend = Backend();
      await _open(tester, backend, FakeFiles(), at: '/documents/$_id');
      await tester.ensureVisible(find.byKey(const Key('create-document')));
      await tester.tap(find.byKey(const Key('create-document')));
      await tester.pumpAndSettle();
      expect(find.text('This field is required.'), findsWidgets);
      expect(backend.requests.where((r) => r.url.path.endsWith('/render')), isEmpty);
    });

    testWidgets('makes the document, offers it, and drops everything when done', (tester) async {
      final backend = Backend();
      final files = FakeFiles();
      await _open(tester, backend, files, at: '/documents/$_id');
      await _fill(tester);
      await tester.ensureVisible(find.byKey(const Key('create-document')));
      await tester.tap(find.byKey(const Key('create-document')));
      await tester.pumpAndSettle();
      final render = backend.requests.singleWhere((r) => r.url.path.endsWith('/render'));
      final body = jsonDecode(render.body) as Map<String, dynamic>;
      expect((body['values'] as Map)['cnic'], '35202-1234567-8');
      expect(render.url.queryParameters['format'], 'docx');
      expect(find.byKey(const Key('document-ready')), findsOneWidget);

      await tester.tap(find.byKey(const Key('download-docx')));
      await tester.pumpAndSettle();
      expect(files.saved, ['$_id.docx']);
      await tester.tap(find.byKey(const Key('download-pdf')));
      await tester.pumpAndSettle();
      expect(files.saved.last, '$_id.pdf');
      expect(backend.requests.where((r) => r.url.queryParameters['format'] == 'pdf'), hasLength(1));

      final before = files.cleared;
      await tester.ensureVisible(find.byKey(const Key('done')));
      await tester.tap(find.byKey(const Key('done')));
      await tester.pumpAndSettle();
      // the form is gone, and its temporary copies were asked to be deleted
      expect(find.byKey(const Key('document-ready')), findsNothing);
      expect(files.cleared, greaterThan(before));
      // nothing typed is kept by the app's state
      for (final secret in ['Ayesha', '35202']) {
        expect(find.textContaining(secret), findsNothing);
      }
    });

    testWidgets('previews inside the app, without another app and without saving anything', (tester) async {
      final backend = Backend();
      final files = FakeFiles();
      await _open(tester, backend, files, at: '/documents/$_id');
      await _fill(tester);
      await tester.ensureVisible(find.byKey(const Key('create-document')));
      await tester.tap(find.byKey(const Key('create-document')));
      await tester.pumpAndSettle();
      await tester.tap(find.byKey(const Key('preview')));
      await tester.pumpAndSettle();
      expect(find.byKey(const Key('preview-page-1')), findsOneWidget);
      expect(find.text('Preview · 1 page'), findsOneWidget);
      expect(files.saved, isEmpty);
      expect(files.opened, isEmpty);
      final sent = backend.requests.singleWhere((r) => r.url.path.endsWith('/preview'));
      expect(sent.method, 'POST');
      expect(sent.url.toString(), isNot(contains('35202')));

      await tester.pageBack();
      await tester.pumpAndSettle();
      expect(find.byKey(const Key('document-ready')), findsOneWidget);
    });

    testWidgets('lays the document out for the chosen paper and header height', (tester) async {
      final backend = Backend();
      await _open(tester, backend, FakeFiles(), at: '/documents/$_id');
      final paper = DocumentDetail.fromJson(_fixture['/v1/documents/templates/$_id'] as Map<String, dynamic>).paper!;
      // the advice says whether an official source backs the size, and links to what was read
      expect(find.byKey(const Key('paper-size')), findsOneWidget);
      expect(find.text(paper.advice), findsOneWidget);
      expect(find.text('Size not confirmed by an official source.'), findsOneWidget);
      expect(find.textContaining('Source: '), findsWidgets);

      await _fill(tester);
      await tester.ensureVisible(find.byKey(const Key('paper-size')));
      await tester.tap(find.byKey(const Key('paper-size')));
      await tester.pumpAndSettle();
      await tester.tap(find.textContaining('Foolscap').last);
      await tester.pumpAndSettle();
      if (find.byKey(const Key('top-margin')).evaluate().isEmpty) {
        await tester.ensureVisible(find.byType(SwitchListTile));
        await tester.tap(find.byType(SwitchListTile));
        await tester.pumpAndSettle();
      }
      await tester.ensureVisible(find.byKey(const Key('top-margin')));
      await tester.enterText(find.byKey(const Key('top-margin')), '999');
      await tester.ensureVisible(find.byKey(const Key('create-document')));
      await tester.tap(find.byKey(const Key('create-document')));
      await tester.pumpAndSettle();
      expect(find.text('Enter a height from 0 to 200 millimetres.'), findsOneWidget);
      expect(backend.requests.where((r) => r.url.path.endsWith('/render')), isEmpty);

      await tester.enterText(find.byKey(const Key('top-margin')), '95');
      await tester.ensureVisible(find.byKey(const Key('create-document')));
      await tester.tap(find.byKey(const Key('create-document')));
      await tester.pumpAndSettle();
      final body = jsonDecode(backend.requests.singleWhere((r) => r.url.path.endsWith('/render')).body) as Map;
      expect(body['paper_size'], 'foolscap');
      expect(body['top_margin_mm'], 95);
      expect(body['estamp_margin'], true);
      expect(find.textContaining('Foolscap'), findsOneWidget);
      expect(find.textContaining('Actual size'), findsOneWidget);
    });

    testWidgets('a server refusal marks the field it names', (tester) async {
      final backend = Backend()
        ..renderStatus = 422
        ..renderError = {
          'detail': {
            'code': 'validation_failed',
            'message': 'Some fields need attention.',
            'fields': [
              {'field': 'father_name', 'message': 'The server does not like this.'},
            ],
          },
        };
      await _open(tester, backend, FakeFiles(), at: '/documents/$_id');
      await _fill(tester);
      await tester.ensureVisible(find.byKey(const Key('create-document')));
      await tester.tap(find.byKey(const Key('create-document')));
      await tester.pumpAndSettle();
      expect(find.text('The server does not like this.'), findsOneWidget);
      expect(find.byKey(const Key('document-ready')), findsNothing);
    });

    testWidgets('a document an advocate usually handles shows the notice before the form', (tester) async {
      await _open(tester, Backend(), FakeFiles(), at: '/documents/criminal-complaint');
      expect(find.byKey(const Key('lawyer-notice')), findsOneWidget);
      expect(find.textContaining('usually drafted, signed and filed by an advocate'), findsOneWidget);
      expect(find.byKey(const Key('create-document')), findsNothing);
      await tester.tap(find.byKey(const Key('lawyer-continue')));
      await tester.pumpAndSettle();
      expect(find.byKey(const Key('lawyer-banner')), findsOneWidget);
    });
  });

  group('the checklist', () {
    testWidgets('lists the steps that apply, with the honest label where the answer is not known', (tester) async {
      await _open(tester, Backend(), FakeFiles(), at: '/documents/$_id/checklist');
      expect(find.byKey(const Key('step-fill')), findsOneWidget);
      expect(find.byKey(const Key('step-sign')), findsOneWidget);
      expect(find.text('Check with the office or an advocate'), findsWidgets);
      await tester.tap(find.byKey(const Key('tick-fill')));
      await tester.pumpAndSettle();
      expect(find.textContaining('1 of'), findsOneWidget);
    });

    testWidgets('says how and where to submit, step by step, with the sources', (tester) async {
      await _open(tester, Backend(), FakeFiles(), at: '/documents/$_id/checklist');
      final step = find.byKey(const Key('step-procedure'));
      expect(step, findsOneWidget);
      expect(find.descendant(of: step, matching: find.textContaining(RegExp(r'^1\. '))), findsOneWidget);
      expect(find.descendant(of: step, matching: find.textContaining('Source: ')), findsWidgets);
    });
  });

  group('template management', () {
    testWidgets('says when the server has it switched off', (tester) async {
      await _open(tester, Backend(), FakeFiles(), at: '/documents/manage');
      expect(find.textContaining('NIZAM_DOCUMENTS_ADMIN_TOKEN'), findsOneWidget);
      expect(find.byKey(const Key('admin-token')), findsNothing);
    });

    testWidgets('a wrong token is refused, the right one lists templates and approves one', (tester) async {
      final backend = Backend()..managementEnabled = true;
      backend.statuses[_id] = 'draft';
      await _open(tester, backend, FakeFiles(), at: '/documents/manage');
      await tester.enterText(find.byKey(const Key('admin-token')), 'wrong-token');
      await tester.tap(find.byKey(const Key('admin-unlock')));
      await tester.pumpAndSettle();
      expect(find.text('That token was not accepted.'), findsOneWidget);

      await tester.enterText(find.byKey(const Key('admin-token')), 'right-token');
      await tester.tap(find.byKey(const Key('admin-unlock')));
      await tester.pumpAndSettle();
      expect(find.byKey(const Key('managed-$_id')), findsOneWidget);
      expect(find.textContaining('Licence: unknown'), findsWidgets);

      await tester.ensureVisible(find.byKey(const Key('approve-$_id')));
      await tester.tap(find.byKey(const Key('approve-$_id')));
      await tester.pumpAndSettle();
      await tester.enterText(find.byKey(const Key('reviewer-name')), 'A Reviewer');
      await tester.tap(find.text('Approve').last);
      await tester.pumpAndSettle();
      final review = backend.requests.singleWhere((r) => r.url.path.endsWith('/review'));
      expect(jsonDecode(review.body), {'status': 'approved', 'reviewer': 'A Reviewer'});
      expect(review.headers['X-Documents-Admin-Token'], 'right-token');
    });

    testWidgets('uploading a .zip sends the file as a draft and says so', (tester) async {
      final backend = Backend()..managementEnabled = true;
      final files = FakeFiles()..toPick = (name: 'pack.zip', bytes: Uint8List.fromList([80, 75, 3, 4]));
      await _open(tester, backend, files, at: '/documents/manage');
      await tester.enterText(find.byKey(const Key('admin-token')), 'right-token');
      await tester.tap(find.byKey(const Key('admin-unlock')));
      await tester.pumpAndSettle();
      await tester.ensureVisible(find.byKey(const Key('upload-template')));
      await tester.tap(find.byKey(const Key('upload-template')));
      await tester.pumpAndSettle();
      final upload = backend.requests.singleWhere((r) => r.method == 'POST' && r.url.path == '/v1/documents/admin/templates');
      expect(upload.headers['content-type'], startsWith('multipart/form-data'));
      expect(upload.headers['X-Documents-Admin-Token'], 'right-token');
      expect(find.textContaining('Added "'), findsOneWidget);
    });

    testWidgets('removing asks first', (tester) async {
      final backend = Backend()..managementEnabled = true;
      await _open(tester, backend, FakeFiles(), at: '/documents/manage');
      await tester.enterText(find.byKey(const Key('admin-token')), 'right-token');
      await tester.tap(find.byKey(const Key('admin-unlock')));
      await tester.pumpAndSettle();
      await tester.ensureVisible(find.byKey(const Key('remove-$_id')));
      await tester.tap(find.byKey(const Key('remove-$_id')));
      await tester.pumpAndSettle();
      expect(backend.requests.where((r) => r.method == 'DELETE'), isEmpty);
      await tester.tap(find.text('Remove').last);
      await tester.pumpAndSettle();
      expect(backend.requests.where((r) => r.method == 'DELETE').single.url.path, endsWith('/admin/templates/$_id'));
    });
  });
}
