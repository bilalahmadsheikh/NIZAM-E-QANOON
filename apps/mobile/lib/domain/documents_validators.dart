/// The same rules the server applies (nizam/domain/documents/validation.py), so mistakes show before anything is sent.
library;

import 'documents_models.dart';

/// Returns a message for the user, or null when the value is acceptable.
String? validateField(FieldSpec field, String? value) {
  final text = (value ?? '').trim();
  if (text.isEmpty) return field.required ? 'This field is required.' : null;
  switch (field.type) {
    case FieldType.date:
      return isoDate(text) == null ? 'Choose a valid date.' : null;
    case FieldType.number:
      if (!RegExp(r'^-?\d+(\.\d+)?$').hasMatch(text)) return 'Enter digits only.';
      final number = num.parse(text);
      if (field.min != null && number < field.min!) return 'Must be at least ${field.min}.';
      if (field.max != null && number > field.max!) return 'Must be at most ${field.max}.';
      return null;
    case FieldType.text || FieldType.multiline || FieldType.cnic || FieldType.phone:
      final limit = field.maxLength ?? (field.type == FieldType.multiline ? 2000 : 200);
      if (text.length > limit) return 'Use at most $limit characters.';
      final pattern = field.pattern;
      if (pattern != null && !RegExp('^(?:$pattern)\$').hasMatch(text)) {
        return field.message ?? 'This is not in the expected format.';
      }
      return null;
  }
}

/// Parses YYYY-MM-DD, refusing dates that do not exist (such as 30 February).
DateTime? isoDate(String text) {
  if (!RegExp(r'^\d{4}-\d{2}-\d{2}$').hasMatch(text)) return null;
  final parsed = DateTime.tryParse(text);
  return parsed != null && formatIso(parsed) == text ? parsed : null;
}

String _two(int n) => n.toString().padLeft(2, '0');

String formatIso(DateTime d) => '${d.year.toString().padLeft(4, '0')}-${_two(d.month)}-${_two(d.day)}';

/// Day first, as it is printed in the document.
String formatDisplay(DateTime d) => '${_two(d.day)}-${_two(d.month)}-${d.year}';
