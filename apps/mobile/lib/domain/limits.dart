/// Time limits as the server prints them (docs/06 §7). Pure: the law's words, its period and its citation come from records
/// (INV-1); this file only holds them and says how long a date is from today.
library;

class LimitSituation {
  final String key, say, sayUr;
  const LimitSituation(this.key, this.say, this.sayUr);
}

class LimitGroup {
  final String say;
  final List<LimitSituation> situations;
  const LimitGroup(this.say, this.situations);
  static List<LimitGroup> list(Map<String, dynamic> json) => [
        for (final g in json['groups'] as List)
          LimitGroup(g['say'] as String, [for (final s in g['situations'] as List) LimitSituation(s['key'] as String, s['say'] as String, s['say_ur'] as String)]),
      ];
}

/// A unit of law a line rests on
class LimitRecord {
  final String id, citation;
  const LimitRecord(this.id, this.citation);
  static LimitRecord? of(Object? json) =>
      json is Map && json['citation'] is String ? LimitRecord(json['provision_id'] as String, json['citation'] as String) : null;
}

class LimitCase {
  final String id, citation, kind, what, begins, text;
  final String? period, whyNot, heldFrom, otherPeriod, otherOf;
  final bool special, copies;
  final List<String> clauses;
  const LimitCase({required this.id, required this.citation, required this.kind, required this.what, required this.begins, required this.text,
      this.period, this.whyNot, this.heldFrom, this.otherPeriod, this.otherOf, this.special = false, this.copies = false, this.clauses = const []});
  factory LimitCase.fromJson(Map<String, dynamic> j) => LimitCase(
        id: j['provision_id'] as String, citation: j['citation'] as String? ?? '', kind: j['kind'] as String, what: j['what'] as String,
        begins: j['begins'] as String, text: j['text'] as String, period: j['period'] as String?, whyNot: j['why_not'] as String?,
        heldFrom: j['held_from'] as String?, otherPeriod: (j['other_print'] as Map?)?['period'] as String?, otherOf: (j['other_print'] as Map?)?['of'] as String?,
        special: j['special'] as bool, copies: j['copies'] as bool,
        clauses: [for (final c in j['clauses'] as List) '(${c['label']}) ${c['text']}'],
      );

  /// what is filed, for a reader who does not know the words
  String get files => const {
        'suit': 'To start a case', 'appeal': 'To appeal', 'application': 'To make an application', 'notice': 'To give notice in writing first',
      }[kind]!;
}

class LimitCases {
  final List<LimitCase> cases;
  final bool adopted;
  const LimitCases(this.cases, this.adopted);
  factory LimitCases.fromJson(Map<String, dynamic> j) =>
      LimitCases([for (final c in j['cases'] as List) LimitCase.fromJson(c as Map<String, dynamic>)], j['adopted'] as bool);
}

class LimitLine {
  final String code, say;
  final String? day;
  final int? days;
  final LimitRecord? restsOn;
  const LimitLine(this.code, this.say, this.day, this.days, this.restsOn);
  static List<LimitLine> list(Object? json) => [
        for (final s in json as List) LimitLine(s['code'] as String, s['say'] as String, s['day'] as String?, s['days'] as int?, LimitRecord.of(s['rests_on'])),
      ];
}

class LastDay {
  final String status, note;
  final String? base, lastDay;
  final bool sunday, passed;
  final int daysLeft;
  final List<LimitLine> steps, conditions, rules, mayChange;
  const LastDay({required this.status, required this.note, this.base, this.lastDay, this.sunday = false, this.passed = false, this.daysLeft = 0,
      this.steps = const [], this.conditions = const [], this.rules = const [], this.mayChange = const []});
  factory LastDay.fromJson(Map<String, dynamic> j) => LastDay(
        status: j['status'] as String, note: j['note'] as String, base: j['base'] as String?, lastDay: j['last_day'] as String?,
        sunday: j['sunday'] as bool, passed: j['passed'] as bool, daysLeft: j['days_left'] as int, steps: LimitLine.list(j['steps']),
        conditions: LimitLine.list(j['conditions']), rules: LimitLine.list(j['rules']), mayChange: LimitLine.list(j['may_change']),
      );
}

/// 'today', 'tomorrow', '12 days from today', 'about 7 months from today': beside a date, never instead of it
String fromToday(int days) {
  if (days <= 1) return const ['today', 'tomorrow'][days < 0 ? 0 : days];
  if (days < 90) return '$days days from today';
  if (days < 730) return 'about ${(days / 30.44).round()} months from today';
  return 'about ${(days / 365.25).round()} years from today';
}
