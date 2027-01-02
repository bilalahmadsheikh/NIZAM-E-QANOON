/// Which court or office a trouble goes to (docs/06 §8, D-477). Pure: the law's words and citations come from records.
library;

import 'limits.dart' show LimitRecord;

typedef TroubleGroup = ({String say, List<({String key, String say, String sayUr, bool emergency})> troubles});

List<TroubleGroup> troubleGroups(Map<String, dynamic> j) => [
      for (final g in j['groups'] as List)
        (say: g['say'] as String, troubles: [for (final t in g['troubles'] as List) (key: t['key'] as String, say: t['say'] as String, sayUr: t['say_ur'] as String, emergency: t['emergency'] == true)]),
    ];

/// What the law sets down for it, in order (§10, D-478). `stage`: first, then, after.
typedef ForumStep = ({String stage, String say, String quote, LimitRecord? law});

typedef ForumPlace = ({String go, String? when, String? note, List<({String quote, LimitRecord? law})> law});

class ForumAnswer {
  final String say, note;
  final String? why, limit, fee, course;
  final List<ForumPlace> places;
  final List<ForumStep> steps;
  final List<String> papers;
  const ForumAnswer(this.say, this.places, {this.why, this.limit, this.fee, this.course, this.papers = const [], this.steps = const [], this.note = ''});
  factory ForumAnswer.fromJson(Map<String, dynamic> j) => ForumAnswer(
        j['say'] as String,
        [
          for (final p in j['places'] as List)
            (
              go: p['go'] as String,
              when: p['when'] as String?,
              note: p['note'] as String?,
              law: [for (final w in p['law'] as List) (quote: w['quote'] as String, law: LimitRecord.of(w['rests_on']))]
            )
        ],
        why: j['why'] as String?,
        limit: j['limit'] as String?,
        fee: j['fee'] as String?,
        course: j['course'] as String?,
        papers: [for (final p in j['papers'] as List) '$p'],
        steps: [
          for (final s in j['steps'] as List? ?? const [])
            (stage: s['stage'] as String, say: s['say'] as String, quote: s['law']['quote'] as String, law: LimitRecord.of(s['law']['rests_on']))
        ],
        note: j['note'] as String,
      );
}
