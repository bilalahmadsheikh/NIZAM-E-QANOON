import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import '../design/components.dart';
import '../domain/course.dart';
import '../state/library_state.dart';
import 'start_here.dart' show GoLine;
import 'time_limits.dart' show LimitArea;
import 'where_to_go.dart' show LawWords;

/// How a case goes from start to end in one area (docs/06 §10, D-495): each stage in plain words, the law's own words a tap below it.
class CourseScreen extends ConsumerStatefulWidget {
  final String course;
  const CourseScreen({super.key, required this.course});
  @override
  ConsumerState<CourseScreen> createState() => _CourseScreenState();
}

class _CourseScreenState extends ConsumerState<CourseScreen> {
  String _court = 'session';

  /// null until the reader chooses: open for those who read the sections, closed for somebody who wants to know what comes next
  bool? _words;

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    final area = ref.watch(territoryProvider);
    final about = ref.watch(coursesProvider).valueOrNull?.where((c) => c.key == widget.course).firstOrNull;
    final words = _words ?? ref.watch(readingModeProvider) != ReadingMode.everyday;
    return LibraryScaffold(
      title: 'A case, step by step',
      selected: 0,
      showScope: false,
      body: ReadingWidth(
        child: ListView(padding: const EdgeInsets.fromLTRB(20, 20, 20, 32), children: [
          Text(about?.say ?? 'How a case goes', style: text.headlineSmall),
          if (about != null) ...[const SizedBox(height: 6), Text(about.line, style: text.bodyMedium)],
          const SizedBox(height: 16),
          const LimitArea(),
          const SizedBox(height: 18),
          if (area.isEmpty)
            const Notice('Choose where the case is. Some areas have changed these steps for themselves.', icon: Icons.place_outlined)
          else
            ...ref.watch(courseProvider((key: widget.course, area: area))).when(
                  loading: () => const [LoadingStructure()],
                  error: (e, _) => [LoadFailure(e, onRetry: () => ref.invalidate(courseProvider))],
                  data: (c) => _course(context, c, words),
                ),
        ]),
      ),
    );
  }

  List<Widget> _course(BuildContext context, Course c, bool words) {
    final text = Theme.of(context).textTheme;
    if (c.why != null) return [Notice(c.why!, icon: Icons.help_outline)];
    final parts = c.inCourt(_court);
    return [
      if (c.twoCourts) ...[
        Text('Which court tries it?', style: text.titleSmall),
        const SizedBox(height: 8),
        SegmentedButton<String>(
          showSelectedIcon: false,
          segments: const [
            ButtonSegment(value: 'session', label: Text('Court of Session')),
            ButtonSegment(value: 'magistrate', label: Text('Magistrate')),
          ],
          selected: {_court},
          onSelectionChanged: (s) => setState(() => _court = s.first),
        ),
        const SizedBox(height: 8),
        Text('The gravest offences go to the Court of Session, the others to a Magistrate.', style: text.bodySmall),
        const SizedBox(height: 10),
      ],
      SwitchListTile(
        contentPadding: EdgeInsets.zero,
        title: const Text('Show the law\'s own words'),
        value: words,
        onChanged: (v) => setState(() => _words = v),
      ),
      for (final (i, p) in parts.indexed) _Part(i + 1, p, words: words, last: i == parts.length - 1, key: ValueKey('${p.say}$_court$words')),
      const SizedBox(height: 14),
      for (final n in [...c.notes, c.note])
        Padding(padding: const EdgeInsets.only(bottom: 8), child: Text(n, style: text.bodySmall?.copyWith(height: 1.5))),
    ];
  }
}

/// One part of the course on the line that joins it to the next.
class _Part extends StatelessWidget {
  final int number;
  final CoursePart part;
  final bool words, last;
  const _Part(this.number, this.part, {super.key, required this.words, required this.last});
  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context), brass = theme.colorScheme.secondary;
    return Stack(children: [
      if (!last) Positioned(left: 14, top: 34, bottom: 0, child: Container(width: 2, color: brass.withValues(alpha: .35))),
      Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
        ExcludeSemantics(
          child: Container(
            width: 30,
            height: 30,
            margin: const EdgeInsets.only(top: 2),
            alignment: Alignment.center,
            decoration: BoxDecoration(shape: BoxShape.circle, border: Border.all(color: brass, width: 1.6)),
            child: Text('$number', textScaler: TextScaler.noScaling, style: const TextStyle(fontSize: 13.5, fontWeight: FontWeight.w700)),
          ),
        ),
        const SizedBox(width: 12),
        Expanded(
          child: Padding(
            padding: const EdgeInsets.only(bottom: 18),
            child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
              Padding(
                padding: const EdgeInsets.only(top: 3, bottom: 4),
                child: Semantics(header: true, child: Text(part.say, style: theme.textTheme.titleLarge)),
              ),
              for (final s in part.steps) _Stage(s, open: words),
              if (part.where != null)
                GoLine(icon: Icons.account_balance_outlined, text: part.where == 'fir' ? 'If the police will not register it' : 'Where to ask for it', onTap: () => context.push('/where/${part.where}')),
              if (part.fee != null) GoLine(icon: Icons.payments_outlined, text: 'What it costs to file', onTap: () => context.push('/fees?kind=${part.fee}')),
              if (part.limit != null) GoLine(icon: Icons.event_outlined, text: 'How long there is to appeal', onTap: () => context.push('/limits/cases?about=${part.limit}')),
              if (part.courtroom) GoLine(icon: Icons.theater_comedy_outlined, text: 'See a trial in Nomosphere', onTap: () => context.go('/simulation')),
            ]),
          ),
        ),
      ]),
    ]);
  }
}

class _Stage extends StatefulWidget {
  final CourseStage stage;
  final bool open;
  const _Stage(this.stage, {required this.open});
  @override
  State<_Stage> createState() => _StageState();
}

class _StageState extends State<_Stage> {
  late bool _open = widget.open;
  @override
  Widget build(BuildContext context) {
    final s = widget.stage;
    return Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
      Semantics(
        button: true,
        expanded: _open,
        child: InkWell(
          borderRadius: BorderRadius.circular(8),
          onTap: () => setState(() => _open = !_open),
          child: ConstrainedBox(
            constraints: const BoxConstraints(minHeight: 48),
            child: Padding(
              padding: const EdgeInsets.symmetric(vertical: 8),
              child: Row(children: [
                Expanded(child: Text(s.say, style: const TextStyle(fontSize: 15.5, height: 1.4, fontWeight: FontWeight.w500))),
                const SizedBox(width: 8),
                Icon(_open ? Icons.expand_less : Icons.expand_more, size: 20, color: Theme.of(context).colorScheme.onSurface.withValues(alpha: .6)),
              ]),
            ),
          ),
        ),
      ),
      if (_open) Padding(padding: const EdgeInsets.only(bottom: 8), child: LawWords(s.quote, s.law)),
    ]);
  }
}
