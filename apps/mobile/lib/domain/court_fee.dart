/// The court fee as the server reads it out of the law (docs/06 §8, D-476). Pure: every figure and citation comes from records.
library;

import 'limits.dart' show LimitRecord;

class FeeKind {
  final String key, say, sayUr, about;
  final bool amount;
  const FeeKind(this.key, this.say, this.sayUr, this.about, this.amount);
  static List<FeeKind> list(Map<String, dynamic> j) => [
        for (final k in j['kinds'] as List) FeeKind(k['key'] as String, k['say'] as String, k['say_ur'] as String, k['about'] as String, k['amount'] as bool),
      ];
}

class CourtFee {
  /// none (no fee is payable), fee, amount_needed or not_settled
  final String status;
  final String? amount, why;
  final List<({String say, LimitRecord? law})> lines;
  final List<String> notes;
  final LimitRecord? valuedBy;
  final String note;
  const CourtFee(this.status, this.amount, this.why, this.lines, this.notes, this.valuedBy, this.note);
  factory CourtFee.fromJson(Map<String, dynamic> j) => CourtFee(
        j['status'] as String,
        j['amount'] == null ? null : rupees('${j['amount']}'),
        j['why'] as String?,
        [for (final l in j['lines'] as List) (say: l['say'] as String, law: LimitRecord.of(l['rests_on']))],
        [for (final n in j['notes'] as List) '$n'],
        LimitRecord.of(j['valued_by']),
        j['note'] as String,
      );
}

/// '11250.00' -> '11,250'; paisas are kept when there are any
String rupees(String amount) {
  final parts = amount.split('.');
  final whole = parts[0].replaceAllMapped(RegExp(r'\B(?=(\d{3})+$)'), (_) => ',');
  final rest = parts.length > 1 ? parts[1].padRight(2, '0') : '00';
  return rest == '00' ? whole : '$whole.$rest';
}

/// What a person types for a sum: '1,50,000', 'Rs 150000', '2 lakh'. Null when it is not one number.
String? typedAmount(String s) {
  final m = RegExp(r'^(?:rs\.?|pkr|rupees)?\s*([\d,]+(?:\.\d{1,2})?)\s*(lakhs?|lacs?|crores?|thousand|hazar)?\s*(?:rupees|rs\.?|/-)?$', caseSensitive: false).firstMatch(s.trim());
  final n = double.tryParse((m?[1] ?? '').replaceAll(',', ''));
  if (n == null || n <= 0) return null;
  final unit = (m![2] ?? '').toLowerCase();
  final times = unit.startsWith('cr') ? 10000000 : unit.startsWith('la') ? 100000 : unit.isNotEmpty ? 1000 : 1;
  final v = n * times;
  return v > 1e12 ? null : v.toStringAsFixed(2).replaceFirst(RegExp(r'\.00$'), '');
}
