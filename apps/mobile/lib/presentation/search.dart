import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import '../contracts/library_models.g.dart';
import '../design/components.dart';
import '../design/search_box.dart';
import '../domain/starting_points.dart' show examplesFor;
import '../state/library_state.dart';
import 'answer_view.dart';

/// Search from the header (D-334). The same words looked for in two places, shown apart as each comes back:
///  * Laws: the combined search (BM25, the dense space and the citation path, fused and reranked by L3), most
///    relevant first. Discovery, not an answer.
///  * Judgments: precedent search over the courts' paragraphs.
/// An answer in words is Ask Nizam's, which shows its steps, can be stopped and keeps the conversation: one tap away, with the
/// words already typed (D-468; the page once wrote a second, lesser answer of its own).
class SearchScreen extends ConsumerStatefulWidget {
  final String initial;
  const SearchScreen({super.key, this.initial = ''});
  @override
  ConsumerState<SearchScreen> createState() => _SearchScreenState();
}

class _SearchScreenState extends ConsumerState<SearchScreen> {
  late final TextEditingController _q = TextEditingController(text: widget.initial);
  String _asked = '';
  SearchPage? _laws;
  PrecedentSearchPage? _judgments;
  String? _lawError, _judgmentError;
  int _turn = 0;   // a search started later owns the page: an earlier one that comes back is dropped

  @override
  void initState() {
    super.initState();
    if (widget.initial.trim().length >= 2) WidgetsBinding.instance.addPostFrameCallback((_) => _search(widget.initial));
  }

  @override
  void dispose() {
    _q.dispose();
    super.dispose();
  }

  Future<void> _search(String words) async {
    final q = words.trim();
    _q.text = q;
    if (q.isEmpty) return setState(() => _asked = '');
    if (q.length < 2) return;
    FocusScope.of(context).unfocus();
    final repo = ref.read(repositoryProvider);
    final day = ref.read(asOfProvider);
    final territory = ref.read(territoryProvider);
    final turn = ++_turn;
    void show(VoidCallback change) {
      if (mounted && turn == _turn) setState(change);
    }
    setState(() {
      _asked = q;
      _laws = null;
      _judgments = null;
      _lawError = _judgmentError = null;
    });
    Future<void> laws() async {
      try {
        final found = await repo.lawSearch(q, day, territory: territory);
        show(() => _laws = found);
      } on LibraryFailure catch (e) {
        show(() => _lawError = e.message);
      }
    }

    Future<void> judgments() async {
      try {
        final found = await repo.precedentSearch(q, day);
        show(() => _judgments = found);
      } on LibraryFailure catch (e) {
        show(() => _judgmentError = e.message);
      }
    }

    await Future.wait([laws(), judgments()]);
  }

  @override
  Widget build(BuildContext context) {
    return LibraryScaffold(
      title: 'Search',
      selected: 1,
      body: ListView(
        padding: const EdgeInsets.fromLTRB(24, 16, 24, 120),
        children: [
          SearchBox(controller: _q, hint: 'Theft, rent, s. 302 PPC …', asked: _asked, onSearch: _search),
          const SizedBox(height: 10),
          const Text('Looks through the laws and the judgments together. The nearest are first, even when they share none of your words.',
              style: TextStyle(fontSize: 13, height: 1.45)),
          if (_asked.isEmpty) ...[
            const SizedBox(height: 16),
            TryRow([for (final q in examplesFor(ref.watch(readingModeProvider)).take(4)) q], _search),
          ],
          if (_asked.isNotEmpty) ...[
            const SizedBox(height: 20),
            _AskCard(_asked),
            const SizedBox(height: 28),
            _heading(context, 'Laws', _laws == null ? null : '${_laws!.results.length} most relevant'),
            if (_lawError != null) Notice(_lawError!, icon: Icons.cloud_off_outlined),
            if (_laws != null) ..._lawResults(context, _laws!),
            if (_laws == null && _lawError == null) const LoadingStructure(),
            const SizedBox(height: 28),
            _heading(context, 'Judgments', _judgments == null ? null : '${_judgments!.hits.length} found'),
            if (_judgmentError != null) Notice(_judgmentError!, icon: Icons.cloud_off_outlined),
            if (_judgments != null) ..._judgmentResults(context, _judgments!),
            if (_judgments == null && _judgmentError == null) const LoadingStructure(),
          ],
        ],
      ),
    );
  }

  Widget _heading(BuildContext context, String title, String? count) => Padding(
        padding: const EdgeInsets.only(bottom: 12),
        child: Row(children: [
          Text(title, style: Theme.of(context).textTheme.titleLarge),
          const Spacer(),
          if (count != null) Text(count, style: Theme.of(context).textTheme.bodySmall),
        ]),
      );

  List<Widget> _lawResults(BuildContext context, SearchPage p) {
    if (!p.mode.searched || p.results.isEmpty) {
      return [
        Notice(p.scope_findings.isNotEmpty ? p.scope_findings.first.reason : 'No law held matches this.',
            icon: Icons.search_off),
        if (p.refer_to == 'precedent') const Padding(padding: EdgeInsets.only(top: 8), child: Text('See the judgments below.')),
      ];
    }
    Map<String, dynamic> row(LawHit h) => {'heading': h.heading, 'citation': h.citation, 'jurisdiction': h.jurisdiction};
    final listed = [for (final h in p.results) row(h)];
    return [
      for (final h in p.results)
        Padding(
          padding: const EdgeInsets.only(bottom: 12),
          child: PaperCard(
            onTap: () => context.push('/provision/${h.provision_id}'),
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Text('${h.rank}. ${h.citation}', style: const TextStyle(fontWeight: FontWeight.w700)),
              if (h.heading != null) Padding(padding: const EdgeInsets.only(top: 4), child: Text(h.heading!)),
              if (copyPlace(row(h), listed) case final place?)
                Text(place, style: Theme.of(context).textTheme.bodySmall),
              const SizedBox(height: 8),
              Text(h.snippet, maxLines: 4, overflow: TextOverflow.ellipsis, style: const TextStyle(fontSize: 13, height: 1.5)),
            ]),
          ),
        ),
    ];
  }

  List<Widget> _judgmentResults(BuildContext context, PrecedentSearchPage p) {
    if (p.hits.isEmpty) return [Notice('No judgment held was found for this. ${p.coverage_note}', icon: Icons.search_off)];
    return [
      for (final h in p.hits.take(8))
        Padding(
          padding: const EdgeInsets.only(bottom: 12),
          child: PaperCard(
            onTap: () => context.push('/judgment/${h.judgment_id}?paragraph=${h.paragraph_id}'),
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Text(h.citation, style: const TextStyle(fontWeight: FontWeight.w700)),
              if (h.parties_display != null)
                Padding(padding: const EdgeInsets.only(top: 4), child: Text('\u2068${h.parties_display}\u2069')),
              const SizedBox(height: 8),
              Text(h.text, maxLines: 4, overflow: TextOverflow.ellipsis, style: const TextStyle(fontSize: 13, height: 1.5)),
            ]),
          ),
        ),
      Text(p.coverage_note, style: Theme.of(context).textTheme.bodySmall),
    ];
  }
}

/// The way from a search to an answer in words, apart from the results: a search passes no gate and answers nothing.
class _AskCard extends StatelessWidget {
  final String words;
  const _AskCard(this.words);

  @override
  Widget build(BuildContext context) => Container(
        padding: const EdgeInsets.fromLTRB(18, 14, 18, 14),
        decoration: BoxDecoration(color: solidTint(context, .10), borderRadius: BorderRadius.circular(20)),
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          const Text('Want it explained? Nizam reads the law and answers, with the source of every sentence.',
              style: TextStyle(height: 1.45)),
          const SizedBox(height: 10),
          FilledButton.icon(
            onPressed: () => context.push('/chat?q=${Uri.encodeQueryComponent(words)}'),
            icon: const Icon(Icons.forum_outlined),
            label: const Text('Ask Nizam this'),
          ),
        ]),
      );
}
