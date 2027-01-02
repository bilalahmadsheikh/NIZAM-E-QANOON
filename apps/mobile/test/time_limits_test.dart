import 'dart:convert';
import 'dart:io';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:nizam_app/data/library_repository.dart';
import 'package:nizam_app/domain/limits.dart';
import 'package:nizam_app/domain/starting_points.dart';
import 'package:nizam_app/main.dart';
import 'package:nizam_app/state/library_state.dart';

/// Time limits (docs/06 §7): the reader chooses the case in the law's words, gives a date, and sees the last day with its steps.
Map<String, Object?> _case(String id, {String? why, bool special = false, String kind = 'suit'}) => {
      'provision_id': id, 'citation': 'Limitation Act, 1908, Art. $id', 'kind': kind, 'special': special, 'what': 'For money payable for money lent',
      'period': why == null ? 'Three years' : null, 'begins': 'When the loan is made', 'text': 'x', 'clauses': [], 'copies': kind == 'appeal',
      'why_not': why, 'other_print': null, 'held_from': null,
    };

Map<String, Object?> _line(String code, String say, {String? day, String? on}) => {
      'code': code, 'say': say, 'day': day, 'days': null, 'rests_on': on == null ? null : {'provision_id': on, 'citation': on},
    };

http.Response _json(Object body, [int status = 200]) => http.Response.bytes(utf8.encode(jsonEncode(body)), status, headers: {'content-type': 'application/json'});

void main() {
  test('a time from today is said in the unit a person would use', () {
    expect([fromToday(0), fromToday(1), fromToday(45), fromToday(200), fromToday(1100)],
        ['today', 'tomorrow', '45 days from today', 'about 7 months from today', 'about 3 years from today']);
  });

  test('every starting point that names a time limit names one the server offers', () {
    final yaml = File('../../nizam/domain/limitation/cases.yaml').readAsStringSync();
    final keys = RegExp(r'^\s+- \{key: (\w+), for:', multiLine: true).allMatches(yaml).map((m) => m[1]).toSet();
    final named = {for (final m in ReadingMode.values) for (final s in startingPoints(m)) if (s.limit != null && s.limit!.isNotEmpty) s.limit};
    expect(named, isNotEmpty);
    expect(named.difference(keys), isEmpty);
  });

  testWidgets('from what happened to the last day, on a small phone at twice the text size', (tester) async {
    tester.view.physicalSize = const Size(340, 740);
    tester.view.devicePixelRatio = 1;
    tester.platformDispatcher.textScaleFactorTestValue = 1.3;
    addTearDown(tester.view.reset);
    addTearDown(tester.platformDispatcher.clearTextScaleFactorTestValue);
    final sent = <Map<String, dynamic>>[];
    final client = MockClient((request) async {
      switch (request.url.path) {
        case '/v1/limitation/situations':
          return _json({'groups': [{'key': 'money', 'say': 'Money owed', 'ur': 'رقم', 'situations': [{'key': 'money_lent', 'say': 'Someone has not paid back money', 'say_ur': 'پیسے'}]}]});
        case '/v1/limitation/cases':
          expect(request.url.queryParameters, {'area': 'sindh', 'situation': 'money_lent'});
          return _json({'as_of': '2027-01-02', 'adopted': false, 'cases': [_case('57'), _case('154', why: 'print_looks_wrong')]});
        case '/v1/limitation/last-day':
          sent.add(jsonDecode(request.body) as Map<String, dynamic>);
          return _json({'status': 'complete', 'case': _case('57'), 'note': 'This is what the law prints.', 'begins': '2024-03-15', 'base': '2027-03-15', 'last_day': '2027-03-15',
            'sunday': false, 'passed': false, 'days_left': 72, 'steps': [_line('first_day_left_out', 'The day it happened is left out.', day: '2024-03-15', on: 'Limitation Act, 1908, s. 12(1)')],
            'conditions': [], 'rules': [_line('late', 'One filed after its time is dismissed.', on: 'Limitation Act, 1908, s. 3')], 'may_change': []});
      }
      return http.Response('{}', 404);
    });
    final container = ProviderContainer(overrides: [repositoryProvider.overrideWithValue(LibraryRepository(client, 'http://test'))]);
    addTearDown(container.dispose);
    await tester.pumpWidget(UncontrolledProviderScope(container: container, child: const NizamApp()));
    await tester.pump();
    container.read(routerProvider).go('/limits');
    await tester.pumpAndSettle();
    await tester.scrollUntilVisible(find.text('Someone has not paid back money'), 200, scrollable: find.byType(Scrollable).last);
    await tester.tap(find.text('Someone has not paid back money'));
    await tester.pumpAndSettle();
    // no area, no time: the law differs between them
    expect(find.textContaining('Choose where the case is'), findsOneWidget);
    await tester.ensureVisible(find.text('Sindh').last);
    await tester.pumpAndSettle();
    await tester.tap(find.text('Sindh').last);
    await tester.pumpAndSettle();
    await tester.scrollUntilVisible(find.text('Three years'), 150, scrollable: find.byType(Scrollable).last);
    expect(find.text('When the loan is made'), findsOneWidget);
    await tester.tap(find.text('Three years'));
    await tester.pumpAndSettle();
    await tester.scrollUntilVisible(find.byKey(const Key('begins')), 150, scrollable: find.byType(Scrollable).last);
    await tester.tap(find.byKey(const Key('begins')));
    await tester.pumpAndSettle();
    await tester.tap(find.text('OK'));
    await tester.pumpAndSettle();
    expect(sent.single.keys.toSet(), {'provision_id', 'area', 'begins'});
    await tester.scrollUntilVisible(find.text('Monday, 15 March 2027'), 150, scrollable: find.byType(Scrollable).last);
    await tester.scrollUntilVisible(find.text('Limitation Act, 1908, s. 3'), 200, scrollable: find.byType(Scrollable).last);
    // the day can be kept: the page for it opens with the day and the law it was counted under already there (D-480)
    await tester.scrollUntilVisible(find.text('Keep this date'), 200, scrollable: find.byType(Scrollable).last);
    await tester.ensureVisible(find.text('Keep this date'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Keep this date'));
    await tester.pumpAndSettle();
    expect(find.text('Monday, 15 March 2027'), findsOneWidget);
    expect(find.textContaining('Counted under'), findsOneWidget);
    expect(tester.takeException(), isNull);
  });

  testWidgets('a row whose printed time cannot be right is shown but leads to no date', (tester) async {
    final client = MockClient((request) async => request.url.path == '/v1/limitation/cases'
        ? _json({'as_of': '2027-01-02', 'adopted': true, 'cases': [_case('154', why: 'print_looks_wrong', kind: 'appeal')]})
        : _json({'groups': []}));
    final container = ProviderContainer(overrides: [repositoryProvider.overrideWithValue(LibraryRepository(client, 'http://test'))]);
    addTearDown(container.dispose);
    container.read(territoryProvider.notifier).choose('ajk');
    await tester.pumpWidget(UncontrolledProviderScope(container: container, child: const NizamApp()));
    await tester.pump();
    container.read(routerProvider).go('/limits/cases?q=appeal');
    await tester.pumpAndSettle();
    await tester.scrollUntilVisible(find.textContaining('cannot be right'), 150, scrollable: find.byType(Scrollable).last);
    expect(find.text('Three years'), findsNothing);
    expect(find.byIcon(Icons.chevron_right), findsNothing);
  });
}
