/// How a case goes, stage by stage (docs/06 §10, D-495). Pure: the law's words and citations come from records.
library;

import 'limits.dart' show LimitRecord;

typedef CourseAbout = ({String key, String say, String sayUr, String line});

List<CourseAbout> coursesOf(Map<String, dynamic> j) =>
    [for (final c in j['courses'] as List) (key: c['key'] as String, say: c['say'] as String, sayUr: c['say_ur'] as String, line: c['line'] as String)];

/// `court`: 'session' or 'magistrate' where the two courts that try crimes do the stage under different sections; null for both.
typedef CourseStage = ({String say, String? court, String quote, LimitRecord? law});

class CoursePart {
  final String say;
  final List<CourseStage> steps;
  final String? where, limit, fee;
  final bool courtroom;
  const CoursePart(this.say, this.steps, {this.where, this.limit, this.fee, this.courtroom = false});
}

class Course {
  final String say, note;
  final String? why;
  final List<CoursePart> parts;
  final List<String> notes;
  const Course(this.say, this.parts, {this.why, this.notes = const [], this.note = ''});

  factory Course.fromJson(Map<String, dynamic> j) => Course(
        j['say'] as String,
        [
          for (final p in j['parts'] as List)
            CoursePart(
              p['say'] as String,
              [
                for (final s in p['steps'] as List)
                  (say: s['say'] as String, court: s['court'] as String?, quote: s['law']['quote'] as String, law: LimitRecord.of(s['law']['rests_on']))
              ],
              where: p['where'] as String?,
              limit: p['limit'] as String?,
              fee: p['fee'] as String?,
              courtroom: p['courtroom'] == true,
            )
        ],
        why: j['why'] as String?,
        notes: [for (final n in j['notes'] as List? ?? const []) '$n'],
        note: j['note'] as String,
      );

  bool get twoCourts => parts.any((p) => p.steps.any((s) => s.court != null));

  /// The parts as they go in one court. A civil case has one course, and `court` changes nothing in it.
  List<CoursePart> inCourt(String court) => [
        for (final p in parts)
          if ([for (final s in p.steps) if (s.court == null || s.court == court) s] case final here when here.isNotEmpty)
            CoursePart(p.say, here, where: p.where, limit: p.limit, fee: p.fee, courtroom: p.courtroom)
      ];
}
