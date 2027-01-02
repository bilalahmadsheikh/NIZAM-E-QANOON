// D-468: the frame every page shares -- what is read, where, as at when -- and the Settings page.
import 'dart:io';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:nizam_app/domain/law_units.dart';
import 'package:nizam_app/main.dart';
import 'package:nizam_app/state/library_state.dart';

const _channel = MethodChannel('plugins.flutter.io/path_provider');

Future<ProviderContainer> _open(WidgetTester t, String route, {Size size = const Size(360, 780), double text = 1}) async {
  await (FontLoader('Karla')..addFont(rootBundle.load('assets/fonts/Karla.ttf'))).load();
  await (FontLoader('MaterialIcons')..addFont(rootBundle.load('fonts/MaterialIcons-Regular.otf'))).load();
  t.view.physicalSize = size;
  t.view.devicePixelRatio = 1;
  t.platformDispatcher.textScaleFactorTestValue = text;
  t.platformDispatcher.accessibilityFeaturesTestValue = const FakeAccessibilityFeatures(disableAnimations: true);
  addTearDown(t.view.reset);
  addTearDown(t.platformDispatcher.clearAllTestValues);
  final c = ProviderContainer();
  addTearDown(c.dispose);
  await t.pumpWidget(UncontrolledProviderScope(container: c, child: const NizamApp()));
  c.read(routerProvider).go(route);
  await t.pump();
  await t.pump(const Duration(seconds: 1));
  return c;
}

void main() {
  testWidgets('the reader, the area, the date and the answer\'s language all fit a 360 dp phone', (t) async {
    await _open(t, '/chat');
    for (final label in ['Everyday', 'All areas', 'Today', 'English']) {
      final shown = find.text(label).first;
      expect(t.getRect(shown).right, lessThanOrEqualTo(360), reason: '$label is cut off');
    }
    // the bottom bar's last label stays inside the bar
    expect(t.getRect(find.text('Documents').last).right, lessThan(342));
    await t.pump(const Duration(seconds: 30));
  });

  testWidgets('a past date is never only a small label: it says so, and one tap comes back', (t) async {
    final c = await _open(t, '/library');
    expect(find.textContaining('The law as it'), findsNothing);
    c.read(asOfProvider.notifier).state = '2015-03-15';
    await t.pump();
    expect(find.textContaining('The law as it stood on 15 Mar 2015'), findsOneWidget);
    await t.tap(find.textContaining('Back to today'));
    await t.pump();
    expect(c.read(asOfProvider), pakistanDate());
    expect(find.textContaining('The law as it'), findsNothing);
    await t.pump(const Duration(seconds: 30));
  });

  for (final (width, text) in [(320.0, 1.0), (360.0, 2.0), (1100.0, 1.0)]) {
    testWidgets('Settings fits $width wide at $text times the text size', (t) async {
      await _open(t, '/settings', size: Size(width, 900), text: text);
      for (var i = 0; i < 12; i++) {
        await t.drag(find.byType(ListView).first, const Offset(0, -500));
        await t.pump();
      }
      expect(t.takeException(), isNull);
      expect(find.textContaining('Accounts (proposed'), findsOneWidget);
      await t.pump(const Duration(seconds: 30));
    });
  }

  test('what was chosen is there at the next start, before any page asks for it', () async {
    TestWidgetsFlutterBinding.ensureInitialized();
    final folder = Directory.systemTemp.createTempSync('nizam_kept');
    addTearDown(() => folder.deleteSync(recursive: true));
    final messenger = TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger;
    messenger.setMockMethodCallHandler(_channel, (call) async => folder.path);
    addTearDown(() => messenger.setMockMethodCallHandler(_channel, null));
    Future<void> written() => Future<void>.delayed(const Duration(milliseconds: 300));

    final first = ProviderContainer();
    expect(first.read(territoryProvider), '');
    await written();
    expect(first.read(areaChosenProvider), isFalse); // never asked: the Ask page asks once
    first.read(territoryProvider.notifier).choose('sindh');
    first.read(appearanceProvider.notifier).choose(ThemeMode.dark);
    first.read(readerSizeProvider.notifier).choose(23);
    first.read(answerLanguageProvider.notifier).choose('ur');
    expect(first.read(areaChosenProvider), isTrue);
    await written();
    first.dispose();

    final next = ProviderContainer();
    addTearDown(next.dispose);
    next.read(territoryProvider); next.read(appearanceProvider); next.read(readerSizeProvider); next.read(answerLanguageProvider);
    await written();
    expect(next.read(territoryProvider), 'sindh');
    expect(next.read(areaChosenProvider), isTrue);
    expect(next.read(appearanceProvider), ThemeMode.dark);
    expect(next.read(readerSizeProvider), 23);
    expect(next.read(answerLanguageProvider), 'ur');
    // a file that was damaged is the default, never a crash
    File('${folder.path}/text_size.txt').writeAsStringSync('900');
    final damaged = ProviderContainer();
    addTearDown(damaged.dispose);
    damaged.read(readerSizeProvider);
    await written();
    expect(damaged.read(readerSizeProvider), 19);
  });

  group('words made from records (D-468)', () {
    test('a law is named with its year once', () {
      expect(lawName('Code of Civil Procedure, 1908', 1908), 'Code of Civil Procedure, 1908');
      expect(lawName('Pakistan Penal Code', 1860), 'Pakistan Penal Code, 1860');
      expect(lawName(null, null), 'A law');
    });
    test('a dissenting judge’s name left before the outcome is not shown as the outcome', () {
      expect(outcomeWords('Justice A. Khan, dissenting) the appeal is converted and is allowed.'),
          '… the appeal is converted and is allowed.');
      expect(outcomeWords('By majority of two to one (X, J dissenting), this appeal is dismissed.'),
          'By majority of two to one (X, J dissenting), this appeal is dismissed.');
      expect(outcomeWords('is allowed.'), '… is allowed.');
    });
    test('a number that is not a section is said to be missing, never passed off as found', () {
      expect(foundHeading('302', 'act', 3, '44'), 'No section 302 here. 3 sections mention it');
      expect(foundHeading('s. 497(5)', 'act', 1, '497'), '1 match');
      expect(foundHeading('25', 'constitution', 1, '199'), 'No Article 25 here. 1 Article mentions it');
      expect(foundHeading('bail', 'act', 31, '496'), '31 matches');
    });
    test('an Order of the Civil Procedure Code reads by its number and title', () {
      expect(divisionTitle('act', 'order', 'ORDER VII', 'Plaint'), 'Order VII — Plaint');
      expect(divisionTitle('act', 'order', 'ORDER IV-A', null), 'Order IV-A');
      expect(unitNoun('act', 'recital'), 'Words of a printed form');
    });
  });
}
