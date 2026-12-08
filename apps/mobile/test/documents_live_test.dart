// The app's repository against a RUNNING backend, to prove the two halves speak the same contract.
// Skipped unless a server is named. Start one on a COPY of the data (the management part adds and removes a template):
//
//   python tools/documents_dev_server.py --port 8091 --admin-token dev-token --data-dir <copy of data/documents>
//   flutter test test/documents_live_test.dart --dart-define=DOCUMENTS_LIVE_URL=http://127.0.0.1:8091 --dart-define=DOCUMENTS_LIVE_TOKEN=dev-token
import 'dart:convert';
import 'dart:io';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:nizam_app/data/documents_repository.dart';
import 'package:nizam_app/domain/documents_models.dart' show DocumentFormat;

const _url = String.fromEnvironment('DOCUMENTS_LIVE_URL');
const _token = String.fromEnvironment('DOCUMENTS_LIVE_TOKEN');

void main() {
  final skip = _url.isEmpty ? 'set --dart-define=DOCUMENTS_LIVE_URL to run against a server' : null;
  late DocumentsRepository repo;
  setUpAll(() => repo = DocumentsRepository(http.Client(), _url));

  test('health, categories, search, detail, checklist', () async {
    final health = await repo.health();
    expect(health.templates, greaterThan(0));
    final categories = await repo.categories();
    expect(categories, isNotEmpty);
    expect(categories.every((c) => c.count > 0), isTrue);
    final found = await repo.templates(q: 'cnic');
    expect(found.map((t) => t.id), contains('affidavit-for-cnic-loss'));
    final detail = await repo.detail('affidavit-for-cnic-loss');
    expect(detail.fields, isNotEmpty);
    final checklist = await repo.checklist('affidavit-for-cnic-loss');
    expect(checklist.covered, isTrue);
    expect(checklist.steps.first.order, 1);
  }, skip: skip);

  test('a filled document comes back as a real Word file and a real PDF', () async {
    final values = {
      'deponent_name': 'Ayesha Khan',
      'father_name': 'Bilal Khan',
      'age': '34',
      'cnic': '35202-1234567-8',
      'address': 'House 1, Lahore',
      'loss_date': '2026-01-02',
      'loss_place': 'Lahore',
    };
    final word = await repo.render('affidavit-for-cnic-loss', values);
    expect(String.fromCharCodes(word.take(2)), 'PK'); // a .docx is a zip
    expect(word.length, greaterThan(10000));
    final health = await repo.health();
    if (health.pdfAvailable) {
      final pdf = await repo.render('affidavit-for-cnic-loss', values, format: DocumentFormat.pdf);
      expect(String.fromCharCodes(pdf.take(5)), '%PDF-');
    }
  }, skip: skip);

  test('a bad value comes back as a field message that does not repeat it', () async {
    await expectLater(
      repo.render('affidavit-for-cnic-loss', {'cnic': 'SECRET-NOT-A-CNIC'}),
      throwsA(isA<DocumentFailure>()
          .having((e) => e.fieldErrors['cnic'], 'cnic message', isNotNull)
          .having((e) => e.fieldErrors.containsKey('deponent_name'), 'required name', true)
          .having((e) => e.message + e.fieldErrors.values.join(), 'text', isNot(contains('SECRET')))),
    );
  }, skip: skip);

  test('an unknown document is a 404 with a plain sentence', () async {
    await expectLater(repo.detail('no-such-document'),
        throwsA(isA<DocumentFailure>().having((e) => e.status, 'status', 404)));
  }, skip: skip);

  test('management: upload arrives as a draft, is approved, served, then removed', () async {
    if (_token.isEmpty) fail('set --dart-define=DOCUMENTS_LIVE_TOKEN');
    await expectLater(repo.adminTemplates('wrong'), throwsA(isA<DocumentFailure>().having((e) => e.status, 'status', 401)));
    final before = (await repo.adminTemplates(_token)).length;

    final source = File('../../data/documents/templates/affidavits/general-affidavit/template.docx').readAsBytesSync();
    final result = await repo.upload(
      _token,
      'live-test.docx',
      source,
      metadata: {'title': 'Live Test Notice', 'category': 'live_test', 'document_kind': 'affidavit'},
    );
    expect(result.document.summary.status, 'draft');
    expect(result.document.summary.id, 'live-test-notice');
    expect(result.document.licence, 'unknown');

    // a draft is not served to citizens
    await expectLater(repo.detail('live-test-notice'), throwsA(isA<DocumentFailure>().having((e) => e.status, 'status', 404)));
    await expectLater(repo.review(_token, 'live-test-notice', 'approved'), throwsA(isA<DocumentFailure>().having((e) => e.code, 'code', 'reviewer_required')));

    final approved = await repo.review(_token, 'live-test-notice', 'approved', reviewer: 'Live Test');
    expect(approved.summary.status, 'approved');
    final served = await repo.detail('live-test-notice');
    expect(served.fields, isNotEmpty);
    expect((await repo.categories()).map((c) => c.id), contains('live_test'));

    await repo.remove(_token, 'live-test-notice');
    expect((await repo.adminTemplates(_token)).length, before);
    await expectLater(repo.detail('live-test-notice'), throwsA(isA<DocumentFailure>().having((e) => e.status, 'status', 404)));
    expect(jsonEncode(await repo.categories().then((c) => c.map((e) => e.id).toList())), isNot(contains('live_test')));
  }, skip: skip);
}
