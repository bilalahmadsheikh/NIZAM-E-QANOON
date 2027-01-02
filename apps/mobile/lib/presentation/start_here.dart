import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:url_launcher/url_launcher.dart';
import '../design/components.dart';
import '../domain/starting_points.dart';
import '../state/documents_state.dart';
import '../state/library_state.dart';

/// The home page's first choice after the question box (D-465): who is reading, and what brought them.
const _icons = <String, IconData>{
  'family': Icons.family_restroom_outlined, 'house': Icons.holiday_village_outlined, 'police': Icons.local_police_outlined,
  'work': Icons.work_outline, 'home': Icons.home_outlined, 'online': Icons.phonelink_lock_outlined, 'shield': Icons.shield_outlined,
  'money': Icons.payments_outlined, 'offices': Icons.account_balance_outlined, 'cart': Icons.shopping_cart_outlined,
  'book': Icons.menu_book_outlined, 'gavel': Icons.gavel_outlined, 'steps': Icons.format_list_numbered, 'search': Icons.manage_search,
  'balance': Icons.balance_outlined, 'paper': Icons.description_outlined,
};

IconData startingIcon(String name) => _icons[name] ?? Icons.arrow_forward;

class StartHere extends ConsumerWidget {
  const StartHere({super.key});
  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final mode = ref.watch(readingModeProvider);
    final theme = Theme.of(context);
    return Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
      Semantics(header: true, child: Text(startingHeading(mode), style: theme.textTheme.titleLarge)),
      const SizedBox(height: 10),
      // the same choice as the reading mode: what an answer is written like, and where each reader starts
      ReaderChips(mode, ref.read(readingModeProvider.notifier).choose),
      const SizedBox(height: 12),
      LayoutBuilder(builder: (context, box) {
        // large text or a narrow phone gets one column, so no title is cut
        final roomy = box.maxWidth >= 330 * MediaQuery.textScalerOf(context).scale(1);
        final columns = box.maxWidth >= 760 ? 3 : (roomy ? 2 : 1);
        final width = (box.maxWidth - 10 * (columns - 1)) / columns;
        return Wrap(spacing: 10, runSpacing: 10, children: [
          for (final s in startingPoints(mode)) SizedBox(width: width, child: _StartTile(s, row: columns == 1)),
        ]);
      }),
    ]);
  }
}

/// The four readers in one row on a phone; large text wraps them.
class ReaderChips extends StatelessWidget {
  final ReadingMode mode;
  final ValueChanged<ReadingMode> onChoose;
  const ReaderChips(this.mode, this.onChoose, {super.key});
  @override
  Widget build(BuildContext context) => Wrap(spacing: 8, runSpacing: 4, children: [
        for (final m in ReadingMode.values)
          ChoiceChip(
            key: Key('reader-${m.name}'),
            label: Text(m.label),
            labelPadding: const EdgeInsets.symmetric(horizontal: 4),
            showCheckmark: false,      // the filled chip is the mark; a tick would push the fourth reader to a second row
            tooltip: m.askingAs,
            selected: m == mode,
            onSelected: (_) => onChoose(m),
          ),
      ]);
}

class _StartTile extends StatelessWidget {
  final StartingPoint point;
  final bool row;
  const _StartTile(this.point, {required this.row});
  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    final icon = Icon(startingIcon(point.icon), color: scheme.secondary, size: 24);
    final words = Column(crossAxisAlignment: CrossAxisAlignment.start, mainAxisSize: MainAxisSize.min, children: [
      Text(point.title, style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 14.5, height: 1.25)),
      const SizedBox(height: 3),
      Text(point.line, style: TextStyle(fontSize: 12.5, height: 1.35, color: scheme.onSurface.withValues(alpha: .75))),
    ]);
    return Semantics(
      button: true,
      child: Material(
        color: scheme.surface,
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(16), side: BorderSide(color: scheme.outline)),
        clipBehavior: Clip.antiAlias,
        child: InkWell(
          onTap: () => context.push('/start/${point.id}'),
          child: Container(
            constraints: BoxConstraints(minHeight: row ? 64 : 124),
            padding: const EdgeInsets.all(14),
            child: row
                ? Row(children: [icon, const SizedBox(width: 14), Expanded(child: words)])
                : Column(crossAxisAlignment: CrossAxisAlignment.start, children: [icon, const SizedBox(height: 10), words]),
          ),
        ),
      ),
    );
  }
}

/// One starting point: what to ask, what to prepare, what to read, and who can be called.
class StartingPointScreen extends ConsumerWidget {
  final String id;
  const StartingPointScreen({super.key, required this.id});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final point = startingPoint(id);
    // a paper still waiting for a person's approval is not served: no button for what would not open. Until the list is
    // here, or when it cannot be had, every button shows, and the paper's own page says what is wrong.
    final served = ref.watch(documentSearchProvider((category: '', q: ''))).valueOrNull?.map((d) => d.id).toSet();
    final papers = [for (final e in (point?.papers ?? const <String, String>{}).entries) if (served == null || served.contains(e.key)) e];
    final theme = Theme.of(context);
    Widget heading(String text) => Padding(
          padding: const EdgeInsets.only(top: 26, bottom: 10),
          child: Semantics(header: true, child: Text(text, style: theme.textTheme.titleMedium)),
        );
    return LibraryScaffold(
      title: point?.title ?? 'Start here',
      selected: 0,
      showScope: false,
      body: ReadingWidth(
        child: ListView(padding: const EdgeInsets.fromLTRB(20, 20, 20, 32), children: [
          if (point == null)
            const Notice('This page is not in this version of the app. Ask your question on the home page.')
          else ...[
            Text(point.title, style: theme.textTheme.headlineSmall),
            const SizedBox(height: 4),
            Text(point.line, style: theme.textTheme.bodyMedium),
            if (point.help.contains(emergencyLine)) ...[const SizedBox(height: 18), const HelpLineTile(emergencyLine)],
            heading('Ask'),
            for (final q in point.questions)
              GoLine(icon: Icons.forum_outlined, text: q, onTap: () => context.push('/chat?q=${Uri.encodeQueryComponent(q)}')),
            GoLine(icon: Icons.edit_outlined, text: 'Ask in your own words', onTap: () => context.push('/chat')),
            if (papers.isNotEmpty) ...[
              heading('Prepare a paper'),
              for (final e in papers)
                GoLine(icon: Icons.description_outlined, text: e.value, onTap: () => context.push('/documents/${e.key}')),
            ],
            if (point.limit != null || point.where != null) ...[
              heading('Before filing'),
              if (point.where != null)
                GoLine(icon: Icons.account_balance_outlined, text: 'Which court or office', onTap: () => context.push(point.where!.isEmpty ? '/where' : '/where/${point.where}')),
              if (point.limit != null) ...[
                GoLine(
                    icon: Icons.event_outlined,
                    text: 'Find the last day to file',
                    onTap: () => context.push(point.limit!.isEmpty ? '/limits' : '/limits/cases?about=${point.limit}')),
                GoLine(icon: Icons.payments_outlined, text: 'What it costs to file', onTap: () => context.push('/fees')),
              ],
            ],
            if (point.course != null) ...[
              heading('How it goes'),
              GoLine(
                  icon: Icons.route_outlined,
                  text: point.course == 'criminal' ? 'A criminal case from start to end' : 'A civil case from start to end',
                  onTap: () => context.push('/course/${point.course}')),
            ],
            if (point.judgments.isNotEmpty) ...[
              heading('Look for judgments'),
              for (final q in point.judgments)
                GoLine(icon: Icons.gavel_outlined, text: q, onTap: () => context.push('/judgments?q=${Uri.encodeQueryComponent(q)}')),
            ],
            heading('Read the law itself'),
            for (final e in point.laws.entries)
              GoLine(icon: Icons.menu_book_outlined, text: e.key, onTap: () => context.push('/library?q=${Uri.encodeQueryComponent(e.value)}')),
            if (point.courtroom) ...[
              heading('Practise it'),
              GoLine(icon: Icons.theater_comedy_outlined, text: 'A hearing in Nomosphere', onTap: () => context.go('/simulation')),
            ],
            if (point.help.isNotEmpty) ...[
              heading('Who can be called'),
              for (final h in point.help.where((h) => h != emergencyLine)) HelpLineTile(h),
              const SizedBox(height: 6),
              Text('Numbers checked on ${HelpLine.checkedOn} with the pages named. They can change.', style: theme.textTheme.bodySmall),
            ],
          ],
        ]),
      ),
    );
  }
}

class GoLine extends StatelessWidget {
  final IconData? icon;
  final String text;
  final String? urdu;
  final VoidCallback onTap;
  const GoLine({super.key, this.icon, required this.text, this.urdu, required this.onTap});
  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    return Padding(
      padding: const EdgeInsets.only(bottom: 8),
      child: Material(
        color: scheme.surface,
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(14), side: BorderSide(color: scheme.outline)),
        clipBehavior: Clip.antiAlias,
        child: InkWell(
          onTap: onTap,
          child: ConstrainedBox(
            constraints: const BoxConstraints(minHeight: 52),
            child: Padding(
              padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 12),
              child: Row(children: [
                if (icon != null) ...[Icon(icon, size: 20, color: scheme.secondary), const SizedBox(width: 12)],
                Expanded(
                  child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
                    Text(text, style: const TextStyle(fontSize: 15, height: 1.35)),
                    if (urdu != null)
                      Text(urdu!,
                          textDirection: TextDirection.rtl,
                          textAlign: TextAlign.right,
                          style: TextStyle(fontFamily: 'Noto Nastaliq Urdu', fontSize: 14, height: 2, color: scheme.onSurface.withValues(alpha: .75))),
                  ]),
                ),
                const SizedBox(width: 6),
                const Icon(Icons.chevron_right, size: 20),
              ]),
            ),
          ),
        ),
      ),
    );
  }
}

class HelpLineTile extends StatelessWidget {
  final HelpLine line;
  const HelpLineTile(this.line, {super.key});

  Future<void> _open(BuildContext context, Uri uri, String failed) async {
    var opened = false;
    try {
      opened = await launchUrl(uri, mode: LaunchMode.externalApplication);
    } catch (_) {}
    if (!opened && context.mounted) ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(failed)));
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Padding(
      padding: const EdgeInsets.only(bottom: 10),
      child: Container(
        padding: const EdgeInsets.fromLTRB(14, 12, 8, 8),
        decoration: BoxDecoration(color: solidTint(context, .08), borderRadius: BorderRadius.circular(14)),
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Text(line.name, style: const TextStyle(fontWeight: FontWeight.w700)),
          const SizedBox(height: 2),
          Text(line.says, style: theme.textTheme.bodySmall),
          Wrap(crossAxisAlignment: WrapCrossAlignment.center, children: [
            TextButton.icon(
              onPressed: () => _open(context, Uri(scheme: 'tel', path: line.number.replaceAll('-', '')), 'This device cannot make a call. The number is ${line.number}.'),
              icon: const Icon(Icons.call_outlined, size: 18),
              label: Text('Call ${line.number}'),
            ),
            TextButton(
              onPressed: () => _open(context, Uri.parse(line.source), 'The page could not be opened.'),
              child: const Text('Where this comes from'),
            ),
          ]),
        ]),
      ),
    );
  }
}
