import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import '../contracts/library_models.g.dart' as law;
import '../design/components.dart';
import '../design/search_box.dart';
import '../design/status_banner.dart';
import '../domain/dates.dart';
import '../domain/law_status.dart';
import '../domain/law_units.dart';
import '../state/library_state.dart';
import 'precedent.dart';
import 'sections.dart';
export '../domain/law_units.dart';

/// An instrument's standing from its serving record; an as-made text with none falls back to its stored status.
StatusWording instrumentWording(law.Instrument item) => item.currency != null
    ? lawStatusWording(currency: item.currency, reason: item.currency_reason)
    : lawStatusWording(
        currency: item.status == 'repealed' ? 'not_current' : null,
        reason: null,
      );

class ChildrenList extends ConsumerWidget {
  final String instrument;
  final String? parent;
  /// The law's stored kind, which names its units ('Article' in a constitution; domain/law_units.dart).
  final String instrumentKind;
  const ChildrenList({super.key, required this.instrument, this.parent, this.instrumentKind = ''});
  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final query = (instrument: instrument, parent: parent);
    return ref
        .watch(childrenProvider(query))
        .when(
          loading: () => const SliverToBoxAdapter(child: LoadingStructure()),
          error:
              (e, s) => SliverToBoxAdapter(
                child: LoadFailure(
                  e,
                  onRetry: () => ref.invalidate(childrenProvider(query)),
                ),
              ),
          data:
              (page) => SliverMainAxisGroup(
                slivers: [
                  if (page.items.isEmpty)
                    const SliverToBoxAdapter(
                      child: Notice('No child units are held for this node.'),
                    ),
                  SliverList.builder(
                    itemCount: page.items.length,
                    itemBuilder: (context, index) {
                      final node = page.items[index];
                      return Padding(
                        key: ValueKey('node/${node.id}'),
                        padding: const EdgeInsets.only(bottom: 12),
                        child: PaperCard(
                          onTap: () => context.push('/provision/${node.id}'),
                          child: Row(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              SizedBox(
                                width: 54,
                                // a long label ('XVIIA') shrinks to fit rather than wrap; an unnumbered unit
                                // whose label only repeats its kind ('Preamble') leaves the number slot empty,
                                // since the eyebrow beside it already names the kind
                                child: FittedBox(
                                  fit: BoxFit.scaleDown,
                                  alignment: Alignment.centerLeft,
                                  child: Text(
                                    (node.label ?? '').toLowerCase() ==
                                            node.kind.toLowerCase()
                                        ? ''
                                        : (node.label ?? '—'),
                                    maxLines: 1,
                                    style: TextStyle(
                                      fontFamily: 'Spectral',
                                      fontSize: 23,
                                      color: Theme.of(context)
                                          .colorScheme
                                          .secondary,
                                    ),
                                  ),
                                ),
                              ),
                              const SizedBox(width: 12),
                              Expanded(
                                child: Column(
                                  crossAxisAlignment: CrossAxisAlignment.start,
                                  children: [
                                    Text(
                                      unitNoun(instrumentKind, node.kind).toUpperCase(),
                                      style: const TextStyle(
                                        fontSize: 10,
                                        letterSpacing: 1.3,
                                      ),
                                    ),
                                    const SizedBox(height: 6),
                                    // the printed heading, else the division's printed title line (caption, D-070),
                                    // else the unit named by its kind -- never an empty card
                                    Text(
                                      node.heading ??
                                          node.marginal_note ??
                                          (node.caption == null ? null : captionCase(node.caption!)) ??
                                          (node.kind == 'preamble'
                                              ? 'The Preamble'
                                              : divisionTitle(instrumentKind, node.kind, node.label, null)),
                                      style: const TextStyle(
                                        fontSize: 16,
                                        height: 1.4,
                                      ),
                                    ),
                                    if (node.has_children)
                                      const Padding(
                                        padding: EdgeInsets.only(top: 8),
                                        child: Text(
                                          'Contains further units',
                                          style: TextStyle(fontSize: 12),
                                        ),
                                      ),
                                  ],
                                ),
                              ),
                              const SizedBox(width: 8),
                              const Icon(Icons.chevron_right),
                            ],
                          ),
                        ),
                      );
                    },
                  ),
                  SliverToBoxAdapter(
                    child: MoreButton(
                      page,
                      refresh: () => ref.invalidate(childrenProvider(query)),
                      load:
                          () =>
                              ref.read(childrenProvider(query).notifier).more(),
                    ),
                  ),
                ],
              ),
        );
  }
}

/// A law's page: its standing, then every served section (lazy, paged ahead of the scroll) -- or, switched, its
/// printed structure (Parts, Chapters) to walk down level by level.
class InstrumentScreen extends ConsumerStatefulWidget {
  final String id;
  /// what to find in it at once: the rest of a subject's matching sections, from the Library (D-468)
  final String find;
  const InstrumentScreen({super.key, required this.id, this.find = ''});
  @override
  ConsumerState<InstrumentScreen> createState() => _InstrumentScreenState();
}

class _InstrumentScreenState extends ConsumerState<InstrumentScreen> {
  bool structure = false;
  late String find = widget.find.trim();
  late final words = TextEditingController(text: find);
  String get id => widget.id;

  @override
  void dispose() {
    words.dispose();
    super.dispose();
  }

  void _find(String q) {
    words.text = q.trim();
    FocusScope.of(context).unfocus();
    setState(() => find = q.trim());
  }

  @override
  Widget build(BuildContext context) => LibraryScaffold(
    title: 'Law',
    body: ReadingWidth(
      child: CustomScrollView(
        // build rows well ahead of the viewport so a fast fling meets laid-out rows, not blank space
        cacheExtent: 1600,
        slivers: [
          SliverPadding(
            padding: const EdgeInsets.fromLTRB(20, 20, 20, 16),
            sliver: SliverToBoxAdapter(
              child: ref
                  .watch(instrumentProvider(id))
                  .when(
                    loading: () => const LoadingStructure(),
                    error:
                        (e, s) => LoadFailure(
                          e,
                          onRetry: () => ref.invalidate(instrumentProvider(id)),
                        ),
                    data: (result) => _head(context, result.item, result.as_of),
                  ),
            ),
          ),
          if (ref.watch(instrumentProvider(id)).valueOrNull case final result?)
            SliverPadding(
              padding: const EdgeInsets.fromLTRB(20, 0, 20, 120),
              sliver: structure && find.isEmpty
                  ? ChildrenList(instrument: result.item.id, instrumentKind: result.item.kind)
                  : SectionList(instrument: result.item.id, instrumentKind: result.item.kind, find: find),
            ),
        ],
      ),
    ),
  );

  /// What the law is and where it stands, then the way in: a find box and the list. The decisions that cite it are one line, so
  /// the law itself starts on the first screen (D-468).
  Widget _head(BuildContext context, law.Instrument item, String asOf) {
    final head = ref.watch(sectionsHeadProvider((law: id, find: find)));
    final constitution = item.kind == 'constitution';
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Eyebrow('${jurisdictionName(item.jurisdiction)} · ${item.kind}'),
        const SizedBox(height: 10),
        Text(item.title ?? 'Untitled source record', style: Theme.of(context).textTheme.headlineMedium),
        const SizedBox(height: 16),
        StatusBanner(instrumentWording(item), compact: true),
        const SizedBox(height: 8),
        CitedByLine(id: item.id),
        const SizedBox(height: 8),
        SearchBox(
          controller: words,
          hint: constitution ? 'Article number, or words' : 'Section number, or words',
          asked: find,
          onSearch: _find,
        ),
        const SizedBox(height: 16),
        Semantics(
          liveRegion: true,
          child: Text(
            switch (head?.total) {
              null => find.isEmpty ? captionCase(unitsNoun(item.kind, 2).toUpperCase()) : 'Looking for “$find”',
              final n when find.isNotEmpty => foundHeading(find, item.kind, n, head!.items.firstOrNull?.label),
              final n => '$n ${unitsNoun(item.kind, n)}, as on ${humanDate(asOf)}',
            },
            style: Theme.of(context).textTheme.titleLarge,
          ),
        ),
        if (find.isEmpty) ...[
          const SizedBox(height: 12),
          // two short words side by side: past this size they break mid-word on a phone
          MediaQuery.withClampedTextScaling(maxScaleFactor: 1.4, child: SegmentedButton<bool>(
            segments: [
              ButtonSegment(
                  value: false,
                  icon: const Icon(Icons.view_agenda_outlined),
                  label: Text('All ${unitsNoun(item.kind, 2)}')),
              const ButtonSegment(value: true, icon: Icon(Icons.account_tree_outlined), label: Text('By part')),
            ],
            selected: {structure},
            onSelectionChanged: (s) => setState(() => structure = s.first),
          )),
        ],
      ],
    );
  }
}
