import 'package:flutter/gestures.dart';
import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';
import '../design/components.dart';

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
  const AnswerBody(this.answer, {super.key, this.onPickTerritory});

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
          if (a['refer_to'] == 'precedent')
            TextButton(onPressed: () => context.push('/judgments'), child: const Text('Search the judgments instead')),
          if ((a['nearest'] as List).isNotEmpty) ...[
            const SizedBox(height: 10),
            const Text('Nearest provisions (not an answer):', style: TextStyle(fontWeight: FontWeight.w700)),
            for (final n in (a['nearest'] as List))
              Align(
                alignment: Alignment.centerLeft,
                child: TextButton(
                    onPressed: () => context.push('/provision/${(n as Map)['unit_id']}'), child: Text('${n['citation']}')),
              ),
          ],
        ];
      default:
        return [Notice('${a['note'] ?? 'No answer could be shown.'}', icon: Icons.info_outline)];
    }
  }

  List<Widget> _areas(BuildContext context, String label) => [
        const SizedBox(height: 8),
        Text(label, style: const TextStyle(fontWeight: FontWeight.w700)),
        const SizedBox(height: 4),
        Wrap(spacing: 6, runSpacing: 6, children: [
          for (final t in answerTerritories.entries)
            ActionChip(label: Text(t.value), onPressed: () => onPickTerritory!(t.key)),
        ]),
      ];

  List<Widget> _prose(BuildContext context, Map<String, dynamic> a) {
    final theme = Theme.of(context);
    final citations = (a['citations'] as Map).cast<String, dynamic>();
    final order = <String>[];                       // handles in the order the reader first meets them
    int number(String h) {
      if (!order.contains(h)) order.add(h);
      return order.indexOf(h) + 1;
    }

    final body = theme.textTheme.bodyLarge?.copyWith(fontSize: 16, height: 1.55) ?? const TextStyle(fontSize: 16, height: 1.55);
    final marker = TextStyle(fontSize: 11, color: theme.colorScheme.secondary, fontWeight: FontWeight.w700);
    final widgets = <Widget>[];
    String? lastHeading;
    for (final b in (a['blocks'] as List)) {
      final kind = '${(b as Map)['kind']}';
      final heading = _blockHeading[kind];
      if (heading != null && heading != lastHeading) {
        widgets.add(Padding(
          padding: const EdgeInsets.only(top: 12, bottom: 4),
          child: Text(heading, style: theme.textTheme.titleSmall?.copyWith(fontWeight: FontWeight.w700)),
        ));
      }
      lastHeading = heading;
      final spans = <InlineSpan>[];
      for (final c in (b['claims'] as List)) {
        spans.add(TextSpan(text: '${(c as Map)['text']} '));
        for (final h in (c['citations'] as List)) {
          final cit = citations['$h'];
          if (cit == null) continue;
          final n = number('$h');
          spans.add(TextSpan(
            text: '[$n] ',
            style: marker,
            recognizer: TapGestureRecognizer()..onTap = () => _open(context, cit as Map),
          ));
        }
      }
      widgets.add(Padding(
        padding: const EdgeInsets.only(bottom: 8),
        child: Text.rich(TextSpan(
            style: kind == 'short_answer' ? body.copyWith(fontWeight: FontWeight.w700) : body, children: spans)),
      ));
    }
    // D-350: where one cited section yields to another ("subject to", "notwithstanding"), the server states it from
    // the link record, in a fixed sentence with the records' own labels; the markers open both sections.
    final conflicts = (a['conflicts'] as List?) ?? const [];
    if (conflicts.isNotEmpty) {
      final heading = _blockHeading['conflict']!;
      if (lastHeading != heading) {
        widgets.add(Padding(
          padding: const EdgeInsets.only(top: 12, bottom: 4),
          child: Text(heading, style: theme.textTheme.titleSmall?.copyWith(fontWeight: FontWeight.w700)),
        ));
      }
      for (final c in conflicts) {
        if (c is! Map || c['text'] == null) continue;
        final spans = <InlineSpan>[TextSpan(text: '${c['text']} ')];
        for (final h in [c['over'], c['prevails']]) {
          final cit = citations['$h'];
          if (cit == null) continue;
          spans.add(TextSpan(
            text: '[${number('$h')}] ',
            style: marker,
            recognizer: TapGestureRecognizer()..onTap = () => _open(context, cit as Map),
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
    return [
      if (a['scope'] is Map && (a['scope'] as Map)['all_areas'] == true)
        Padding(
          padding: const EdgeInsets.only(bottom: 10),
          child: Notice('No area was chosen, so this draws on the law of every area found. Each rule names its law, '
              'which says where it applies. Choose your area for an answer about your own.',
              icon: Icons.public),
        ),
      ...widgets,
      if ((a['missing_facts'] as List).isNotEmpty) ...[
        const SizedBox(height: 6),
        Text('It depends on', style: theme.textTheme.titleSmall?.copyWith(fontWeight: FontWeight.w700)),
        for (final f in (a['missing_facts'] as List)) Text('• ${(f as Map)['question']}', style: body),
      ],
      if (onPickTerritory != null && a['scope'] is Map && (a['scope'] as Map)['all_areas'] == true)
        ..._areas(context, 'Where do you live? Ask again for your area:'),
      const SizedBox(height: 12),
      Text('Sources', style: theme.textTheme.titleSmall?.copyWith(fontWeight: FontWeight.w700)),
      for (final h in order)
        InkWell(
          onTap: () => _open(context, citations[h] as Map),
          child: Padding(
            padding: const EdgeInsets.symmetric(vertical: 6),
            child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
              SizedBox(width: 28, child: Text('[${order.indexOf(h) + 1}]', style: marker.copyWith(fontSize: 13))),
              Expanded(
                child: Text(
                  [(citations[h] as Map)['label'], (citations[h] as Map)['heading']].where((x) => x != null).join(': '),
                  style: TextStyle(fontSize: 13, color: theme.colorScheme.primary, decoration: TextDecoration.underline),
                ),
              ),
            ]),
          ),
        ),
      const SizedBox(height: 10),
      Text('Legal information, not legal advice. Check the sources; for your own matter, consult an advocate.',
          style: theme.textTheme.bodySmall),
    ];
  }

  void _open(BuildContext context, Map citation) {
    if (citation['kind'] == 'provision' && citation['key'] != null) context.push('/provision/${citation['key']}');
    if (citation['kind'] == 'judgment_paragraph' && citation['judgment_id'] != null) {
      context.push('/judgment/${citation['judgment_id']}');
    }
  }
}
