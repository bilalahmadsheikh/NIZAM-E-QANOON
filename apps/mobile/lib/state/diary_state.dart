import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../data/diary_store.dart';
import '../domain/diary.dart';

final diaryStoreProvider = Provider<DiaryStore>((ref) => PhoneDiaryStore());

/// today, so a test can choose the day
final todayProvider = Provider<DateTime Function()>((ref) => DateTime.now);

final diaryProvider = AsyncNotifierProvider<Diary, List<DiaryDate>>(Diary.new);

class Diary extends AsyncNotifier<List<DiaryDate>> {
  Future<void> _last = Future.value();

  @override
  Future<List<DiaryDate>> build() => ref.watch(diaryStoreProvider).load();

  /// One change at a time, and shown only once the phone has kept it. False when it could not.
  Future<bool> _change(List<DiaryDate> Function(List<DiaryDate>) to) {
    final done = _last.then((_) async {
      try {
        final next = to(await future);
        await ref.read(diaryStoreProvider).save(next);
        state = AsyncData(next);
        return true;
      } on CannotKeep {
        return false;
      }
    });
    _last = done;
    return done;
  }

  /// adds it, or puts it in the place of the one with its id
  Future<bool> keep(DiaryDate d) => _change((all) => [for (final x in all) if (x.id != d.id) x, d]);
  Future<bool> remove(DiaryDate d) => _change((all) => [for (final x in all) if (x.id != d.id) x]);

  /// works on a diary that cannot be read, too: it is then the way out
  Future<bool> removeAll() async {
    try {
      await ref.read(diaryStoreProvider).clear();
      state = const AsyncData([]);
      return true;
    } on CannotKeep {
      return false;
    }
  }
}
