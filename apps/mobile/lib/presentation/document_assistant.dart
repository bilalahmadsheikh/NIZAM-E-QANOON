import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import '../design/components.dart';
import '../domain/documents_models.dart';
import '../state/documents_state.dart';

/// D-462: whether a message may be about a paper, so the server is asked before it is searched as a question of law.
/// Deliberately wide: the server's rules decide (nizam/domain/documents/assist.py); this only saves a question with no
/// such word in it a round trip.
bool mayNameDocument(String text) => _paper.hasMatch(text);
final _paper = RegExp(
    r'\b(?:affidavit|agreement|contract|deed|notice|application|petition|complaint|letter|undertaking|declaration'
    r'|certificate|(?:v|w)akalat|attorney|plaint|suit|claim|request|authori[sz]ation|dawa|case|document|form|template)s?\b'
    r'|hala?f ?na|bayan|iqrar|d[a]?rkh[wu]?a?st|\barzi\b|m[uo]a?h?ida|(?:kiraya|mukhtar) ?nama|shikay|dast[a]?w?ve?z'
    r'|حلف|بیان|اقرار|درخواست|عرضی|معاہد|نام[ہے]|شکایت|دستاویز|نوٹس|فارم|ایگریمنٹ|ایفیڈیوٹ',
    caseSensitive: false);

/// What the form shows for a date; the server keeps and prints dates as 2026-05-03.
String shownValue(AssistField f) {
  final m = RegExp(r'^(\d{4})-(\d{2})-(\d{2})$').firstMatch(f.value);
  if (f.type != FieldType.date || m == null) return f.value;
  const months = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October',
    'November', 'December'];
  return '${int.parse(m[3]!)} ${months[int.parse(m[2]!) - 1]} ${m[1]}';
}

/// What to write next, for the box the reader types in.
String documentHint(DocumentAssist d) => switch (d.ask.length) {
      0 => 'Change or add a detail',
      1 => d.ask.first.label,
      _ => 'Write these details together',
    };

/// One step of a document being made in the chat: a choice of documents, the details so far and what is asked next, or the
/// finished document. Only the newest step can be acted on; an older one keeps a line saying where it had got to.
class DocumentCard extends ConsumerWidget {
  final DocumentAssist document;
  final bool current;
  final void Function(DocumentSummary chosen) onChoose;
  final void Function(String reply) onReply;
  final VoidCallback onAskInstead;
  const DocumentCard(this.document,
      {super.key, required this.current, required this.onChoose, required this.onReply, required this.onAskInstead});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final d = document;
    return switch (d.status) {
      'choose' => _choose(context),
      'nothing' => _nothing(context, 'This document is not here yet.', 'You can look through the ones that are, or ask what the law says about it.'),
      'elsewhere' => _nothing(context, 'This paper is for another area.', d.before ?? 'It is written for the law of another area.'),
      _ => current ? _filling(context, ref) : _past(context),
    };
  }

  Widget _past(BuildContext context) => Text(
      document.left == 0 ? '${document.template!.title}: every required detail given.'
          : '${document.template!.title}: ${document.filled.length} filled, ${document.left} to go.',
      style: Theme.of(context).textTheme.bodySmall);

  Widget _choose(BuildContext context) => Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Text('Which of these do you need?', style: Theme.of(context).textTheme.titleMedium),
        const SizedBox(height: 8),
        for (final t in document.templates) _option(context, t, current ? () => onChoose(t) : null),
        if (current)
          TextButton(onPressed: () => context.push('/documents'), child: const Text('None of these: see every document')),
      ]);

  Widget _option(BuildContext context, DocumentSummary t, VoidCallback? onTap) => Padding(
        padding: const EdgeInsets.only(bottom: 8),
        child: Material(
          color: Theme.of(context).colorScheme.surface,
          shape: RoundedRectangleBorder(
              borderRadius: BorderRadius.circular(12), side: BorderSide(color: Theme.of(context).dividerColor)),
          child: ListTile(
            key: Key('choose-${t.id}'),
            title: Text(t.title, style: const TextStyle(fontWeight: FontWeight.w700)),
            subtitle: Text(t.purpose),
            trailing: const Icon(Icons.chevron_right),
            onTap: onTap,
          ),
        ),
      );

  Widget _nothing(BuildContext context, String title, String why) => Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Text(title, style: Theme.of(context).textTheme.titleMedium),
        const SizedBox(height: 6),
        Text(why),
        if (current)
          Wrap(spacing: 8, children: [
            TextButton(onPressed: () => context.push('/documents'), child: const Text('See every document')),
            TextButton(onPressed: onAskInstead, child: const Text('Ask the law instead')),
          ]),
      ]);

  Widget _filling(BuildContext context, WidgetRef ref) {
    final d = document, theme = Theme.of(context), ready = d.status == 'ready';
    return Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
      Text(d.template!.title, style: theme.textTheme.titleLarge),
      const SizedBox(height: 4),
      Text(
          ready
              ? (d.left == 0 ? 'Every required detail is here. Read it once more before you use it.'
                  : '${d.left} required ${d.left == 1 ? 'detail was' : 'details were'} left out. Fill ${d.left == 1 ? 'it' : 'them'} in on the form to make the document.')
              : '${d.template!.purpose}. ${d.left} ${d.left == 1 ? 'detail' : 'details'} to go.',
          style: theme.textTheme.bodySmall),
      if (d.before != null) ...[
        const SizedBox(height: 10),
        Notice('Before you start: ${d.before!}', icon: Icons.lightbulb_outline),
      ],
      if (d.lawyerNotice != null && (d.before != null || ready)) ...[
        const SizedBox(height: 10),
        Notice(d.lawyerNotice!, icon: Icons.gavel),
      ],
      if (d.filled.isNotEmpty) ...[const SizedBox(height: 12), for (final f in d.filled) _filled(context, f)],
      for (final p in d.problems)
        Padding(
          padding: const EdgeInsets.only(top: 8),
          child: Text('${p.label}: ${p.message}', style: TextStyle(color: theme.colorScheme.error)),
        ),
      if (d.ask.isNotEmpty) ...[
        const SizedBox(height: 14),
        Text(d.ask.length == 1 ? 'Now tell me:' : 'Now tell me, in one message if you like:',
            style: const TextStyle(fontWeight: FontWeight.w700)),
        const SizedBox(height: 4),
        for (final f in d.ask)
          Padding(
            padding: const EdgeInsets.only(top: 4),
            child: Text('• ${f.label}${f.help == null ? '' : ' (${f.help})'}', style: const TextStyle(height: 1.4)),
          ),
      ],
      const SizedBox(height: 12),
      if (ready) ...[
        SizedBox(
          width: double.infinity,
          child: FilledButton.icon(
            key: const Key('assist-make'),
            onPressed: () => _open(context, make: d.left == 0),
            icon: const Icon(Icons.description_outlined),
            label: Text(d.left == 0 ? 'Make the document (Word or PDF)' : 'Finish it on the form'),
          ),
        ),
        if (d.optional.isNotEmpty) ...[
          const SizedBox(height: 10),
          Text('It can also hold: ${d.optional.map((f) => f.label).join(', ')}.', style: theme.textTheme.bodySmall),
        ],
        NextSteps(d.template!.id),
      ] else
        Wrap(spacing: 8, children: [
          TextButton.icon(
            key: const Key('assist-form'),
            onPressed: () => _open(context),
            icon: const Icon(Icons.edit_note, size: 18),
            label: const Text('Use the form instead'),
          ),
          TextButton(key: const Key('assist-skip'), onPressed: () => onReply('skip'), child: const Text('Leave out for now')),
        ]),
    ]);
  }

  void _open(BuildContext context, {bool make = false}) =>
      context.push('/documents/${document.template!.id}', extra: DocumentDraft(document.values, make: make));

  Widget _filled(BuildContext context, AssistField f) {
    final theme = Theme.of(context);
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 3),
      child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Icon(f.check ? Icons.visibility_outlined : Icons.check, size: 16, color: theme.colorScheme.secondary),
        const SizedBox(width: 8),
        Expanded(
          child: Text.rich(TextSpan(children: [
            TextSpan(text: '${f.label}: ', style: theme.textTheme.bodySmall),
            TextSpan(text: shownValue(f), style: const TextStyle(fontWeight: FontWeight.w600)),
            if (f.check) TextSpan(text: '  please check', style: theme.textTheme.bodySmall?.copyWith(color: theme.colorScheme.secondary)),
          ])),
        ),
      ]),
    );
  }
}

/// The first steps after the document is made, from its own checklist: stamp paper, signing, where it goes.
class NextSteps extends ConsumerWidget {
  final String documentId;
  const NextSteps(this.documentId, {super.key});
  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final list = ref.watch(documentChecklistProvider((id: documentId, province: ref.watch(documentProvinceProvider)))).valueOrNull;
    if (list == null) return const SizedBox.shrink();
    // what is done here (reading the note, filling the form) is behind them; a step nobody has confirmed is in the full list
    final steps = [for (final s in list.steps) if (s.status == 'sourced' && !const {'before', 'fill'}.contains(s.id)) s];
    final theme = Theme.of(context);
    return Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
      const SizedBox(height: 16),
      Text('What to do with it', style: theme.textTheme.titleMedium),
      for (final (i, s) in steps.take(5).indexed)
        Padding(
          padding: const EdgeInsets.only(top: 8),
          child: Text.rich(TextSpan(children: [
            TextSpan(text: '${i + 1}. ${s.title}. ', style: const TextStyle(fontWeight: FontWeight.w700)),
            TextSpan(text: s.detail),
          ]), style: const TextStyle(height: 1.45)),
        ),
      TextButton(
        key: const Key('assist-checklist'),
        onPressed: () => context.push('/documents/$documentId/checklist'),
        child: const Text('Every step, with its source'),
      ),
    ]);
  }
}

/// Beneath an answer about the law: the papers here that it is about.
class RelatedDocuments extends StatelessWidget {
  final List<DocumentSummary> templates;
  final void Function(DocumentSummary chosen) onChoose;
  const RelatedDocuments(this.templates, {super.key, required this.onChoose});
  @override
  Widget build(BuildContext context) => templates.isEmpty
      ? const SizedBox.shrink()
      : Padding(
          padding: const EdgeInsets.only(top: 10),
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            const Text('You can make this here:', style: TextStyle(fontWeight: FontWeight.w700)),
            const SizedBox(height: 6),
            Wrap(spacing: 8, runSpacing: 8, children: [
              for (final t in templates)
                ActionChip(avatar: const Icon(Icons.description_outlined, size: 18), label: Text(t.title), onPressed: () => onChoose(t)),
            ]),
          ]),
        );
}

/// Beneath an answer: which court, and how long there is to file, for the trouble the question is plainly about. Links only: the reader
/// chooses the area and the case there, in the law's own words (D-474, D-477).
class BeforeFiling extends StatelessWidget {
  final List limits, places, courses;
  const BeforeFiling({super.key, this.limits = const [], this.places = const [], this.courses = const []});
  @override
  Widget build(BuildContext context) {
    Widget offer(String question, IconData icon, List items, String Function(Object? key) path) => Padding(
          padding: const EdgeInsets.only(top: 10),
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Text(question, style: const TextStyle(fontWeight: FontWeight.w700)),
            const SizedBox(height: 6),
            Wrap(spacing: 8, runSpacing: 8, children: [
              for (final l in items) ActionChip(avatar: Icon(icon, size: 18), label: Text('${l['say']}'), onPressed: () => context.push(path(l['key']))),
            ]),
          ]),
        );
    return Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
      if (courses.isNotEmpty) offer('The whole case, step by step', Icons.route_outlined, courses, (k) => '/course/$k'),
      if (places.isNotEmpty) offer('Which court or office?', Icons.account_balance_outlined, places, (k) => '/where/$k'),
      if (limits.isNotEmpty) offer('How long is there to file?', Icons.event_outlined, limits, (k) => '/limits/cases?about=$k'),
    ]);
  }
}
