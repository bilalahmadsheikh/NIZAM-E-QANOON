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
