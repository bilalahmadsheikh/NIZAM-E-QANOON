import '../domain/dates.dart';
import '../domain/reading_mode.dart';
import 'answer_view.dart';

/// D-436: one answer as plain text, for the reader to send to family, to an advocate or to themselves.
///
/// It says what the screen says, in the same order, and never less: the date and place it was read for, what is at stake,
/// the short answer, every part the reply carries under this reader's headings, what was withheld or not found, and the
/// numbered sources with their standing. Every citation is the server's record label (INV-1); no link is written, because
/// the app has no public address for a section yet.
String answerText(String question, Map<String, dynamic> a, {ReadingMode mode = ReadingMode.everyday}) {
  final citations = (a['citations'] as Map).cast<String, dynamic>();
  final order = <String>[];
  final out = <String>[];

  String marks(Object? handles) => [
        for (final h in (handles as List?) ?? const [])
          if (citations['$h'] != null) () {
            if (!order.contains('$h')) order.add('$h');
            return ' [${order.indexOf('$h') + 1}]';
          }()
      ].join();

  void para(String s) => out.addAll([s, '']);
  void part(String? heading, List<String> lines) {
    if (lines.isEmpty) return;
    if (heading != null) out.add(heading.toUpperCase());
    out.addAll([...lines, '']);
  }

  String line(Map x) => '${x['by'] == 'record' ? '“${x['text']}”' : x['text']}${marks(x['citations'])}';

  // the verified claims, in the reader's language where the checked Urdu passed (D-367); [keep] chooses the blocks
  void claims({required bool urdu, bool Function(String kind)? keep}) {
    for (final b in (a['blocks'] as List)) {
      final kind = '${(b as Map)['kind']}';
      if (keep != null && !keep(kind)) continue;
      final lines = <String>[];
      String? judgment;
      for (final c in [for (final x in (b['claims'] as List)) x as Map]) {
        if (kind == 'interpretation') {
          // each judgment's name above its claims, and its standing for this reader
          final h = [for (final x in (c['citations'] as List)) '$x']
              .where((x) => (citations[x] as Map?)?['kind'] == 'judgment_paragraph').firstOrNull;
          final cit = h == null ? null : citations[h] as Map;
          if (cit != null && '${cit['judgment_id']}' != judgment) {
            judgment = '${cit['judgment_id']}';
            lines.add('${caseName(citations, judgment)}: ${authorityLine('${cit['authority'] ?? 'not_recorded'}')}');
            if (cit['earlier_text'] == true) {
              lines.add('The court read an earlier text of this law; the law has been amended since.');
            }
          }
        }
        lines.add('${urdu && c['ur'] is String ? c['ur'] : c['text']}${marks(c['citations'])}');
      }
      part(blockHeading(kind), lines);
    }
  }

  para(question);
  final scope = a['scope'] is Map ? a['scope'] as Map : const {};
  final place = scope['all_areas'] == true || scope['territory'] == null || '${scope['territory']}'.isEmpty
      ? 'the law of every area found'
      : '${answerTerritories[scope['territory']] ?? scope['territory']} law and federal law';
  para('Read from $place${scope['as_of'] == null ? '' : ', as it stood on ${humanDate('${scope['as_of']}')}'}.');
  if (a['escalate'] is Map) para(escalationLine(a['escalate'] as Map));

  final urdu = a['urdu'] is Map;
  if (urdu || a['reply'] is! Map) {
    if (urdu && (a['urdu'] as Map)['note'] != null) para('${(a['urdu'] as Map)['note']}');
    claims(urdu: urdu);
  } else {
    final r = a['reply'] as Map;
    List<Map> rows(String k) => [for (final x in (r[k] as List?) ?? const []) x as Map];
    part(null, [for (final x in rows('short')) line(x)]);
    for (final (key, title) in mode.answerParts) {
      switch (key) {
        case 'sections':
          for (final s in rows('sections')) {
            part('${s['heading']}', [for (final x in s['lines'] as List) '- ${line(x as Map)}']);
          }
        case 'lists':
          for (final l in rows('lists').where((l) => citations['${l['citation']}'] != null)) {
            part(title, [
              '${l['opener']}${marks([l['citation']])}',
              for (final i in [for (final x in (l['items'] as List)) x as Map])
                '${'  ' * (1 + ((i['depth'] as num?) ?? 0).toInt())}${i['label'] == null || '${i['label']}'.isEmpty ? '' : '(${i['label']}) '}${i['text']}',
              for (final t in (l['tail'] as List?) ?? const []) '$t',
            ]);
          }
        case 'other_laws':
          part(title, [
            for (final o in rows('other_laws').where((o) => citations['${o['citation']}'] != null)) ...[
              '- ${(citations['${o['citation']}'] as Map)['label']}${marks([o['citation']])}',
              for (final x in (o['applies'] as List)) '  “${(x as Map)['text']}”${marks(x['citations'])}',
            ],
          ]);
        case 'not_found':
          part(title, [for (final t in (r['not_found'] as List?) ?? const []) '- $t']);
        case 'judgments':
          claims(urdu: false, keep: (k) => k == 'interpretation');
        default:
          part(title, [for (final x in rows(key)) '- ${line(x)}']);
      }
    }
  }

  part(blockHeading('conflict'), [
    for (final c in (a['conflicts'] as List?) ?? const [])
      if (c is Map && c['text'] != null) ...[
        '${c['text']}${marks([c['over'], c['prevails']])}',
        if (c['words'] != null) '“${c['words']}”',
      ],
  ]);
  part('How these judgments treat each other', [
    for (final r in (a['judgment_relations'] as List?) ?? const [])
      if (r is Map) relationLine(r, caseName(citations, '${r['citing']}'), caseName(citations, '${r['cited']}')),
  ]);
  // what the answer still turns on: the reply's one question, or every open fact of the checked claims
  final asked = !urdu && a['reply'] is Map ? (a['reply'] as Map)['question'] : null;
  part('It depends on', [
    if (asked is Map) '- ${asked['text']}',
    if (urdu || a['reply'] is! Map)
      for (final f in (a['missing_facts'] as List?) ?? const [])
        '- ${urdu && (f as Map)['question_ur'] is String ? f['question_ur'] : (f as Map)['question']}',
  ]);
  if (a['withheld'] is Map && (a['withheld'] as Map)['note'] != null) para('${(a['withheld'] as Map)['note']}');
  final precedent = a['precedent'];
  if (precedent is Map && precedent['outcome'] != 'joined' && precedent['note'] != null) para('${precedent['note']}');

  part('Sources', [
    for (final h in order) ...[
      '[${order.indexOf(h) + 1}] ${citationList([citations[h] as Map])}',
      if ((citations[h] as Map)['kind'] == 'provision' && lawStatusLine((citations[h] as Map)['law'] as Map?) != null)
        '    ${lawStatusLine((citations[h] as Map)['law'] as Map?)}',
    ],
  ]);
  out.add('From Nizam-e-Qanoon. Legal information, not legal advice. Check the sources; for your own matter, consult an advocate.');
  return out.join('\n');
}
