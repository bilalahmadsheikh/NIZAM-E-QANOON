import 'package:flutter/foundation.dart';
import 'package:flutter/services.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import '../domain/diary.dart';

/// Where the dates are kept (D-480, docs/08 §8.4): encrypted in the app's private storage, with the key held by the phone's
/// keystore. The app's backup is off, so they do not leave with one. Every failure is thrown: the page must never say a date is
/// kept when it is not.
abstract class DiaryStore {
  Future<List<DiaryDate>> load();
  Future<void> save(List<DiaryDate> dates);
  Future<void> clear();
}

class CannotKeep implements Exception {
  const CannotKeep();
}

class PhoneDiaryStore implements DiaryStore {
  static const _key = 'my_dates';
  // resetOnError stays off: a diary that cannot be read is said to be unreadable, never silently emptied
  static const _box = FlutterSecureStorage(aOptions: AndroidOptions(encryptedSharedPreferences: true));

  Future<T> _try<T>(Future<T> Function() work) async {
    if (kIsWeb) throw const CannotKeep(); // a browser has no keystore
    try {
      return await work();
    } on PlatformException {
      throw const CannotKeep();
    } on MissingPluginException {
      throw const CannotKeep();
    } on FormatException {
      throw const CannotKeep();
    }
  }

  @override
  Future<List<DiaryDate>> load() => _try(() async => readDiary(await _box.read(key: _key)));
  @override
  Future<void> save(List<DiaryDate> dates) => _try(() => _box.write(key: _key, value: writeDiary(dates)));
  @override
  Future<void> clear() => _try(() => _box.delete(key: _key));
}

const _phone = MethodChannel('pk.nizam/calendar');

/// Opens the phone's own calendar with the day filled in; the reader saves it there, and that calendar does the reminding.
/// False when the phone has no calendar app. Needs no permission.
Future<bool> openInCalendar(DiaryDate d) async {
  final day = DateTime.parse(d.day);
  try {
    return await _phone.invokeMethod<bool>('addDay', {
          'title': '${d.kind.label}: ${d.title}',
          'where': d.where,
          'note': d.note,
          // an all-day event is read in UTC (CalendarContract.EXTRA_EVENT_ALL_DAY)
          'begins': DateTime.utc(day.year, day.month, day.day).millisecondsSinceEpoch,
          'ends': DateTime.utc(day.year, day.month, day.day + 1).millisecondsSinceEpoch,
        }) ??
        false;
  } on PlatformException {
    return false;
  } on MissingPluginException {
    return false;
  }
}
