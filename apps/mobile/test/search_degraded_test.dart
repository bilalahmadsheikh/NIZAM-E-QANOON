import 'package:flutter_test/flutter_test.dart';
import 'package:nizam_app/presentation/search.dart';

void main() {
  test('a degraded search is said in plain words, never as the raw server code', () {
    for (final code in ['lexical_only+unreranked', 'lexical_only', 'unreranked', 'something_new']) {
      final note = degradedNote(code);
      expect(note, isNot(contains('_')), reason: code);
      expect(note, isNot(contains('+')), reason: code);
      expect(note, contains('not available right now'), reason: code);
    }
    expect(degradedNote('lexical_only+unreranked'), contains('words only'));
    expect(degradedNote('unreranked'), contains('re-rank'));
  });
}
