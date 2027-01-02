import 'dart:convert';
import 'dart:io';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:nizam_app/data/library_repository.dart';
import 'package:nizam_app/domain/starting_points.dart';
import 'package:nizam_app/main.dart';
import 'package:nizam_app/presentation/document_assistant.dart';
import 'package:nizam_app/state/library_state.dart';

/// How a case goes, stage by stage (docs/06 §10, D-495).
http.Response _json(Object body) => http.Response.bytes(utf8.encode(jsonEncode(body)), 200, headers: {'content-type': 'application/json'});

Map<String, Object?> _stage(String say, String unit, String quote, [String? court]) => {
      'say': say, 'court': court, 'law': {'quote': quote, 'rests_on': {'provision_id': unit, 'citation': 'Code of Criminal Procedure, 1898, $unit'}}};

void main() {
  test('every starting point that names a course names one the server offers', () {
    final keys = RegExp(r'^(\w+):$', multiLine: true).allMatches(File('../../nizam/domain/course/course.yaml').readAsStringSync()).map((m) => m[1]).toSet();
    final named = {for (final m in ReadingMode.values) for (final s in startingPoints(m)) if (s.course != null) s.course};
    expect(named, {'criminal', 'civil'});
    expect(named.difference(keys), isEmpty);
  });

  testWidgets('the area, then the stages of the court chosen, the law a tap below, on a small phone', (tester) async {
    tester.view.physicalSize = const Size(340, 740);
    tester.view.devicePixelRatio = 1;
    tester.platformDispatcher.textScaleFactorTestValue = 1.3;
    addTearDown(tester.view.reset);
    addTearDown(tester.platformDispatcher.clearTextScaleFactorTestValue);
    final asked = <String>[];
    final client = MockClient((request) async {
      if (request.url.path == '/v1/courses') {
        return _json({'courses': [{'key': 'criminal', 'say': 'How a criminal case goes', 'say_ur': 'فوجداری مقدمہ', 'line': 'From the report to the appeal'}]});
      }
      if (request.url.path == '/v1/courses/criminal') {
        asked.add(request.url.queryParameters['area']!);
        final held = request.url.queryParameters['area'] == 'punjab';
        return _json({
          'key': 'criminal', 'say': 'How a criminal case goes', 'why': held ? null : 'The law held here does not set out these stages for the area chosen.', 'notes': ['Some matters have their own courts.'], 'note': 'This is what the law prints.',
          'parts': [
            if (held) {'say': 'The report', 'where': 'fir', 'limit': null, 'fee': null, 'courtroom': false, 'steps': [_stage('The police write it down', 's. 154', 'shall be reduced to writing')]},
            if (held) {'say': 'The trial', 'where': null, 'limit': null, 'fee': null, 'courtroom': true, 'steps': [
              _stage('The charge is read', 's. 265E', 'The charge shall be read', 'session'), _stage('A Magistrate writes the charge', 's. 242', 'a formal charge shall be framed', 'magistrate')]},
          ],
        });
      }
      return http.Response('{}', 404);
    });
    final container = ProviderContainer(overrides: [repositoryProvider.overrideWithValue(LibraryRepository(client, 'http://test'))]);
    addTearDown(container.dispose);
    await tester.pumpWidget(UncontrolledProviderScope(container: container, child: const NizamApp()));
    await tester.pump();
    container.read(routerProvider).go('/course/criminal');
    await tester.pumpAndSettle();
    Finder list() => find.byType(Scrollable).last;
    Future<void> tap(Finder f) async {
      await tester.scrollUntilVisible(f, 100, scrollable: list());
      await tester.ensureVisible(f);
      await tester.pumpAndSettle();
      await tester.tap(f);
      await tester.pumpAndSettle();
    }

    expect(asked, isEmpty);
    await tap(find.text('Punjab').last);
    await tester.scrollUntilVisible(find.text('The charge is read'), 100, scrollable: list());
    // an everyday reader sees what comes next, not the Code, until a stage is tapped
    expect(find.textContaining('The charge shall be read'), findsNothing);
    await tap(find.text('The charge is read'));
    expect(find.text('The charge shall be read …'), findsOneWidget);
    expect(find.text('Code of Criminal Procedure, 1898, s. 265E'), findsOneWidget);
    expect(find.text('A Magistrate writes the charge'), findsNothing);
    await tester.scrollUntilVisible(find.text('Magistrate'), -100, scrollable: list());
    await tap(find.text('Magistrate'));
    await tester.scrollUntilVisible(find.text('A Magistrate writes the charge'), 100, scrollable: list());
    expect(find.text('The charge is read'), findsNothing);
    await tester.scrollUntilVisible(find.byType(Switch), -100, scrollable: list());
    await tap(find.byType(Switch));
    await tester.scrollUntilVisible(find.text('… a formal charge shall be framed …'), 100, scrollable: list());
    await tester.scrollUntilVisible(find.text('Gilgit-Baltistan'), -100, scrollable: list());
    await tap(find.text('Gilgit-Baltistan'));
    expect(find.textContaining('does not set out these stages'), findsOneWidget);
    expect(asked, ['punjab', 'gb']);
    expect(tester.takeException(), isNull);
  });

  testWidgets('an answer about how a case goes offers the whole course', (tester) async {
    await tester.pumpWidget(const MaterialApp(home: Scaffold(body: BeforeFiling(courses: [{'key': 'criminal', 'say': 'How a criminal case goes'}]))));
    expect(find.widgetWithText(ActionChip, 'How a criminal case goes'), findsOneWidget);
  });
}
