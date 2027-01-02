import 'dart:convert';
import 'dart:io';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:nizam_app/data/documents_repository.dart';
import 'package:nizam_app/data/library_repository.dart';
import 'package:nizam_app/domain/starting_points.dart';
import 'package:nizam_app/main.dart';
import 'package:nizam_app/presentation/discover.dart';
import 'package:nizam_app/presentation/start_here.dart';
import 'package:nizam_app/state/documents_state.dart';
import 'package:nizam_app/state/library_state.dart';

/// D-465: each reader starts from what brings them. Every button must lead somewhere that exists.
void main() {
  final all = {for (final m in ReadingMode.values) m: startingPoints(m)};

  test('ids are unique, and every starting point has something to ask and something to read', () {
    final ids = [for (final l in all.values) for (final s in l) s.id];
    expect(ids.toSet().length, ids.length);
    for (final s in all.values.expand((l) => l)) {
      expect(startingPoint(s.id), same(s));
      // a label names no section: that is the record's work (INV-1)
      for (final label in [s.title, s.line, ...s.papers.values]) {
        expect(label, isNot(matches(RegExp(r'\d'))), reason: s.id);
      }
      expect(s.questions, isNotEmpty, reason: s.id);
      expect(s.laws.isNotEmpty || s.judgments.isNotEmpty, isTrue, reason: s.id);
      expect(startingIcon(s.icon), isNot(Icons.arrow_forward), reason: '${s.id}: ${s.icon}');
    }
    expect(startingPoint('nothing-like-this'), isNull);
  });

  test('every paper a button opens is a paper this app can make', () {
    final held = {
      for (final f in Directory('../../data/documents/templates').listSync(recursive: true).whereType<File>().where((f) => f.path.endsWith('template.json')))
        (jsonDecode(f.readAsStringSync()) as Map)['id'] as String
    };
    expect(held, isNotEmpty);
    for (final s in all.values.expand((l) => l)) {
      for (final id in s.papers.keys) {
        expect(held, contains(id), reason: s.id);
      }
    }
  });

  test('a help line names its number and the page it was read from', () {
    for (final h in all.values.expand((l) => l).expand((s) => s.help)) {
      expect(h.number, matches(RegExp(r'^[0-9-]{2,12}$')));
      expect(Uri.parse(h.source).scheme, 'https');
    }
  });

  test('the home page holds the same parts for every reader, in that reader\'s order', () {
    final everyday = DiscoverScreen.order(ReadingMode.everyday).toSet();
    for (final m in ReadingMode.values) {
      final order = DiscoverScreen.order(m);
      expect(order.toSet(), everyday);
      expect(order.length, everyday.length);
      expect(order.first, 'start');
    }
  });

  Future<void> open(WidgetTester t, {List<String>? served, Size size = const Size(390, 844), double textScale = 1}) async {
    t.view.physicalSize = size;
    t.view.devicePixelRatio = 1;
    t.platformDispatcher.textScaleFactorTestValue = textScale;
    addTearDown(t.view.reset);
    addTearDown(t.platformDispatcher.clearAllTestValues);
    final library = LibraryRepository(MockClient((req) async => http.Response(
        jsonEncode({'as_of': '2027-01-02', 'mode': 'x', 'notice': 'x', 'items': [], 'next_cursor': null}), 200)), 'http://x');
    final c = ProviderContainer(overrides: [
      repositoryProvider.overrideWithValue(library),
      documentsRepositoryProvider.overrideWithValue(DocumentsRepository(MockClient((req) async => served == null
          ? http.Response('{}', 503)
          : http.Response(jsonEncode([for (final id in served) {'id': id, 'category': 'c', 'category_name': 'C', 'title': id, 'purpose': 'p',
              'language': 'en', 'status': 'approved', 'document_kind': 'x', 'needs_lawyer': false}]), 200)), 'http://x')),
    ]);
    addTearDown(c.dispose);
    await t.pumpWidget(UncontrolledProviderScope(container: c, child: const NizamApp()));
    for (var i = 0; i < 6; i++) {
      await t.pump(const Duration(milliseconds: 200));
    }
  }

  Future<void> settle(WidgetTester t) async {
    for (var i = 0; i < 8; i++) {
      await t.pump(const Duration(milliseconds: 150));
    }
  }

  final page = find.descendant(of: find.byType(ListView), matching: find.byType(Scrollable));

  testWidgets('the reader chosen on the home page decides what it offers', (t) async {
    await open(t);
    await t.scrollUntilVisible(find.byKey(const Key('reader-lawyer')), 200, scrollable: page.first);
    expect(find.text(startingHeading(ReadingMode.everyday)), findsOneWidget);
    await t.ensureVisible(find.byKey(const Key('reader-lawyer')));
    await t.pump();
    await t.tap(find.byKey(const Key('reader-lawyer')));
    await settle(t);
    expect(find.text(startingHeading(ReadingMode.lawyer)), findsOneWidget);
    expect(find.text(startingPoints(ReadingMode.lawyer).first.title), findsOneWidget);
    expect(find.text(startingPoints(ReadingMode.everyday).first.title), findsNothing);
  });

  testWidgets('a starting point opens its page, with the number to call in danger at the top', (t) async {
    await open(t);
    final point = startingPoints(ReadingMode.everyday).firstWhere((s) => s.help.contains(emergencyLine));
    final tile = find.text(point.title);
    await t.scrollUntilVisible(tile, 200, scrollable: page.first);
    await t.ensureVisible(tile);
    await t.pump();
    await t.tap(tile);
    await settle(t);
    expect(find.text('Call 15'), findsOneWidget);
    expect(t.getTopLeft(find.text('Call 15')).dy, lessThan(t.getTopLeft(find.text(point.questions.first)).dy));
  });

  testWidgets('a paper the server does not serve gets no button', (t) async {
    final point = startingPoint('police')!;
    for (final served in [<String>[point.papers.keys.first], null]) {
      await open(t, served: served, size: const Size(390, 2400));
      ProviderScope.containerOf(t.element(find.byType(DiscoverScreen))).read(routerProvider).push('/start/police');
      await settle(t);
      expect(find.text(point.papers.values.first), findsOneWidget);
      expect(find.text(point.papers.values.last), served == null ? findsOneWidget : findsNothing);
      await t.pumpWidget(const SizedBox());
    }
  });

  for (final (size, scale) in const [(Size(320, 640), 1.0), (Size(390, 844), 2.0), (Size(1200, 900), 1.0)]) {
    testWidgets('nothing overflows at $size with text at $scale', (t) async {
      await open(t, size: size, textScale: scale);
      await t.drag(page.first, const Offset(0, -900));
      await settle(t);
      expect(t.takeException(), isNull);
      for (final s in [all[ReadingMode.everyday]![2], all[ReadingMode.judge]!.first]) {
        final c = ProviderScope.containerOf(t.element(find.byType(DiscoverScreen, skipOffstage: false)));
        c.read(routerProvider).go('/start/${s.id}');
        await settle(t);
        await t.drag(page.first, const Offset(0, -600));
        await settle(t);
        expect(t.takeException(), isNull);
        c.read(routerProvider).go('/');
        await settle(t);
      }
    });
  }
}
