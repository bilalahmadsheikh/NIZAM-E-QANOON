import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:nizam_app/data/diary_store.dart';
import 'package:nizam_app/data/library_repository.dart';
import 'package:nizam_app/domain/diary.dart';
import 'package:nizam_app/main.dart';
import 'package:nizam_app/state/diary_state.dart';
import 'package:nizam_app/state/library_state.dart';

/// D-480: the reader's own dates stay on the phone, and the page never says one is kept when it is not.
class _Memory implements DiaryStore {
  String? words;
  bool broken;
  _Memory({this.words, this.broken = false});
  @override
  Future<List<DiaryDate>> load() async => broken ? throw const CannotKeep() : readDiary(words);
  @override
  Future<void> save(List<DiaryDate> dates) async => broken ? throw const CannotKeep() : words = writeDiary(dates);
  @override
  Future<void> clear() async => (words = null, broken = false);
}

DiaryDate _d(int id, String day, {DateKind kind = DateKind.hearing, String title = 'The rent case', String where = ''}) =>
    DiaryDate(id: id, kind: kind, title: title, day: day, where: where);

void main() {
  final today = DateTime(2027, 1, 2, 23, 30);

  test('days are whole days, whatever the hour', () {
    expect(daysUntil('2027-01-02', today), 0);
    expect(daysUntil('2027-01-03', today), 1);
    expect(daysUntil('2026-12-31', today), -2);
    expect(dayOf(DateTime(2027, 3, 4, 23, 59)), '2027-03-04');
  });

  test('what is coming is soonest first, what has passed is latest first, and nothing is lost on the way to the phone', () {
    final all = [_d(1, '2027-02-01'), _d(2, '2026-11-01'), _d(3, '2027-01-02', where: 'عدالت'), _d(4, '2026-12-30', kind: DateKind.lastDay)];
    final back = inOrder(readDiary(writeDiary(all)), today);
    expect([for (final d in back.coming) d.id], [3, 1]);
    expect([for (final d in back.past) d.id], [4, 2]);
    expect(back.coming.first.where, 'عدالت');
    expect(back.past.first.kind, DateKind.lastDay);
  });

  Future<List<Uri>> open(WidgetTester tester, _Memory store) async {
    tester.view.physicalSize = const Size(340, 900);
    tester.view.devicePixelRatio = 1;
    tester.platformDispatcher.textScaleFactorTestValue = 1.3;
    addTearDown(tester.view.reset);
    addTearDown(tester.platformDispatcher.clearTextScaleFactorTestValue);
    final asked = <Uri>[];
    await tester.pumpWidget(ProviderScope(overrides: [
      diaryStoreProvider.overrideWithValue(store),
      todayProvider.overrideWithValue(() => today),
      repositoryProvider.overrideWithValue(LibraryRepository(MockClient((r) async {
        asked.add(r.url);
        return http.Response('{}', 404);
      }), 'http://test')),
    ], child: const NizamApp()));
    final router = ProviderScope.containerOf(tester.element(find.byType(NizamApp))).read(routerProvider);
    await tester.pump();
    router.go('/dates');
    await tester.pumpAndSettle();
    asked.clear();
    return asked;
  }

  // the page is a list on a small phone: bring the button into view first, as a reader does
  Future<void> press(WidgetTester tester, String words) async {
    final list = find.byWidgetPredicate((w) => w is Scrollable && w.axisDirection == AxisDirection.down);
    if (list.evaluate().isNotEmpty) await tester.scrollUntilVisible(find.text(words), 120, scrollable: list.first);
    await tester.ensureVisible(find.text(words));
    await tester.pumpAndSettle();
    await tester.tap(find.text(words));
    await tester.pumpAndSettle();
  }

  testWidgets('a date is added, kept on the phone and sent nowhere', (tester) async {
    final store = _Memory();
    final asked = await open(tester, store);
    await press(tester, 'Add a date');
    await press(tester, 'Keep this date');
    expect(store.words, isNull);
    expect(find.text('Choose the day.'), findsOneWidget);
    await press(tester, 'Choose the day');
    await tester.tap(find.text('OK'));
    await tester.pumpAndSettle();
    await tester.enterText(find.byType(TextField).first, 'The rent case');
    await press(tester, 'Keep this date');
    expect(readDiary(store.words).single.title, 'The rent case');
    expect(find.text('The rent case'), findsOneWidget);
    expect(asked, isEmpty);
  });

  testWidgets('after a hearing the next date keeps the case and the court, and the old one stays', (tester) async {
    final store = _Memory(words: writeDiary([_d(1, '2026-12-20', where: 'Rent Tribunal')]));
    await open(tester, store);
    expect(find.text('Hearing, 13 days ago'), findsOneWidget);
    await press(tester, 'Set the next date');
    await tester.tap(find.text('OK'));
    await tester.pumpAndSettle();
    final kept = readDiary(store.words);
    expect([for (final d in kept) d.day], ['2026-12-20', '2027-01-02']);
    expect(kept.last.where, 'Rent Tribunal');
    expect(find.text('Hearing, today'), findsOneWidget);
  });

  testWidgets('deleting one can be undone, and deleting all is asked about first', (tester) async {
    final store = _Memory(words: writeDiary([_d(1, '2027-01-20')]));
    await open(tester, store);
    await tester.tap(find.byTooltip('Change or delete The rent case'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Delete'));
    await tester.pumpAndSettle();
    expect(readDiary(store.words), isEmpty);
    await tester.tap(find.text('Undo'));
    await tester.pumpAndSettle();
    expect(readDiary(store.words), hasLength(1));
    await press(tester, 'Delete every date');
    expect(store.words, isNotNull);
    await tester.tap(find.text('Delete all'));
    await tester.pumpAndSettle();
    expect(store.words, isNull);
  });

  testWidgets('a phone that cannot keep dates says so, and offers the way out', (tester) async {
    final store = _Memory(broken: true);
    await open(tester, store);
    expect(find.textContaining('cannot be read or kept'), findsOneWidget);
    expect(find.text('Add a date'), findsNothing);
    await press(tester, 'Delete and start again');
    await tester.tap(find.text('Delete all'));
    await tester.pumpAndSettle();
    expect(find.text('Add a date'), findsOneWidget);
  });

  testWidgets('a date that fails to be kept is not shown as kept', (tester) async {
    final store = _Memory(words: writeDiary([_d(1, '2026-12-20')]));
    await open(tester, store);
    store.broken = true;
    await press(tester, 'Set the next date');
    await tester.tap(find.text('OK'));
    await tester.pumpAndSettle();
    expect(find.textContaining('could not keep the date'), findsOneWidget);
    expect(find.textContaining('today'), findsNothing);
  });

  testWidgets('the phone\'s calendar is given the whole day', (tester) async {
    final sent = <MethodCall>[];
    tester.binding.defaultBinaryMessenger.setMockMethodCallHandler(const MethodChannel('pk.nizam/calendar'), (call) async {
      sent.add(call);
      return true;
    });
    addTearDown(() => tester.binding.defaultBinaryMessenger.setMockMethodCallHandler(const MethodChannel('pk.nizam/calendar'), null));
    expect(await openInCalendar(_d(1, '2027-01-20', where: 'Rent Tribunal')), isTrue);
    final a = sent.single.arguments as Map;
    expect(a['title'], 'Hearing: The rent case');
    expect(DateTime.fromMillisecondsSinceEpoch(a['begins'] as int, isUtc: true), DateTime.utc(2027, 1, 20));
    expect((a['ends'] as int) - (a['begins'] as int), const Duration(days: 1).inMilliseconds);
  });
}
