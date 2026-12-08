/// Saving, opening and sharing finished documents.
///
/// A finished document contains personal data. "Save" hands it to the folder the user picks. Opening and sharing need
/// a temporary copy, which [clear] deletes when the user leaves the form and again when the app next starts.
library;

import 'dart:io';
import 'dart:typed_data';

import 'package:file_picker/file_picker.dart';
import 'package:open_filex/open_filex.dart';
import 'package:path_provider/path_provider.dart';
import 'package:share_plus/share_plus.dart';

const _mimeTypes = {
  'docx': 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
  'pdf': 'application/pdf',
};

String mimeFor(String fileName) => _mimeTypes[fileName.split('.').last] ?? 'application/octet-stream';

abstract class DocumentFiles {
  /// Returns false if the user cancelled.
  Future<bool> save(String fileName, Uint8List bytes);

  /// Returns a message if no app could open the file.
  Future<String?> open(String fileName, Uint8List bytes);

  Future<void> share(String fileName, Uint8List bytes);

  /// Lets the user choose a template file to upload (.docx or .zip); null if they cancelled.
  Future<({String name, Uint8List bytes})?> pickTemplate();

  Future<void> clear();
}

class DeviceDocumentFiles implements DocumentFiles {
  Future<Directory> _folder(String name) async => Directory('${(await getTemporaryDirectory()).path}/$name');

  Future<File> _temporary(String fileName, Uint8List bytes) async {
    final folder = await _folder('documents');
    await folder.create(recursive: true);
    return File('${folder.path}/$fileName').writeAsBytes(bytes, flush: true);
  }

  @override
  Future<bool> save(String fileName, Uint8List bytes) async =>
      await FilePicker.platform.saveFile(fileName: fileName, bytes: bytes) != null;

  @override
  Future<String?> open(String fileName, Uint8List bytes) async {
    final file = await _temporary(fileName, bytes);
    final result = await OpenFilex.open(file.path, type: mimeFor(fileName));
    if (result.type == ResultType.done) return null;
    return result.type == ResultType.noAppToOpen
        ? 'No app on this phone can open this file type. Save or share it instead.'
        : 'The file could not be opened.';
  }

  @override
  Future<void> share(String fileName, Uint8List bytes) async {
    final file = await _temporary(fileName, bytes);
    await Share.shareXFiles([XFile(file.path, mimeType: mimeFor(fileName))]);
  }

  @override
  Future<({String name, Uint8List bytes})?> pickTemplate() async {
    final picked = await FilePicker.platform.pickFiles(type: FileType.custom, allowedExtensions: const ['docx', 'zip'], withData: true);
    final file = picked?.files.single;
    final bytes = file?.bytes;
    return file == null || bytes == null ? null : (name: file.name, bytes: bytes);
  }

  @override
  Future<void> clear() async {
    // share_plus keeps its own copy of shared files in the cache folder.
    for (final name in ['documents', 'share_plus']) {
      try {
        final folder = await _folder(name);
        if (folder.existsSync()) await folder.delete(recursive: true);
      } on Object {
        // Nothing useful to do; it is retried at the next start.
      }
    }
  }
}
