import 'dart:io';
import 'package:path_provider/path_provider.dart';

/// What the app remembers on the device (D-336, D-367, D-432, D-468): one small file each in the app's private support folder,
/// holding one word. No question, answer, name or paper is ever written here. A device without the folder (tests, the web)
/// simply does not remember.
class Remembered {
  final String file;
  const Remembered(this.file);

  /// the reader's own area, '' = all areas
  static const area = Remembered('area.txt');
  /// the language answers are written in, 'en' or 'ur'
  static const language = Remembered('answer_language.txt');
  /// who answers are for: the reading mode's name
  static const reader = Remembered('reading_mode.txt');
  /// 'light', 'dark' or 'system'
  static const appearance = Remembered('appearance.txt');
  /// the size the law is read in
  static const textSize = Remembered('text_size.txt');

  Future<File?> _file() async {
    try {
      return File('${(await getApplicationSupportDirectory()).path}/$file');
    } catch (_) {
      return null;
    }
  }

  /// null when the reader has never chosen, or the device cannot remember
  Future<String?> load() async {
    try {
      final f = await _file();
      return f != null && await f.exists() ? (await f.readAsString()).trim() : null;
    } catch (_) {
      return null;
    }
  }

  Future<void> save(String word) async {
    try {
      await (await _file())?.writeAsString(word);
    } catch (_) {}
  }
}
