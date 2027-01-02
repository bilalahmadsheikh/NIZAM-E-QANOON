import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import '../design/components.dart';
import '../domain/documents_models.dart';
import '../domain/forum.dart';
import '../domain/limits.dart' show LimitRecord;
import '../domain/starting_points.dart' show emergencyLine;
import '../state/documents_state.dart';
import '../state/library_state.dart';
import 'start_here.dart' show GoLine, HelpLineTile;
import 'time_limits.dart' show LimitArea;

/// What happened, in the words a person would use (docs/06 §8, D-477).
class WhereToGoScreen extends ConsumerWidget {
  const WhereToGoScreen({super.key});
  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final text = Theme.of(context).textTheme;
    return LibraryScaffold(
      title: 'Where to go',
      selected: 0,
      showScope: false,
      body: ReadingWidth(
        child: ListView(padding: const EdgeInsets.fromLTRB(20, 20, 20, 32), children: [
          Text('Which court or office?', style: text.headlineSmall),
          const SizedBox(height: 6),
          Text('A case taken to the wrong place loses time and money. Choose what happened, and see where the law sends it.', style: text.bodyMedium),
          ...ref.watch(troublesProvider).when(
                loading: () => const [Padding(padding: EdgeInsets.only(top: 24), child: LoadingStructure())],
                error: (e, _) => [LoadFailure(e, onRetry: () => ref.invalidate(troublesProvider))],
                data: (groups) => [
                  for (final g in groups) ...[
                    Padding(
                      padding: const EdgeInsets.only(top: 26, bottom: 10),
                      child: Semantics(header: true, child: Text(g.say, style: text.titleMedium)),
                    ),
                    for (final t in g.troubles) GoLine(text: t.say, urdu: t.sayUr, onTap: () => context.push('/where/${t.key}')),
                  ],
                  // D-495: for somebody already in a case, or revising one
                  if (ref.watch(coursesProvider).valueOrNull case final courses? when courses.isNotEmpty) ...[
                    Padding(
                      padding: const EdgeInsets.only(top: 26, bottom: 10),
                      child: Semantics(header: true, child: Text('A case from start to end', style: text.titleMedium)),
                    ),
                    for (final c in courses) GoLine(icon: Icons.route_outlined, text: c.say, urdu: c.sayUr, onTap: () => context.push('/course/${c.key}')),
                  ],
                ],
              ),
        ]),
      ),
    );
  }
}

/// The court or office for one trouble in one area, with the law's own words, and what to do about time, cost and paper next.
class PlaceScreen extends ConsumerWidget {
  final String trouble;
  const PlaceScreen({super.key, required this.trouble});
  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final theme = Theme.of(context);
    final area = ref.watch(territoryProvider);
    // asked for with the page, so the papers stand there when the answer does; a draft waiting for approval is not served, and gets no button
    final served = ref.watch(documentSearchProvider((category: '', q: ''))).valueOrNull ?? const [];
    final about = ref.watch(troublesProvider).valueOrNull?.expand((g) => g.troubles).where((t) => t.key == trouble).firstOrNull;
    return LibraryScaffold(
      title: 'Where to go',
      selected: 0,
      showScope: false,
      body: ReadingWidth(
        child: ListView(padding: const EdgeInsets.fromLTRB(20, 20, 20, 32), children: [
          Text(about?.say ?? 'Which court or office?', style: theme.textTheme.headlineSmall),
          const SizedBox(height: 16),
          if (about?.emergency ?? false) ...[const HelpLineTile(emergencyLine), const SizedBox(height: 16)],
          const LimitArea(),
          const SizedBox(height: 18),
          if (area.isEmpty)
            const Notice('Choose where it happened. Each area has its own courts and offices.', icon: Icons.place_outlined)
          else
            ...ref.watch(placeProvider((trouble: trouble, area: area))).when(
                  loading: () => const [LoadingStructure()],
                  error: (e, _) => [LoadFailure(e, onRetry: () => ref.invalidate(placeProvider))],
                  data: (a) => _answer(context, a, [for (final d in served) if (a.papers.contains(d.id)) d]),
                ),
        ]),
      ),
    );
  }

  List<Widget> _answer(BuildContext context, ForumAnswer a, List<DocumentSummary> papers) {
    final theme = Theme.of(context);
    final quiet = theme.textTheme.bodySmall;
    Widget heading(String say) => Padding(
          padding: const EdgeInsets.only(top: 18, bottom: 10),
          child: Semantics(header: true, child: Text(say, style: theme.textTheme.titleLarge)),
        );
    List<Widget> steps(String stage) => [
          for (final s in a.steps)
            if (s.stage == stage)
              Padding(
                padding: const EdgeInsets.only(bottom: 14),
                child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                  Text(s.say, style: theme.textTheme.bodyMedium?.copyWith(fontWeight: FontWeight.w600)),
                  LawWords(s.quote, s.law),
                ]),
              ),
        ];
    final first = steps('first');
    return [
      if (a.why != null) Notice('${a.why} Ask at the nearest district court\'s filing counter.', icon: Icons.help_outline),
      for (final p in a.places)
        Padding(
          padding: const EdgeInsets.only(bottom: 12),
          child: PaperCard(
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              if (p.when != null) ...[Text(p.when!, style: TextStyle(fontSize: 13.5, fontWeight: FontWeight.w600, color: theme.colorScheme.secondary)), const SizedBox(height: 4)],
              Text(p.go, style: theme.textTheme.titleLarge),
              for (final w in p.law) LawWords(w.quote, w.law),
              if (p.note != null) Padding(padding: const EdgeInsets.only(top: 8), child: Text(p.note!, style: const TextStyle(height: 1.45))),
            ]),
          ),
        ),
      if (first.isNotEmpty || a.limit != null || a.fee != null || papers.isNotEmpty) ...[
        heading('Before you go'),
        ...first,
        if (a.limit != null)
          GoLine(icon: Icons.event_outlined, text: 'How long there is to file', onTap: () => context.push('/limits/cases?about=${a.limit}')),
        if (a.fee != null) GoLine(icon: Icons.payments_outlined, text: 'What it costs to file', onTap: () => context.push('/fees?kind=${a.fee}')),
        for (final d in papers) GoLine(icon: Icons.description_outlined, text: 'Prepare: ${d.title}', onTap: () => context.push('/documents/${d.id}')),
      ],
      for (final (stage, title) in const [('then', 'What happens next'), ('after', 'If you disagree with the decision')])
        if (steps(stage) case final s when s.isNotEmpty) ...[heading(title), ...s],
      if (a.course != null && a.places.isNotEmpty) ...[
        const SizedBox(height: 10),
        GoLine(
            icon: Icons.route_outlined,
            text: a.course == 'criminal' ? 'A criminal case from start to end' : 'A civil case from start to end',
            onTap: () => context.push('/course/${a.course}')),
      ],
      const SizedBox(height: 14),
      Text(a.note, style: quiet?.copyWith(height: 1.5)),
    ];
  }
}

/// The law's printed words, set off by a rule (many of them carry quotation marks of their own), and where they stand.
class LawWords extends StatelessWidget {
  final String quote;
  final LimitRecord? law;
  const LawWords(this.quote, this.law, {super.key});
  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
      const SizedBox(height: 10),
      DecoratedBox(
        decoration: BoxDecoration(border: Border(left: BorderSide(color: theme.colorScheme.secondary, width: 2))),
        child: Padding(
          padding: const EdgeInsets.only(left: 12),
          child: Text('${RegExp(r'^[a-z]').hasMatch(quote) ? '… ' : ''}$quote …', style: const TextStyle(fontFamily: 'Spectral', fontSize: 15, height: 1.5)),
        ),
      ),
      if (law != null)
        InkWell(
          onTap: () => context.push('/provision/${law!.id}'),
          child: Padding(
              padding: const EdgeInsets.symmetric(vertical: 6),
              child: Text(law!.citation, style: theme.textTheme.bodySmall?.copyWith(decoration: TextDecoration.underline))),
        ),
    ]);
  }
}
