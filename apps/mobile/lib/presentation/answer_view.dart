import 'package:flutter/gestures.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:go_router/go_router.dart';
import '../design/components.dart';
import '../domain/dates.dart';
import '../domain/law_status.dart';
import '../domain/reading_mode.dart';
import 'statute_text.dart';

/// The provinces and territories an answer can be scoped to (the scope band's own values).
const answerTerritories = <String, String>{
  'punjab': 'Punjab',
  'sindh': 'Sindh',
  'kp': 'Khyber Pakhtunkhwa',
  'balochistan': 'Balochistan',
  'ict': 'Islamabad',
  'ajk': 'AJK',
  'gb': 'Gilgit-Baltistan',
};

/// D-417 (E2E check finding 8): when the same section of two places' copies of one law is listed (the federal Penal
/// Code's s. 302 and Punjab's own text of it), each line says whose text it is; otherwise null. Copies are the same
/// heading and the same unit, from different places.
String? copyPlace(Map<String, dynamic> item, Iterable<Map<String, dynamic>> listed) {
  String key(Map<String, dynamic> m) => '${m['heading'] ?? ''}|${'${m['citation']}'.split(', ').last}';
  final k = key(item);
  final places = {for (final m in listed) if (key(m) == k) '${m['jurisdiction']}'};
  if (places.length < 2) return null;
  final j = '${item['jurisdiction']}';
  return j == 'fed' ? 'Federal text' : "${answerTerritories[j] ?? j}'s own text";
}

/// The areas to offer for asking again: every one but the area the reply was already asked for (D-417).
Iterable<MapEntry<String, String>> otherAreas(String? asked) =>
    answerTerritories.entries.where((t) => t.key != asked);

/// What each part of an answer is called for a reader, not a lawyer (D-336). The short answer and the rules read as
/// the body; the rest carries a plain heading.
const _blockHeading = <String, String>{
  'qualification': 'Conditions and exceptions',
  'conditional_application': 'How it applies',
  'procedure': 'What happens next',
  'conflict': 'Where the laws pull different ways',
  'interpretation': 'How the courts have read it',
  'coverage_limit': 'What this answer does not cover',
};

/// a verified block's heading, for the shared text too (D-436); null: the block carries none
String? blockHeading(String kind) => _blockHeading[kind];

/// One outcome of POST /v1/answers (D-334), the same in search and chat.
///
/// D-336: an answer reads like prose, the way a person explains it: the short answer first in bold, then paragraphs,
/// each sentence followed by small numbered markers; the numbered sources are listed underneath and each opens its
/// provision or judgment (two taps to the source, docs/13). Only claims that passed every check are shown, and every
/// marker is a record's citation (INV-1). An abstention, an incomplete answer and a failed reply are outcomes in their
/// own words, never errors; when a place would help, the areas are offered and [onPickTerritory] asks again there.
class AnswerBody extends StatelessWidget {
  final Map<String, dynamic> answer;
  final void Function(String territory)? onPickTerritory;
  /// D-361 (C1): the reader answers an "It depends on" question; the chat asks again with the fact given
  /// D-423: [tapped] is one of the reply's tap answers; without it the reader writes their own
  final void Function(String question, [String? tapped])? onAnswerFact;
  /// D-386: after a decline, the reader's question goes back into the box to be asked in other words
  final void Function()? onRephrase;
  /// D-455: the question asked. A decline with no section close enough offers it to the judgment search, already typed: many
  /// of a lawyer's questions (an identification parade held late) are answered by the courts and by no section
  final String? question;
  /// D-432: whose view this is: the order and the names of the parts, the record panel, the revision list. Never what is
  /// shown: every part the reply carries appears in every mode
  final ReadingMode mode;
  const AnswerBody(this.answer,
      {super.key, this.onPickTerritory, this.onAnswerFact, this.onRephrase, this.question, this.mode = ReadingMode.everyday});

  @override
  Widget build(BuildContext context) =>
      Column(crossAxisAlignment: CrossAxisAlignment.start, children: _outcome(context, answer));

  List<Widget> _outcome(BuildContext context, Map<String, dynamic> a) {
    switch (a['outcome']) {
      case 'answer':
        return _prose(context, a);
      case 'abstained':
        final suggestsPlace = (a['suggestions'] as List).any((s) => '$s'.toLowerCase().contains('province'));
        final asksPlace = onPickTerritory != null && (a['code'] == 'JURISDICTION_UNRESOLVED' || suggestsPlace);
        return [
          Notice('${a['reason']}', icon: Icons.help_outline),
          const SizedBox(height: 6),
          for (final s in (a['suggestions'] as List)) Text('• $s'),
          if (asksPlace) ..._areas(context, 'Ask again for:'),
          // D-359 (B3): the precedent route found no judgment it could rely on; what it found nearest is listed apart,
          // as research leads, never as authority
          if (a['route'] == 'precedent' && a['precedent'] is Map) ..._leads(context, a['precedent'] as Map),
          if (a['refer_to'] == 'precedent' || (question != null && a['code'] == 'INSUFFICIENT_EVIDENCE' && a['route'] != 'precedent'))
            TextButton.icon(
                onPressed: () => context.push(
                    Uri(path: '/judgments', queryParameters: question == null ? null : {'q': question!}).toString()),
                icon: const Icon(Icons.gavel_outlined, size: 18),
                label: const Text('Look for judgments on this')),
          // D-386 (docs/13 §5): what was searched, so a decline reads as information rather than absence of law
          if (a['searched'] is Map) ...[
            const SizedBox(height: 8),
            Text(searchedLine((a['searched'] as Map).cast<String, dynamic>()), style: Theme.of(context).textTheme.bodySmall),
          ],
          // the nearest sections, apart from any answer and never styled as one: the law's own words, no model text
          if (((a['nearest'] as List?) ?? const []).isNotEmpty) ...[
            const SizedBox(height: 12),
            NearestSections([for (final n in a['nearest'] as List) (n as Map).cast<String, dynamic>()]),
          ],
          const SizedBox(height: 8),
          Wrap(spacing: 4, runSpacing: 0, children: [
            if (onRephrase != null)
              TextButton.icon(
                  onPressed: onRephrase, icon: const Icon(Icons.edit_outlined, size: 18), label: const Text('Ask in other words')),
            TextButton.icon(
                onPressed: () => context.push('/library'),
                icon: const Icon(Icons.menu_book_outlined, size: 18),
                label: const Text('Browse the law library')),
          ]),
          Text('For advice on your own matter, consult an advocate.', style: Theme.of(context).textTheme.bodySmall),
        ];
      default:
        return [Notice('${a['note'] ?? 'No answer could be shown.'}', icon: Icons.info_outline)];
    }
  }

  List<Widget> _leads(BuildContext context, Map precedent) {
    final small = Theme.of(context).textTheme.bodySmall;
    final nearest = (precedent['nearest'] as List?) ?? const [];
    return [
      if (precedent['note'] != null) ...[const SizedBox(height: 8), Text('${precedent['note']}', style: small)],
      if (nearest.isNotEmpty) ...[
        const SizedBox(height: 8),
        const Text('Nearest judgments (research leads, not authority):', style: TextStyle(fontWeight: FontWeight.w700)),
        for (final n in nearest)
          Align(
            alignment: Alignment.centerLeft,
            child: TextButton(
              onPressed: () => context.push('/judgment/${(n as Map)['judgment_id']}?paragraph=${n['paragraph_id']}'),
              child: Text('${n['citation']}'),
            ),
          ),
      ],
      if ((precedent['coverage'] as List? ?? const []).isNotEmpty) ...[
        const SizedBox(height: 4),
        Text('Searched: ${(precedent['coverage'] as List).join('; ')}', style: small),
      ],
    ];
  }

  List<Widget> _areas(BuildContext context, String label) {
    // D-417 (E2E check finding 11): the area this reply was already asked for is not offered again
    final asked = answer['scope'] is Map ? (answer['scope'] as Map)['territory'] : null;
    return [
      const SizedBox(height: 8),
      Text(label, style: const TextStyle(fontWeight: FontWeight.w700)),
      const SizedBox(height: 4),
      Wrap(spacing: 6, runSpacing: 6, children: [
        for (final t in otherAreas(asked is String ? asked : null))
          ActionChip(label: Text(t.value), onPressed: () => onPickTerritory!(t.key)),
      ]),
    ];
  }

  List<Widget> _prose(BuildContext context, Map<String, dynamic> a) {
    final theme = Theme.of(context);
    final citations = (a['citations'] as Map).cast<String, dynamic>();
    final order = <String>[];                       // handles in the order the reader first meets them
    int number(String h) {
      if (!order.contains(h)) order.add(h);
      return order.indexOf(h) + 1;
    }

    // D-357 (A6): the words each source was quoted for, so opening it marks them where they stand
    final quoted = <String, List<String>>{};
    for (final b in (a['blocks'] as List)) {
      for (final c in ((b as Map)['claims'] as List)) {
        for (final q in (((c as Map)['quotes'] as List?) ?? const [])) {
          quoted.putIfAbsent('${(q as Map)['handle']}', () => []).add('${q['text']}');
        }
      }
    }

    final size = mode.compact ? 15.0 : 16.0;
    final body = theme.textTheme.bodyLarge?.copyWith(fontSize: size, height: 1.55) ?? TextStyle(fontSize: size, height: 1.55);
    final marker = TextStyle(fontSize: 11, color: theme.colorScheme.secondary, fontWeight: FontWeight.w700);
    final inline = TextStyle(fontSize: 13, color: theme.colorScheme.primary, height: 1.55);
    final small = theme.textTheme.bodySmall?.copyWith(fontSize: 13, height: 1.45) ?? const TextStyle(fontSize: 13);
    // D-367: the reader asked for Urdu. Each claim's Urdu was checked against its English on the server; a claim whose
    // Urdu did not pass carries none and is shown in its verified English. The record labels and markers stay English
    // runs, isolated so an RTL paragraph cannot reorder them (docs/08 §6.2: U+2068 ... U+2069).
    final urduAnswer = a['urdu'] is Map;
    final urduBody = body.copyWith(fontFamily: 'Noto Nastaliq Urdu', fontSize: 17, height: 2.1);
    var widgets = <Widget>[];
    String? lastHeading;
    String? lastSource;                             // the source named in the sentence last, so it is named once
    String? lastLaw;                                // and its law (D-424)

    void heading(String text) => widgets.add(Padding(
          padding: const EdgeInsets.only(top: 12, bottom: 4),
          child: Text(text, style: theme.textTheme.titleSmall?.copyWith(fontWeight: FontWeight.w700)),
        ));

    String iso(String s, bool urdu) => urdu ? '\u2068$s\u2069' : s;

    // one claim: its words, then (D-357, A4a) its source's record label in the sentence when the source changes, then
    // the numbered markers. Every label is the server's record citation; the app never composes one (INV-1).
    void claim(List<InlineSpan> spans, Map c, {bool nameSource = true, bool urdu = false}) {
      spans.add(TextSpan(text: urdu ? '${c['ur']}' : '${c['text']}'));
      final hs = [for (final h in (c['citations'] as List)) '$h'].where((h) => citations[h] != null).toList();
      final first = hs.isEmpty ? null : citations[hs.first] as Map;
      if (nameSource && first != null && first['kind'] == 'provision' && first['label'] != lastSource) {
        lastSource = '${first['label']}';
        spans.add(TextSpan(
          text: ' ${iso('(${first['label']})', urdu)}',
          style: inline,
          recognizer: TapGestureRecognizer()..onTap = () => _open(context, first, quoted[hs.first]),
        ));
      }
      spans.add(const TextSpan(text: ' '));
      for (final h in hs) {
        final cit = citations[h] as Map;
        spans.add(TextSpan(
          text: '${iso('[${number(h)}]', urdu)} ',
          style: marker,
          recognizer: TapGestureRecognizer()..onTap = () => _open(context, cit, quoted[h]),
        ));
      }
    }

    // a paragraph in one language: Urdu right to left in Nastaliq, English as before
    void paragraph(List<InlineSpan> spans, bool urdu, {bool bold = false, double bottom = 8}) {
      if (spans.isEmpty) return;
      final style = urdu ? urduBody : body;
      widgets.add(Padding(
        padding: EdgeInsets.only(bottom: bottom),
        child: Text.rich(TextSpan(style: bold ? style.copyWith(fontWeight: FontWeight.w700) : style, children: spans),
            textDirection: urdu ? TextDirection.rtl : TextDirection.ltr),
      ));
    }

    // D-365: the checks' escalation above the answer (deadline before doctrine, docs/13): what is at stake in the
    // reader's words, from the verified claims' tags and the question; never the writer's
    final urdu = a['urdu'];
    if (urdu is Map && urdu['note'] != null) {
      widgets.add(Padding(
        padding: const EdgeInsets.only(bottom: 8),
        child: Notice('${urdu['note']}', icon: Icons.translate),
      ));
    }
    final esc = a['escalate'];
    if (esc is Map) {
      widgets.add(Padding(
        padding: const EdgeInsets.only(bottom: 8),
        child: Notice(escalationLine(esc), icon: Icons.schedule_outlined),
      ));
    }

    // the blocks, in Urdu where a claim's Urdu passed (inUrdu) or all in the verified English; [keep] chooses kinds
    void blocksIn(bool inUrdu, {bool Function(String kind)? keep}) {
      lastHeading = null;
      lastSource = null;
      bool ur(Map c) => inUrdu && c['ur'] is String;
      for (final b in (a['blocks'] as List)) {
        final kind = '${(b as Map)['kind']}';
        if (keep != null && !keep(kind)) continue;
        final h = _blockHeading[kind];
        if (h != null && h != lastHeading) heading(h);
        lastHeading = h;
        if (kind == 'interpretation') {
          // D-357 (A2, A3): each judgment's claims under its case, from the records' card: what the case was, the
          // court's words as the claims quote them, then its standing for this reader and what it cites
          String? judgment;
          var spans = <InlineSpan>[];
          var spansUrdu = false;
          Map? cit;
          void para() {
            paragraph(spans, spansUrdu, bottom: 6);
            spans = <InlineSpan>[];
          }

          void flush() {
            para();
            if (cit != null) widgets.addAll(_caseFoot(context, cit, small));
          }

          for (final c in (b['claims'] as List)) {
            final hs = [for (final x in ((c as Map)['citations'] as List)) '$x'];
            final jh = hs.firstWhere((x) => (citations[x] as Map?)?['kind'] == 'judgment_paragraph', orElse: () => '');
            final jc = jh.isEmpty ? null : citations[jh] as Map;
            final jid = jc == null ? null : '${jc['judgment_id']}';
            if (jid != judgment) {
              flush();
              judgment = jid;
              cit = jc;
              if (jc != null) widgets.add(_caseHead(context, jc, small));
            }
            if (ur(c) != spansUrdu) {
              para();
              spansUrdu = ur(c);
            }
            claim(spans, c, nameSource: false, urdu: ur(c));
          }
          flush();
          continue;
        }
        var spans = <InlineSpan>[];
        var spansUrdu = false;
        for (final c in (b['claims'] as List)) {
          if (spans.isNotEmpty && ur(c as Map) != spansUrdu) {
            paragraph(spans, spansUrdu, bold: kind == 'short_answer');
            spans = <InlineSpan>[];
          }
          spansUrdu = ur(c as Map);
          claim(spans, c, urdu: spansUrdu);
        }
        paragraph(spans, spansUrdu, bold: kind == 'short_answer');
      }
    }

    // D-423: the reply, the verified answer written for the reader and checked again on the server: the short answer
    // first, the law in the reader's words under their own headings, what the law allows next, what would change it,
    // the conditions the law prints in its own words, what was not found. Each line's markers open the records it
    // rests on (INV-1). The judgments stay under their cases, as before; a reader who asked for Urdu sees the claims.
    final reply = !urduAnswer && a['reply'] is Map ? (a['reply'] as Map) : null;
    // D-424: the law a line rests on, named in the line and opening in the app: the record's label the first time
    // ("Sind Rented Premises Ordinance, 1979, s. 15 [1]"), its section alone while the law stays the same ("s. 14
    // [2]"), the number alone when it is the source just named. Every word is the server's record (INV-1).
    List<InlineSpan> lawLinks(Iterable<String> hs) {
      final out = <InlineSpan>[const TextSpan(text: ' ')];
      for (final h in hs) {
        final cit = citations[h] as Map;
        final same = lastSource == cit['label'];
        final sameLaw = cit['pinpoint'] != null && cit['law_title'] == lastLaw;
        final name = cit['kind'] != 'provision' || same ? '' : '${sameLaw ? cit['pinpoint'] : cit['label']} ';
        if (cit['kind'] == 'provision') {
          lastSource = '${cit['label']}';
          lastLaw = cit['law_title'] == null ? null : '${cit['law_title']}';
        }
        void open() => _open(context, cit, quoted[h]);
        if (name.isNotEmpty) {
          out.add(TextSpan(
              text: name,
              style: inline.copyWith(fontWeight: FontWeight.w600, decoration: TextDecoration.underline),
              recognizer: TapGestureRecognizer()..onTap = open));
        }
        out.add(TextSpan(text: '[${number(h)}] ', style: marker, recognizer: TapGestureRecognizer()..onTap = open));
      }
      return out;
    }

    void replyIn(Map r) {
      lastSource = null;
      lastLaw = null;
      void line(Map x, {bool bold = false, bool bullet = false}) {
        final hs = [for (final h in ((x['citations'] as List?) ?? const [])) '$h'].where((h) => citations[h] != null);
        final record = x['by'] == 'record';
        final spans = <InlineSpan>[
          if (bullet) const TextSpan(text: '•  '),
          TextSpan(text: record ? '“${x['text']}”' : '${x['text']}',
              style: record ? const TextStyle(fontStyle: FontStyle.italic) : null),
        ];
        spans.addAll(lawLinks(hs));
        paragraph(spans, false, bold: bold, bottom: bullet ? 4 : 8);
      }

      List<Map> rows(String k) => [for (final x in ((r[k] as List?) ?? const [])) x as Map];
      void part(String key, String title) {
        final xs = rows(key);
        if (xs.isEmpty) return;
        heading(title);
        for (final x in xs) {
          line(x, bullet: true);
        }
      }

      void sections() {
        for (final s in rows('sections')) {
          heading('${s['heading']}');
          for (final x in [for (final y in (s['lines'] as List)) y as Map]) {
            line(x, bullet: true);
          }
        }
      }

      // D-424: every list the answer draws on, whole, in the law's words and order, from its record
      void lists(String title) {
        for (final l in rows('lists')) {
          final h = '${l['citation']}';
          if (citations[h] == null) continue;
          heading(title);
          paragraph([TextSpan(text: '${l['opener']}'), ...lawLinks([h])], false, bottom: 4);
          widgets.add(LawListItems([for (final i in (l['items'] as List)) i as Map],
              [for (final t in ((l['tail'] as List?) ?? const [])) '$t'], body));
        }
      }

      void otherLaws(String title) {
        final others = rows('other_laws').where((o) => citations['${o['citation']}'] != null).toList();
        if (others.isEmpty) return;
        heading(title);
        for (final o in others) {
          final h = '${o['citation']}';
          final name = (citations[h] as Map)['heading'];
          paragraph([TextSpan(text: '•  ${name ?? 'On the same subject'}:'), ...lawLinks([h])], false, bottom: 2);
          for (final x in [for (final y in (o['applies'] as List)) y as Map]) {
            line({...x, 'by': 'record'});
          }
        }
      }

      void notFound(String title) {
        final missing = [for (final t in ((r['not_found'] as List?) ?? const [])) '$t'];
        if (missing.isEmpty) return;
        heading(title);
        for (final t in missing) {
          widgets.add(Padding(padding: const EdgeInsets.only(bottom: 4), child: Text(t, style: small)));
        }
      }

      for (final x in rows('short')) {
        line(x, bold: true);
      }
      // D-432: the parts in this reader's order, under this reader's headings. Everyone's list holds every part; for the
      // everyday reader and the advocate a time limit no sentence tells comes first (D-425, docs/13: the deadline first)
      for (final (key, title) in mode.answerParts) {
        switch (key) {
          case 'sections':
            sections();
          case 'lists':
            lists(title!);
          case 'other_laws':
            otherLaws(title!);
          case 'not_found':
            notFound(title!);
          case 'judgments':
            blocksIn(false, keep: (k) => k == 'interpretation');
          default:
            part(key, title!);
        }
      }
    }

    if (reply != null) {
      replyIn(reply);
    } else {
      blocksIn(urduAnswer);
    }
    if (urduAnswer) {
      // the same verified answer in English, for a reader who wants to compare (docs/13 §9: explanation visibly apart)
      final inUrdu = widgets;
      widgets = <Widget>[];
      blocksIn(false);
      final english = widgets;
      widgets = inUrdu
        ..add(Theme(
          data: theme.copyWith(dividerColor: Colors.transparent),
          child: ExpansionTile(
            tilePadding: EdgeInsets.zero,
            title: Text('The same answer in English', style: small.copyWith(fontWeight: FontWeight.w600)),
            children: english,
          ),
        ));
    }
    // D-350: where one cited section yields to another ("subject to", "notwithstanding"), the server states it from
    // the link record, in a fixed sentence with the records' own labels; the markers open both sections.
    final conflicts = (a['conflicts'] as List?) ?? const [];
    if (conflicts.isNotEmpty) {
      final h = _blockHeading['conflict']!;
      if (lastHeading != h) heading(h);
      for (final c in conflicts) {
        if (c is! Map || c['text'] == null) continue;
        final spans = <InlineSpan>[TextSpan(text: '${c['text']} ')];
        for (final x in [c['over'], c['prevails']]) {
          final cit = citations['$x'];
          if (cit == null) continue;
          spans.add(TextSpan(
            text: '[${number('$x')}] ',
            style: marker,
            recognizer: TapGestureRecognizer()..onTap = () => _open(context, cit as Map, quoted['$x']),
          ));
        }
        widgets.add(Padding(padding: const EdgeInsets.only(bottom: 4), child: Text.rich(TextSpan(style: body, children: spans))));
        // the record's own clause, when the server found exactly one: its scope shows with it
        if (c['words'] != null) {
          widgets.add(Padding(
            padding: const EdgeInsets.only(left: 12, bottom: 8),
            child: Text('“${c['words']}”', style: body.copyWith(fontStyle: FontStyle.italic, fontSize: 14)),
          ));
        }
      }
    }
    // D-360 (B4): how the answer's judgments treat each other, from the treatment records; a recorded conflict shows
    // both and the answer does not choose between them
    final relations = (a['judgment_relations'] as List?) ?? const [];
    if (relations.isNotEmpty) {
      heading('How these judgments treat each other');
      for (final r in relations) {
        if (r is! Map) continue;
        widgets.add(Padding(
          padding: const EdgeInsets.only(bottom: 4),
          child: Text(relationLine(r, caseName(citations, '${r['citing']}'), caseName(citations, '${r['cited']}')),
              style: small),
        ));
      }
    }
    final precedent = a['precedent'] is Map ? a['precedent'] as Map : null;
    return [
      if (a['scope'] is Map && (a['scope'] as Map)['all_areas'] == true)
        Padding(
          padding: const EdgeInsets.only(bottom: 10),
          child: Notice('No area was chosen, so this draws on the law of every area found. Each rule names its law, '
              'which says where it applies. Choose your area for an answer about your own.',
              icon: Icons.public),
        ),
      if (mode.showRecordPanel) RecordPanel(a),
      ...widgets,
      // D-423: the reply asks at most one question, the one whose answer would change it most, with tap answers
      if (reply != null && reply['question'] is Map) ...[
        const SizedBox(height: 6),
        Text('${(reply['question'] as Map)['text']}',
            style: theme.textTheme.titleSmall?.copyWith(fontWeight: FontWeight.w700)),
        if (onAnswerFact != null)
          Wrap(spacing: 6, runSpacing: 6, children: [
            for (final o in (((reply['question'] as Map)['options'] as List?) ?? const []))
              ActionChip(label: Text('$o'),
                  onPressed: () => onAnswerFact!('${(reply['question'] as Map)['text']}', '$o')),
            ActionChip(
              avatar: const Icon(Icons.edit_note, size: 18),
              label: const Text('Answer in my own words'),
              onPressed: () => onAnswerFact!('${(reply['question'] as Map)['text']}'),
            ),
          ]),
      ] else if (reply == null && (a['missing_facts'] as List).isNotEmpty) ...[
        const SizedBox(height: 6),
        Text('It depends on', style: theme.textTheme.titleSmall?.copyWith(fontWeight: FontWeight.w700)),
        // D-367: a question's checked Urdu when the reader asked for Urdu; the follow-up still names the English
        // question the server asked (its record's words)
        for (final f in (a['missing_facts'] as List))
          onAnswerFact == null
              ? _question('• ', f as Map, body, urduBody)
              : Padding(
                  padding: const EdgeInsets.only(top: 4),
                  child: ActionChip(
                    avatar: const Icon(Icons.edit_note, size: 18),
                    label: _question('', f as Map, null, urduBody.copyWith(fontSize: 15)),
                    onPressed: () => onAnswerFact!('${f['question']}'),
                  ),
                ),
      ],
      if (onPickTerritory != null && a['scope'] is Map && (a['scope'] as Map)['all_areas'] == true)
        ..._areas(context, 'Where do you live? Ask again for your area:'),
      // D-395: words about a judgment that failed the checks were withheld; said so, so the gap is never read as
      // "no court has said anything"
      if (a['withheld'] is Map && (a['withheld'] as Map)['note'] != null) ...[
        const SizedBox(height: 10),
        Text('${(a['withheld'] as Map)['note']}', style: small),
      ],
      // D-355 (B1): what the judgment search found; "none" is information about the library, never an error
      if (precedent != null && precedent['outcome'] != 'joined' && precedent['note'] != null) ...[
        const SizedBox(height: 10),
        Text('${precedent['note']}', style: small),
        if ((precedent['coverage'] as List? ?? const []).isNotEmpty)
          Theme(
            data: theme.copyWith(dividerColor: Colors.transparent),
            child: ExpansionTile(
              tilePadding: EdgeInsets.zero,
              title: Text('Courts and years searched', style: small.copyWith(fontWeight: FontWeight.w600)),
              children: [for (final c in (precedent['coverage'] as List)) Align(alignment: Alignment.centerLeft, child: Text('$c', style: small))],
            ),
          ),
      ],
      if (mode.showRevision) RevisionList([
        for (final h in order)
          if ((quoted[h] ?? const []).isNotEmpty) (label: '${(citations[h] as Map)['label']}',
              heading: (citations[h] as Map)['heading'] as String?, words: quoted[h]!.toSet().toList()),
      ]),
      const SizedBox(height: 12),
      Row(children: [
        Expanded(child: Text(mode.showRecordPanel ? 'Authorities' : 'Sources',
            style: theme.textTheme.titleSmall?.copyWith(fontWeight: FontWeight.w700))),
        if (mode.copyCitation && order.isNotEmpty)
          TextButton.icon(
            onPressed: () {
              Clipboard.setData(ClipboardData(text: citationList([for (final h in order) citations[h] as Map])));
              ScaffoldMessenger.maybeOf(context)?.showSnackBar(const SnackBar(content: Text('Citations copied')));
            },
            icon: const Icon(Icons.copy_all_outlined, size: 18),
            label: const Text('Copy citations'),
          ),
      ]),
      for (final h in order) _source(context, order.indexOf(h) + 1, citations[h] as Map, quoted[h], marker, small),
      const SizedBox(height: 10),
      Text('Legal information, not legal advice. Check the sources; for your own matter, consult an advocate.',
          style: theme.textTheme.bodySmall),
    ];
  }

  /// A question to the reader: its checked Urdu right to left when there is one, else its English
  Widget _question(String lead, Map f, TextStyle? english, TextStyle urdu) {
    final ur = f['question_ur'];
    if (ur is String) return Text('$lead$ur', style: urdu, textDirection: TextDirection.rtl);
    return Text('$lead${f['question']}', style: english);
  }

  /// One numbered source: its record citation, heading, the Part and Chapter it sits in (D-354), and its standing as
  /// the records hold it (D-357, C4), or for a judgment its court and date line.
  Widget _source(BuildContext context, int n, Map c, List<String>? quotes, TextStyle marker, TextStyle small) {
    final theme = Theme.of(context);
    final divisions = [for (final d in (c['divisions'] as List? ?? const [])) '$d'];
    final status = c['kind'] == 'provision' ? lawStatusLine(c['law'] as Map?) : null;
    final card = c['judgment'] is Map ? c['judgment'] as Map : null;
    return InkWell(
      onTap: () => _open(context, c, quotes),
      child: Padding(
        padding: const EdgeInsets.symmetric(vertical: 6),
        child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
          SizedBox(width: 28, child: Text('[$n]', style: marker.copyWith(fontSize: 13))),
          Expanded(
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Text(
                [c['label'], c['heading']].where((x) => x != null).join(': '),
                style: TextStyle(fontSize: 13, color: theme.colorScheme.primary, decoration: TextDecoration.underline),
              ),
              if (divisions.isNotEmpty) Text(divisions.join(' › '), style: small),
              if (status != null) Text(status, style: small),
              for (final p in (c['print_notes'] as List? ?? const [])) PrintNote('$p'),
              for (final w in [...(c['withdrawn_in'] as List? ?? const []), ...(c['changed_in'] as List? ?? const [])]
                  .whereType<Map>())
                AreaNote(
                  territory: '${w['territory']}',
                  byLaw: '${w['law']}',
                  effect: '${w['effect'] ?? 'removed'}',
                  onOpen: () =>
                      context.push(w['provision_id'] == null ? '/instrument/${w['law_id']}' : '/provision/${w['provision_id']}'),
                ),
              if (card != null && (card['reported_as'] as List? ?? const []).isNotEmpty)
                Text('Reported as ${(card['reported_as'] as List).join('; ')}', style: small),
            ]),
          ),
        ]),
      ),
    );
  }

  /// The case a group of judgment claims comes from (D-357, A2): parties as published (withheld names stay withheld),
  /// the record citation, the bench as printed and the outcome as recorded. Every field is a record.
  Widget _caseHead(BuildContext context, Map c, TextStyle small) {
    final card = c['judgment'] is Map ? c['judgment'] as Map : null;
    final bench = [for (final b in (card?['bench'] as List? ?? const [])) '$b'];
    final outcome = card?['outcome'] == null ? null : '${card!['outcome']}'.replaceAll('_', ' ');
    final title = card?['parties'] ?? card?['case'];
    return Padding(
      padding: const EdgeInsets.only(top: 6, bottom: 4),
      child: Container(
        width: double.infinity,
        padding: const EdgeInsets.fromLTRB(12, 10, 12, 10),
        decoration: BoxDecoration(
          border: Border(left: BorderSide(color: Theme.of(context).colorScheme.secondary, width: 3)),
        ),
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          if (title != null) Text('$title', style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 15)),
          Text('${card?['citation'] ?? c['label']}', style: small),
          if (bench.isNotEmpty) Text('Bench: ${bench.join('; ')}', style: small),
          if (outcome != null) Text('Outcome (as recorded): $outcome', style: small),
          if (card?['names_withheld'] == true) Text('Names are withheld in this judgment.', style: small),
        ]),
      ),
    );
  }

  /// After a judgment's claims: its standing for this reader (the recorded rules, never the writer's word), a note
  /// when the court read a text of the law since replaced, what later courts did, and what it cites (A3).
  List<Widget> _caseFoot(BuildContext context, Map c, TextStyle small) {
    final card = c['judgment'] is Map ? c['judgment'] as Map : null;
    final provs = [for (final p in (card?['cites_provisions'] as List? ?? const [])) '${(p as Map)['citation']}'];
    final cases = [
      for (final x in (card?['cites_cases'] as List? ?? const [])) '${(x as Map)['citation'] ?? x['as_printed']}'
    ];
    final later = (card?['later_history'] as List? ?? const []).cast<Map>();
    String few(List<String> xs) => xs.length <= 5 ? xs.join('; ') : '${xs.take(5).join('; ')}; and ${xs.length - 5} more';
    return [
      Padding(
        padding: const EdgeInsets.only(bottom: 2),
        child: Text(authorityLine('${c['authority'] ?? 'not_recorded'}'), style: small),
      ),
      if (c['earlier_text'] == true)
        Text('The court read an earlier text of this law; the law has been amended since.', style: small),
      for (final l in later)
        Text(
            l['outcome'] != null
                ? 'Later: ${l['court']}, ${'${l['outcome']}'.replaceAll('_', ' ')}${l['decided_on'] != null ? ' (${l['decided_on']})' : ''}.'
                : 'Later: a decision of the ${l['court']} exists; its outcome awaits a lawyer\'s review.',
            style: small),
      if (provs.isNotEmpty) Text('The judgment cites: ${few(provs)}', style: small),
      if (cases.isNotEmpty) Text('Cases it cites: ${few(cases)}', style: small),
      const SizedBox(height: 8),
    ];
  }

  void _open(BuildContext context, Map citation, [List<String>? quotes]) {
    if (citation['kind'] == 'provision' && citation['key'] != null) {
      context.push(Uri(path: '/provision/${citation['key']}',
              queryParameters: (quotes == null || quotes.isEmpty) ? null : {'quote': quotes})
          .toString());
    }
    if (citation['kind'] == 'judgment_paragraph' && citation['judgment_id'] != null) {
      // the judgment opens at the paragraph the claim rests on, highlighted (A6)
      context.push(Uri(path: '/judgment/${citation['judgment_id']}', queryParameters: {'paragraph': '${citation['key']}'})
          .toString());
    }
  }
}

/// The answer's authorities as an advocate pastes them: one to a line, each the server's own record label with its paragraph (INV-1), a
/// judgment with its reported citations and a law with its standing when that is not simply in force.
String citationList(Iterable<Map> citations) => [
      for (final c in citations)
        [
          if (c['judgment'] is Map && (c['judgment'] as Map)['parties'] != null) '${(c['judgment'] as Map)['parties']}, ',
          '${c['label']}',
          if (c['kind'] == 'provision' && c['heading'] != null) ': ${c['heading']}',
          if (c['judgment'] is Map && ((c['judgment'] as Map)['reported_as'] as List? ?? const []).isNotEmpty)
            ' (reported as ${((c['judgment'] as Map)['reported_as'] as List).join('; ')})',
        ].join(),
    ].join('\n');

/// D-432, for the advocate and the judge: the date and place the law was read for, and the standing of every law cited,
/// from the records, before a word of the answer.
class RecordPanel extends StatelessWidget {
  final Map<String, dynamic> answer;
  const RecordPanel(this.answer, {super.key});
  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final small = theme.textTheme.bodySmall?.copyWith(fontSize: 13, height: 1.45);
    final scope = answer['scope'] is Map ? answer['scope'] as Map : const {};
    final place = scope['territory'] is String && '${scope['territory']}'.isNotEmpty
        ? '${answerTerritories[scope['territory']] ?? scope['territory']}, with federal law' : 'every area found';
    final laws = <String, String>{};   // each law once, then laws of the same standing together
    for (final c in (answer['citations'] as Map).values) {
      if (c is! Map || c['kind'] != 'provision' || c['law'] is! Map) continue;
      final status = lawStatusLine(c['law'] as Map);
      final name = '${c['law_title'] ?? c['label']}';
      if (status != null) laws.putIfAbsent(name, () => status);
    }
    return Container(
      width: double.infinity,
      margin: const EdgeInsets.only(bottom: 12),
      padding: const EdgeInsets.fromLTRB(12, 10, 12, 10),
      decoration: BoxDecoration(
        border: Border.all(color: theme.dividerColor),
        borderRadius: BorderRadius.circular(10),
      ),
      child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Text('Law read as at ${scope['as_of'] ?? 'the date above'}, for $place',
            style: small?.copyWith(fontWeight: FontWeight.w700)),
        for (final standing in laws.values.toSet()) Padding(
          padding: const EdgeInsets.only(top: 3),
          child: Text('${[for (final l in laws.entries) if (l.value == standing) l.key].join('; ')}: $standing', style: small),
        ),
      ]),
    );
  }
}

/// D-432, for the student: each source as a card to revise from. The heading asks; the law's own quoted words answer,
/// behind a tap. Nothing here is written by the model.
class RevisionList extends StatelessWidget {
  final List<({String label, String? heading, List<String> words})> cards;
  const RevisionList(this.cards, {super.key});
  @override
  Widget build(BuildContext context) {
    if (cards.isEmpty) return const SizedBox.shrink();
    final theme = Theme.of(context);
    return Padding(
      padding: const EdgeInsets.only(top: 12),
      child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Text('Revise: what does each source say?', style: theme.textTheme.titleSmall?.copyWith(fontWeight: FontWeight.w700)),
        for (final c in cards)
          Theme(
            data: theme.copyWith(dividerColor: Colors.transparent),
            child: ExpansionTile(
              tilePadding: EdgeInsets.zero,
              childrenPadding: const EdgeInsets.only(left: 12, bottom: 8),
              expandedCrossAxisAlignment: CrossAxisAlignment.start,
              title: Text(c.heading ?? c.label, style: const TextStyle(fontSize: 14, fontWeight: FontWeight.w600)),
              subtitle: c.heading == null ? null : Text(c.label, style: theme.textTheme.bodySmall),
              children: [for (final w in c.words) Padding(
                padding: const EdgeInsets.only(bottom: 6),
                child: Text('“$w”', style: const TextStyle(fontSize: 14, height: 1.5, fontStyle: FontStyle.italic)),
              )],
            ),
          ),
      ]),
    );
  }
}

/// D-424: the items of a list the law prints, in its order and nesting, with the law's own labels. A long list opens with
/// its first items and says how many there are; nothing is left out of it.
class LawListItems extends StatefulWidget {
  final List<Map> items;
  final List<String> tail;
  final TextStyle style;
  const LawListItems(this.items, this.tail, this.style, {super.key});
  static const shown = 12;

  @override
  State<LawListItems> createState() => _LawListItemsState();
}

class _LawListItemsState extends State<LawListItems> {
  bool _all = false;

  @override
  Widget build(BuildContext context) {
    final cut = !_all && widget.items.length > LawListItems.shown;
    final xs = cut ? widget.items.take(LawListItems.shown).toList() : widget.items;
    return Padding(
      padding: const EdgeInsets.only(bottom: 8),
      child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        for (final i in xs)
          Padding(
            padding: EdgeInsets.only(left: 8.0 + 20.0 * ((i['depth'] as num?) ?? 0), bottom: 4),
            child: Text.rich(TextSpan(style: widget.style, children: [
              TextSpan(text: '(${i['label']}) ', style: const TextStyle(fontWeight: FontWeight.w600)),
              TextSpan(text: '${i['text']}'),
            ])),
          ),
        if (cut)
          TextButton(
            onPressed: () => setState(() => _all = true),
            child: Text('Show all ${widget.items.length}'),
          )
        else
          for (final t in widget.tail)
            Padding(padding: const EdgeInsets.only(left: 8, bottom: 4), child: Text(t, style: widget.style)),
      ]),
    );
  }
}

/// D-365: the escalation line from the server's {about, question, note}: what is at stake, then the note.
String escalationLine(Map esc) {
  final about = [for (final x in (esc['about'] as List? ?? const [])) '$x'];
  final lead = about.isEmpty
      ? 'This question concerns liberty, safety, a home, a family or a time limit.'
      : 'This answer concerns ${about.length == 1 ? about.first : '${about.sublist(0, about.length - 1).join(', ')} and ${about.last}'}.';
  return '$lead ${esc['note'] ?? ''}'.trim();
}

/// A judgment's standing for the reader's courts, from the recorded constitutional rules (A24); the writer never
/// says it (policy rule 4).
String authorityLine(String authority) => switch (authority) {
      'binding' => 'Binding on the courts of the area asked about, under the recorded rules.',
      'not_binding' => 'Not binding on the courts of the area asked about; a court there may still follow it.',
      _ => 'Whether this judgment binds the courts of the area asked about is not recorded.',
    };

/// The cited law's standing as the records hold it at the answer's date (D-357, C4).
String? lawStatusLine(Map? law) {
  if (law == null || law['status'] == null) return null;
  final on = law['as_of'] == null ? '' : ' on ${law['as_of']}';
  final asAt = law['as_of'] == null ? '' : ' as at ${law['as_of']}';
  final status = '${law['status']}';
  final reason = law['currency_reason'] as String?;
  if (reason != null) {
    // D-432: the same words as the law's own page (docs/13: never overstate). Most laws are in force by the owner's
    // presumption, and an answer that called those "in force (as recorded)" said more than the record does
    final w = lawStatusWording(currency: law['currency'] as String?, reason: reason, commencedOn: law['commenced_on'] as String?);
    return switch (w.standing) {
      Standing.inForce => '${w.title}$on (as recorded)',
      Standing.presumed => '${w.title}$on: no repeal recorded; not checked against an official source',
      Standing.unknown => '${w.title}: check its standing before relying on it',
      // "as at", so the date answered for is never read as the day of the repeal
      Standing.historical => '${w.title}${asAt.isEmpty ? '' : ',$asAt'}: check its standing before relying on it',
      Standing.notLaw => 'Not law$asAt (${w.title.toLowerCase()}): check its standing before relying on it',
    };
  }
  if (status == 'in_force' && law['currency'] == 'current') return 'In force$on (as recorded)';
  final word = switch (status) {
    'lapsed' => 'Recorded as lapsed',
    'repealed' => 'Recorded as repealed',
    'in_force' => 'Recorded as in force, but not current',
    _ => 'Status recorded as ${status.replaceAll('_', ' ')}',
  };
  return '$word${asAt.isEmpty ? '' : ',$asAt'}: check its standing before relying on it';
}

/// The name a reader knows a cited judgment by, from its record card: parties as displayed, else the case as printed,
/// else the record citation (D-357); never composed by the writer
String caseName(Map citations, String judgmentId) {
  for (final c in citations.values) {
    if (c is Map && c['kind'] == 'judgment_paragraph' && '${c['judgment_id']}' == judgmentId) {
      final card = c['judgment'] is Map ? c['judgment'] as Map : const {};
      final parties = card['parties'];
      return '${parties ?? card['case'] ?? c['label']}';
    }
  }
  return 'another judgment';
}

/// One recorded treatment between two judgments of the answer (D-360): positive and neutral ones are machine-read
/// from the citing judgment's words until a lawyer verifies them; a negative one is shown only once verified
String relationLine(Map r, String citing, String cited) {
  final verb = switch ('${r['treatment']}') {
    'per_incuriam' => 'held per incuriam',
    final t => t,
  };
  final read = r['verified'] == true ? 'verified' : 'read by machine from its words, not yet verified';
  final line = '$citing $verb $cited ($read).';
  return r['conflict'] == true ? '$line Both are shown; this answer does not choose between them.' : line;
}

String _thousands(int n) => n.toString().replaceAllMapped(RegExp(r'\B(?=(\d{3})+(?!\d))'), (_) => ',');

/// D-386 (docs/13 §5): what a decline searched -- how many laws, of which places, as in force on which day.
String searchedLine(Map<String, dynamic> s) {
  final t = '${s['territory'] ?? ''}';
  final places = t.isEmpty
      ? 'federal law and the law of every province and territory'
      : t == 'ict'
          ? "federal law, which is Islamabad's law"
          : '${answerTerritories[t] ?? t} law and federal law';
  final n = s['laws'];
  final laws = n is int ? '${_thousands(n)} laws: ' : '';
  return 'Searched $laws$places, as in force on ${humanDate('${s['as_of']}')}.';
}

/// D-386: the sections nearest a declined question, apart from any answer and never styled as one. Each shows its
/// citation and heading (from records, INV-1) and the opening of its own text, and opens the provision.
class NearestSections extends StatelessWidget {
  final List<Map<String, dynamic>> items;
  const NearestSections(this.items, {super.key});

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final small = theme.textTheme.bodySmall;
    return Container(
      width: double.infinity,
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(
        borderRadius: BorderRadius.circular(14),
        border: Border.all(color: theme.colorScheme.outlineVariant),
      ),
      child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        const Text('Sections that may be relevant', style: TextStyle(fontWeight: FontWeight.w700)),
        const SizedBox(height: 4),
        Text('We could not confirm that these answer your question, so no answer was written from them. '
            'Below are the law\'s own words: read them, or ask in other words.', style: small),
        for (final n in items) ...[
          const SizedBox(height: 12),
          InkWell(
            onTap: () => context.push('/provision/${n['unit_id']}'),
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Text(n['heading'] == null || '${n['heading']}'.isEmpty ? '${n['citation']}' : '${n['citation']}: ${n['heading']}',
                  style: TextStyle(color: theme.colorScheme.primary, fontWeight: FontWeight.w600)),
              if (copyPlace(n, items) case final place?) Text(place, style: small),
              if ('${n['snippet'] ?? ''}'.trim().isNotEmpty)
                Container(
                  margin: const EdgeInsets.only(top: 6),
                  padding: const EdgeInsets.only(left: 10),
                  decoration: BoxDecoration(
                      border: Border(left: BorderSide(color: theme.colorScheme.outlineVariant, width: 2))),
                  child: Text(nearestSnippet('${n['snippet']}'),
                      style: const TextStyle(fontFamily: 'Spectral', fontSize: 14, height: 1.5)),
                ),
            ]),
          ),
        ],
      ]),
    );
  }
}

/// the opening of a section's own text, cut at a word, never past 280 characters
String nearestSnippet(String text, [int max = 280]) {
  final t = text.replaceAll(RegExp(r'\s+'), ' ').trim();
  if (t.length <= max) return t;
  final cut = t.lastIndexOf(' ', max);
  return '${t.substring(0, cut > max ~/ 2 ? cut : max)} …';
}
