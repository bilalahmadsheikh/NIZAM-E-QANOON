import 'dart:io';
import 'package:path_provider/path_provider.dart';

/// The reader's own area (D-336), remembered on the device so answers use their province's law plus federal law from
/// the first question. One word in the app's private support folder ('' = all areas); no question, answer or name is
/// ever written here. A device without the folder (tests, the web) simply does not remember.
class AreaStore {
  static Future<File?> _file() async {
    try {
      return File('${(await getApplicationSupportDirectory()).path}/area.txt');
    } catch (_) {
      return null;
    }
  }

  /// null when the reader has never chosen (the chat then asks once)
  static Future<String?> load() async {
    try {
      final f = await _file();
      return f != null && await f.exists() ? (await f.readAsString()).trim() : null;
    } catch (_) {
      return null;
    }
  }

  static Future<void> save(String area) async {
    try {
      await (await _file())?.writeAsString(area);
    } catch (_) {}
  }
}

/// The language the reader wants answers in (D-367): 'en' or 'ur', remembered on the device as the area is; one word,
/// nothing else. An Urdu answer is the same checked answer, each statement explained in Urdu and checked against its
/// English on the server.
class AnswerLanguageStore {
  static Future<File?> _file() async {
    try {
      return File('${(await getApplicationSupportDirectory()).path}/answer_language.txt');
    } catch (_) {
      return null;
    }
  }

  /// 'en' when the reader has never chosen, or the device cannot remember
  static Future<String> load() async {
    try {
      final f = await _file();
      final v = f != null && await f.exists() ? (await f.readAsString()).trim() : '';
      return v == 'ur' ? 'ur' : 'en';
    } catch (_) {
      return 'en';
    }
  }

  static Future<void> save(String language) async {
    try {
      await (await _file())?.writeAsString(language == 'ur' ? 'ur' : 'en');
    } catch (_) {}
  }
}
