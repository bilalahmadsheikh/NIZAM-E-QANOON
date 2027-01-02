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
import 'package:nizam_app/state/library_state.dart';

/// Where to go (docs/06 §8, D-477): the reader says what happened and where, and sees the court with the law's own words.
http.Response _json(Object body) => http.Response.bytes(utf8.encode(jsonEncode(body)), 200, headers: {'content-type': 'application/json'});

void main() {
  test('every starting point that names a place names one the server offers', () {
    final keys = RegExp(r'^  - key: (\w+)', multiLine: true).allMatches(File('../../nizam/domain/forum/forum.yaml').readAsStringSync()).map((m) => m[1]).toSet();
    final named = {for (final m in ReadingMode.values) for (final s in startingPoints(m)) if (s.where != null && s.where!.isNotEmpty) s.where};
    expect(named, isNotEmpty);
    expect(named.difference(keys), isEmpty);
  });

  testWidgets('the area is asked for, then the court, its words and what comes next, on a small phone', (tester) async {
    tester.view.physicalSize = const Size(340, 740);
    tester.view.devicePixelRatio = 1;
    tester.platformDispatcher.textScaleFactorTestValue = 1.3;
    addTearDown(tester.view.reset);
    addTearDown(tester.platformDispatcher.clearTextScaleFactorTestValue);
    final asked = <String>[];
    final client = MockClient((request) async {
      if (request.url.path == '/v1/forum/troubles') {
        return _json({'groups': [{'key': 'property', 'say': 'House and land', 'troubles': [{'key': 'rent', 'say': 'A dispute between landlord and tenant', 'say_ur': 'کرایہ', 'emergency': true}]}]});
      }
      if (request.url.path == '/v1/forum') {
        asked.add(request.url.queryParameters['area']!);
        final held = request.url.queryParameters['area'] == 'punjab';
        return _json({
          'key': 'rent', 'say': 'A dispute between landlord and tenant', 'note': 'This is what the law prints.', 'limit': 'rent', 'fee': null, 'papers': ['tenancy-agreement'],
          'why': held ? null : 'The law held here does not name the court.',
          'steps': [
            if (held) {'stage': 'then', 'say': 'The other side is called', 'law': {'quote': 'shall issue notice', 'rests_on': {'provision_id': '8', 'citation': 'Punjab Rented Premises Act, 2009, s. 21'}}},
            if (held) {'stage': 'after', 'say': 'An appeal to the District Judge', 'law': {'quote': 'within thirty days', 'rests_on': {'provision_id': '9', 'citation': 'Punjab Rented Premises Act, 2009, s. 28'}}},
          ],
          'places': [if (held) {'go': 'The Rent Tribunal', 'when': null, 'note': null,
            'law': [{'quote': 'shall be filed in the Rent Tribunal', 'rests_on': {'provision_id': '7', 'citation': 'Punjab Rented Premises Act, 2009, s. 19'}}]}],
        });
      }
      return http.Response('{}', 404);
    });
    final container = ProviderContainer(overrides: [repositoryProvider.overrideWithValue(LibraryRepository(client, 'http://test'))]);
    addTearDown(container.dispose);
    await tester.pumpWidget(UncontrolledProviderScope(container: container, child: const NizamApp()));
    await tester.pump();
    container.read(routerProvider).go('/where');
    await tester.pumpAndSettle();
    Finder list() => find.byType(Scrollable).last;
    await tester.scrollUntilVisible(find.text('A dispute between landlord and tenant'), 120, scrollable: list());
    await tester.tap(find.text('A dispute between landlord and tenant'));
    await tester.pumpAndSettle();
    expect(asked, isEmpty);
    // somebody may be in danger: the number comes before any question
    expect(find.text('Call 15'), findsOneWidget);
    await tester.scrollUntilVisible(find.textContaining('Choose where it happened'), 120, scrollable: list());
    await tester.ensureVisible(find.text('Punjab').last);
    await tester.pumpAndSettle();
    await tester.tap(find.text('Punjab').last);
    await tester.pumpAndSettle();
    await tester.scrollUntilVisible(find.text('Punjab Rented Premises Act, 2009, s. 19'), 120, scrollable: list());
    expect(find.text('The Rent Tribunal'), findsOneWidget);
    expect(find.textContaining('shall be filed in the Rent Tribunal'), findsOneWidget);
    await tester.scrollUntilVisible(find.text('How long there is to file'), 120, scrollable: list());
    // the paper is not served, so no button for it
    expect(find.textContaining('Prepare:'), findsNothing);
    // and what follows, in order, each step with its own words and record
    await tester.scrollUntilVisible(find.text('Punjab Rented Premises Act, 2009, s. 28'), 120, scrollable: list());
    expect(tester.getTopLeft(find.text('If you disagree with the decision')).dy, greaterThan(tester.getTopLeft(find.text('The other side is called')).dy));
    expect(find.text('… within thirty days …'), findsOneWidget);
    await tester.scrollUntilVisible(find.text('Sindh'), -120, scrollable: list());
    await tester.ensureVisible(find.text('Sindh').last);
    await tester.pumpAndSettle();
    await tester.tap(find.text('Sindh').last);
    await tester.pumpAndSettle();
    await tester.scrollUntilVisible(find.textContaining('does not name the court'), 120, scrollable: list());
    expect(find.text('The Rent Tribunal'), findsNothing);
    expect(asked, ['punjab', 'sindh']);
    expect(tester.takeException(), isNull);
  });
}
