import 'dart:convert';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:nizam_app/data/library_repository.dart';
import 'package:nizam_app/domain/court_fee.dart';
import 'package:nizam_app/main.dart';
import 'package:nizam_app/state/library_state.dart';

/// The court fee (docs/06 §8, D-476): an amount as people write it, and the fee with the law each figure rests on.
http.Response _json(Object body) => http.Response.bytes(utf8.encode(jsonEncode(body)), 200, headers: {'content-type': 'application/json'});

void main() {
  test('an amount is read as people write it, and nothing else is', () {
    expect([for (final s in ['150000', '1,50,000', 'Rs. 150,000', '1.5 lakh', '2 crore', '12000.50', '150,000/-']) typedAmount(s)],
        ['150000', '150000', '150000', '150000', '20000000', '12000.50', '150000']);
    expect([for (final s in ['', '0', 'a lot', '5 to 6 lakh', '-4', '12 March']) typedAmount(s)], everyElement(isNull));
    expect([rupees('15'), rupees('11250.00'), rupees('1234567.5')], ['15', '11,250', '1,234,567.50']);
  });

  testWidgets('the area and the amount are asked for, then the fee with its law, on a small phone', (tester) async {
    tester.view.physicalSize = const Size(340, 740);
    tester.view.devicePixelRatio = 1;
    tester.platformDispatcher.textScaleFactorTestValue = 1.3;
    addTearDown(tester.view.reset);
    addTearDown(tester.platformDispatcher.clearTextScaleFactorTestValue);
    final sent = <Map<String, dynamic>>[];
    final client = MockClient((request) async {
      switch (request.url.path) {
        case '/v1/court-fee/kinds':
          return _json({'kinds': [
            {'key': 'criminal', 'say': 'A criminal case', 'say_ur': 'فوجداری', 'about': 'A complaint', 'amount': false},
            {'key': 'claim', 'say': 'A claim for money', 'say_ur': 'رقم', 'about': 'Money owed', 'amount': true},
          ]});
        case '/v1/court-fee':
          final b = jsonDecode(request.body) as Map<String, dynamic>;
          sent.add(b);
          final law = {'provision_id': '7', 'citation': 'Court Fees Act, 1870, Sch. I'};
          return b['kind'] == 'criminal'
              ? _json({'status': 'none', 'amount': '0.00', 'lines': [{'say': 'No fee in a criminal case.', 'rests_on': law}], 'why': null, 'notes': [], 'valued_by': null, 'note': 'Lawyers cost more.'})
              : _json({'status': 'not_settled', 'amount': null, 'lines': [], 'why': 'The rate is not held.', 'notes': ['Ask the filing counter.'], 'valued_by': law, 'note': 'Lawyers cost more.'});
      }
      return http.Response('{}', 404);
    });
    final container = ProviderContainer(overrides: [repositoryProvider.overrideWithValue(LibraryRepository(client, 'http://test'))]);
    addTearDown(container.dispose);
    await tester.pumpWidget(UncontrolledProviderScope(container: container, child: const NizamApp()));
    await tester.pump();
    container.read(routerProvider).go('/fees');
    await tester.pumpAndSettle();
    Future<void> tap(String s) async {
      await tester.scrollUntilVisible(find.text(s), 120, scrollable: find.byType(Scrollable).last);
      await tester.ensureVisible(find.text(s));
      await tester.pumpAndSettle();
      await tester.tap(find.text(s));
      await tester.pumpAndSettle();
    }

    await tap('A criminal case');
    expect(sent, isEmpty);
    await tester.scrollUntilVisible(find.textContaining('Choose where the case is'), 120, scrollable: find.byType(Scrollable).last);
    await tester.drag(find.byType(ListView).last, const Offset(0, 2000));
    await tester.pumpAndSettle();
    await tap('Punjab');
    expect(sent.single, {'kind': 'criminal', 'area': 'punjab'});
    await tester.scrollUntilVisible(find.text('Court Fees Act, 1870, Sch. I'), 120, scrollable: find.byType(Scrollable).last);
    expect(find.text('No court fee'), findsOneWidget);

    // the other kinds folded away when one was chosen
    expect(find.text('A claim for money'), findsNothing);
    await tester.drag(find.byType(ListView).last, const Offset(0, 2000));
    await tester.pumpAndSettle();
    await tap('Change');
    await tap('A claim for money');
    await tester.scrollUntilVisible(find.byType(TextField), 120, scrollable: find.byType(Scrollable).last);
    await tester.enterText(find.byType(TextField), 'a lot');
    await tester.pump(const Duration(milliseconds: 600));
    await tester.pumpAndSettle();
    expect(find.text('Write one amount, like 150,000'), findsOneWidget);
    expect(sent, hasLength(1));
    await tester.enterText(find.byType(TextField), '2 lakh');
    await tester.pump(const Duration(milliseconds: 600));
    await tester.pumpAndSettle();
    expect(sent.last, {'kind': 'claim', 'area': 'punjab', 'amount': '200000'});
    await tester.scrollUntilVisible(find.text('Lawyers cost more.'), 120, scrollable: find.byType(Scrollable).last);
    expect(find.text('The rate is not held.'), findsOneWidget);
    expect(tester.takeException(), isNull);
  });
}
