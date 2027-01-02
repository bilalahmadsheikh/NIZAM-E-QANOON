import 'package:flutter/material.dart';
import '../contracts/library_models.g.dart' as law;
import '../domain/law_status.dart';
import '../domain/law_units.dart';

/// A unit read the way the statute prints it: the opened unit's own words, then every served sub-unit in printed
/// order, indented by depth, each with its printed label -- '(1)', '(a)', 'Provided that'. A lazy sliver: a long
/// section (or a whole Part) costs only the rows on screen.
class StatuteText extends StatelessWidget {
  final List<law.UnitNode> nodes;
  final double size;
  /// D-357 (A6): the words an answer quoted from this unit, marked where they stand (docs/13: the provenance sheet
  /// shows the source verbatim with the matched span highlighted). The text itself is never changed.
  final List<String> quotes;
  const StatuteText({super.key, required this.nodes, required this.size, this.quotes = const []});

  @override
  Widget build(BuildContext context) => SliverList.builder(
        itemCount: nodes.length,
        itemBuilder: (context, i) => _NodeRow(node: nodes[i], size: size, first: i == 0, quotes: quotes),
      );
}

String _folded(String s) => printedDashes(s).replaceAll(RegExp(r'\s+'), ' ').trim();

/// Where [quotes] stand in [text] (after the same dash display as the text): each quote found in the text, or the
/// whole text when it lies inside a quote that runs across several lines of the unit. Whitespace may differ.
List<(int, int)> quoteRanges(String text, List<String> quotes) {
  final out = <(int, int)>[];
  final whole = _folded(text);
  for (final q in quotes) {
    final f = _folded(q);
    if (f.length < 3 || whole.isEmpty) continue;
    if (f.contains(whole)) {
      out.add((0, text.length));
      continue;
    }
    final words = f.split(' ').map(RegExp.escape).join(r'\s+');
    for (final m in RegExp(words).allMatches(text)) {
      out.add((m.start, m.end));
    }
  }
  out.sort((a, b) => a.$1.compareTo(b.$1));
  return out;
}

/// An amendment footnote marker -- the '2' of '2[Balochistan]' -- is part of the printed consolidated text and is
/// kept, never stripped (the words are the law's); it is set as a small raised numeral so it reads as a footnote
/// mark instead of a number in the sentence. Same opening shape as nzq_amendment_marks (migration 0099).
// '2[Balochistan]' (an amendment) and '4* * *' (an omission) -- the footnote number opens either
final _marker = RegExp(r'(?<![0-9.,\w])([0-9]{1,2})(?=\s*(?:\[|\*\s*\*\s*\*))');

/// The Pakistan Code PDFs print a dash after 'Whoever,' or a heading as a small double-dash glyph that their text layer
/// gives as two underscores ('committed by__', 'Explanation.__'). Page-checked on the PPC (p. 30, 17 Nov 2026). It is
/// shown as the dash it is; the stored text stays verbatim. Longer runs ('______', a blank to fill in) are untouched.
final _dashGlyph = RegExp(r'(?<!_)__(?!_)');

String printedDashes(String text) => text.replaceAll(_dashGlyph, '—');

List<InlineSpan> markedSpans(String raw, TextStyle body, {List<String> quotes = const [], Color? mark}) {
  final text = printedDashes(raw);
  final ranges = quotes.isEmpty ? const <(int, int)>[] : quoteRanges(text, quotes);
  final spans = <InlineSpan>[];
  // a run of plain text, with the quoted stretches inside it set on the highlight
  void plain(int from, int to) {
    var at = from;
    for (final (a, b) in ranges) {
      final s0 = a < from ? from : a, e0 = b > to ? to : b;
      if (e0 <= s0 || s0 < at) continue;
      if (s0 > at) spans.add(TextSpan(text: text.substring(at, s0)));
      spans.add(TextSpan(text: text.substring(s0, e0), style: TextStyle(backgroundColor: mark)));
      at = e0;
    }
    if (to > at) spans.add(TextSpan(text: text.substring(at, to)));
  }

  var at = 0;
  for (final m in _marker.allMatches(text)) {
    if (m.start > at) plain(at, m.start);
    spans.add(TextSpan(
      text: m.group(1),
      // Spectral carries real superscript numerals ('sups'); scaling them down as well made them a dot
      style: body.copyWith(
        fontFeatures: const [FontFeature.superscripts()],
        color: body.color?.withValues(alpha: .75),
      ),
    ));
    at = m.end;
  }
  if (at < text.length) plain(at, text.length);
  return spans;
}

class _NodeRow extends StatelessWidget {
  final law.UnitNode node;
  final double size;
  final bool first;
  final List<String> quotes;
  const _NodeRow({required this.node, required this.size, required this.first, this.quotes = const []});

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    final urdu = node.text_language == 'ur' || node.text_language == 'sd';
    final text = (urdu ? node.text_ur : node.text_en)?.trim();
    final omitted = node.operation == 'omitted';
    // indentation steps flatten after four levels so deep clauses stay readable on a phone
    final indent = (node.depth.clamp(0, 4)) * 18.0;
    final label = node.depth == 0 ? '' : printedLabel(node.kind, node.label);
    final showHeading = node.depth > 0 && (node.heading ?? '').trim().isNotEmpty;
    // the text already opens with its own label ("Illustration A intentionally causes ...", 295 of 934 illustrations
    // as segmented): the label is not printed beside it a second time; the text itself is shown as held (D-416)
    final textOpensWithLabel = label.isNotEmpty && text != null && text.startsWith('$label ');
    final body = TextStyle(
      fontFamily: urdu ? 'Noto Nastaliq Urdu' : 'Spectral',
      fontSize: size + (urdu ? 2 : 0),
      height: urdu ? 2.1 : 1.65,
      color: omitted ? scheme.onSurface.withValues(alpha: .55) : scheme.onSurface,
    );
    if ((text == null || text.isEmpty) && !showHeading && label.isEmpty) return const SizedBox.shrink();
    final mark = scheme.secondary.withValues(alpha: .22);
    return Padding(
      padding: EdgeInsetsDirectional.only(start: indent, top: first ? 0 : 10),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          if (showHeading)
            Padding(
              padding: const EdgeInsets.only(top: 8, bottom: 4),
              child: Text(
                // U+2068/U+2069: a label beside a heading keeps its digits and brackets in place in either script
                '\u2068${label.isEmpty ? '' : '$label '}\u2069${printedDashes(node.heading!.trim())}',
                style: TextStyle(fontWeight: FontWeight.w700, fontSize: size - 1, height: 1.4),
              ),
            ),
          // a preamble reads as its printed recitals, one paragraph each (domain/law_units.dart, D-073)
          if (text != null && text.isNotEmpty && node.kind == 'preamble' && !urdu)
            for (final (k, para) in preambleParagraphs(text).indexed)
              Padding(
                padding: EdgeInsets.only(top: k == 0 ? 0 : size * .7),
                child: Text.rich(TextSpan(children: markedSpans(para, body, quotes: quotes, mark: mark)), style: body),
              )
          else if (text != null && text.isNotEmpty)
            Row(
              crossAxisAlignment: CrossAxisAlignment.start,
              textDirection: urdu ? TextDirection.rtl : TextDirection.ltr,
              children: [
                if (label.isNotEmpty && !showHeading && !textOpensWithLabel)
                  ConstrainedBox(
                    constraints: BoxConstraints(minWidth: size * 2.2),
                    child: Padding(
                      padding: const EdgeInsetsDirectional.only(end: 8),
                      child: Text(
                        '\u2068$label\u2069',
                        style: body.copyWith(fontWeight: FontWeight.w600, fontFamily: 'Spectral'),
                      ),
                    ),
                  ),
                Expanded(
                  child: Text.rich(
                    TextSpan(children: markedSpans(omitted ? '[Omitted] $text' : text, body, quotes: quotes, mark: mark)),
                    textDirection: urdu ? TextDirection.rtl : TextDirection.ltr,
                    style: body,
                  ),
                ),
              ],
            ),
          if (node.print_note != null) PrintNote(node.print_note!),
        ],
      ),
    );
  }
}

/// D-496, D-497: an area whose own Act has taken this unit out of the law, changed its words, or added units after it,
/// with that Act to open. The words shown are the federation's; every word of the notice is the record's.
class AreaNote extends StatelessWidget {
  final String territory;
  final String byLaw;
  final String effect;
  final VoidCallback? onOpen;
  const AreaNote({super.key, required this.territory, required this.byLaw, required this.effect, this.onOpen});

  /// (what stands first in bold, what leads to the Act's name)
  (String, String) get _said => switch (effect) {
        'removed' => ('Not law in ${territoryName(territory)}. ', 'It was taken out there by '),
        'added_after' => ('${territoryName(territory)} adds more here. ', 'The new sections after this one are in '),
        _ => ('Changed in ${territoryName(territory)}. ', 'These are the federal words; the change is in '),
      };

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    return Semantics(
      container: true,
      button: onOpen != null,
      child: InkWell(
        onTap: onOpen,
        child: Container(
          margin: const EdgeInsets.only(top: 6, bottom: 4),
          padding: const EdgeInsets.fromLTRB(10, 6, 10, 7),
          decoration: BoxDecoration(border: Border(left: BorderSide(color: effect == 'removed' ? scheme.error : scheme.secondary, width: 2))),
          child: Text.rich(
            TextSpan(children: [
              TextSpan(text: _said.$1, style: const TextStyle(fontWeight: FontWeight.w700)),
              TextSpan(text: _said.$2),
              TextSpan(
                  text: '\u2068$byLaw\u2069',
                  style: onOpen == null ? null : TextStyle(color: scheme.primary, decoration: TextDecoration.underline)),
              const TextSpan(text: '.'),
            ]),
            style: TextStyle(
                fontFamily: 'Karla', fontSize: 13, height: 1.45, color: scheme.onSurface.withValues(alpha: .85)),
          ),
        ),
      ),
    );
  }
}

/// D-487: this official copy has a slip of the press here, and which other official text prints the words right. The words above it
/// are never changed: they are what the copy prints.
class PrintNote extends StatelessWidget {
  final String text;
  const PrintNote(this.text, {super.key});

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    return Semantics(
      container: true,
      child: Container(
        margin: const EdgeInsets.only(top: 6, bottom: 4),
        padding: const EdgeInsets.fromLTRB(10, 6, 10, 7),
        decoration: BoxDecoration(border: Border(left: BorderSide(color: scheme.secondary, width: 2))),
        child: Text.rich(
          TextSpan(children: [
            const TextSpan(text: 'Printing slip. ', style: TextStyle(fontWeight: FontWeight.w700)),
            TextSpan(text: text),
          ]),
          style: TextStyle(fontFamily: 'Karla', fontSize: 13, height: 1.45, color: scheme.onSurface.withValues(alpha: .85)),
        ),
      ),
    );
  }
}
