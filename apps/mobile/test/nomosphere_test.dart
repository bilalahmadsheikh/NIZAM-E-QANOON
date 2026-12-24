import 'dart:convert';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:nizam_app/data/nomosphere_client.dart';
import 'package:nizam_app/presentation/nomosphere.dart';

http.Response _json(Object body, [int code = 200]) => http.Response(jsonEncode(body), code);

void main() {
  testWidgets('a submission shows the replies and the answering model', (tester) async {
    final client = MockClient((request) async {
      switch (request.url.path) {
        case '/ready':
          return _json({'ready': true, 'model': 'Qwen/Qwen3-14B', 'provider': 'kaggle'});
        case '/diaries':
          return _json({'diary_id': 'd1'});
        default:
          return _json({
            'new_turns': [
              {'speaker': 'student', 'text': 'My submission'},
              {'speaker': 'judge', 'text': 'Which link is unproved?'},
            ],
            'diary': {'status': 'in_hearing'},
          });
      }
    });
    await tester.pumpWidget(ProviderScope(
      overrides: [nomosphereClientProvider.overrideWithValue(NomosphereClient(client, 'http://test'))],
      child: const MaterialApp(home: NomosphereScreen()),
    ));
    await tester.pumpAndSettle();
    expect(find.textContaining('Qwen/Qwen3-14B'), findsOneWidget);
    await tester.enterText(find.byType(TextField), 'My submission');
    await tester.tap(find.text('Address the Court'));
    await tester.pumpAndSettle();
    expect(find.text('The Court'), findsOneWidget);
    expect(find.text('Which link is unproved?'), findsOneWidget);
  });

  test('the answering model names where it runs when the service says (D-419)', () async {
    final modal = NomosphereClient(MockClient((_) async =>
        _json({'ready': true, 'model': 'Qwen/Qwen4-35B-A3B', 'provider': 'kaggle', 'host': 'modal'})), 'http://test');
    expect((await modal.status()).provider, 'modal');
    final older = NomosphereClient(MockClient((_) async =>
        _json({'ready': true, 'model': 'Qwen/Qwen4-35B-A3B', 'provider': 'kaggle', 'host': null})), 'http://test');
    expect((await older.status()).provider, 'kaggle');
  });

  test('a service error is reported in its own words', () async {
    final client = NomosphereClient(MockClient((_) async => _json({'detail': 'model unavailable'}, 503)), 'http://test');
    await expectLater(client.openHearing(), throwsA(predicate((e) => '$e' == 'model unavailable')));
  });

  test('the judgment reads as text, with its review warning', () {
    final text = NomosphereClient.readableVerdict({
      'order': 'The appeal is allowed.',
      'reasons': [{'text': 'Identification is not established.'}],
      'review_status': 'Draft pending legal review.',
    });
    expect(text, startsWith('The appeal is allowed.'));
    expect(text, contains('Draft pending legal review.'));
    expect(text, isNot(contains('{')));
  });
}
