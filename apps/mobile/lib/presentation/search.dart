import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import '../contracts/library_models.g.dart';
import '../design/components.dart';
import '../state/library_state.dart';

/// Search from the header (D-334). One question, three answers shown apart:
///  * Laws: the combined search (BM25, the dense space and the citation path, fused and reranked by L3), most
///    relevant first. Discovery, not an answer.
///  * Judgments: precedent search over the courts' paragraphs.
///  * A written answer, on request: the gate, then the writer (Qwen4), then the checks. Every claim carries the
///    records' citations; an abstention is shown as one, with the nearest provisions apart from any answer.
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
  bool _searching = false;
  Map<String, dynamic>? _answer;
  String? _answerError;
  bool _answering = false;

  @override
  void initState() {
    super.initState();
    if (widget.initial.trim().length >= 2) WidgetsBinding.instance.addPostFrameCallback((_) => _search());
  }

  @override
  void dispose() {
    _q.dispose();
    super.dispose();
  }

  Future<void> _search() async {
    final q = _q.text.trim();
    if (q.length < 2) return;
    FocusScope.of(context).unfocus();
    final repo = ref.read(repositoryProvider);
    final day = ref.read(asOfProvider);
    final territory = ref.read(territoryProvider);
    setState(() {
      _asked = q;
      _searching = true;
      _laws = null;
      _judgments = null;
      _lawError = _judgmentError = null;
      _answer = null;
      _answerError = null;
    });
    Future<void> laws() async {
      try {
        _laws = await repo.lawSearch(q, day, territory: territory);
      } on LibraryFailure catch (e) {
        _lawError = e.message;
      }
    }

    Future<void> judgments() async {
      try {
        _judgments = await repo.precedentSearch(q, day);
      } on LibraryFailure catch (e) {
        _judgmentError = e.message;
      }
    }

    await Future.wait([laws(), judgments()]);
    if (mounted) setState(() => _searching = false);
  }

  Future<void> _ask() async {
    final repo = ref.read(repositoryProvider);
    final level = switch (ref.read(readingModeProvider)) {
      ReadingMode.everyday => 'citizen',
      ReadingMode.student => 'student',
      ReadingMode.lawyer => 'lawyer',
      ReadingMode.judge => 'judge',
    };
    setState(() {
      _answering = true;
      _answer = null;
      _answerError = null;
    });
    try {
      final a = await repo.answer(_asked, ref.read(asOfProvider), territory: ref.read(territoryProvider), readingLevel: level);
      if (mounted) setState(() => _answer = a);
    } on LibraryFailure catch (e) {
      if (mounted) setState(() => _answerError = e.message);
    } finally {
      if (mounted) setState(() => _answering = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return LibraryScaffold(
      title: 'Search',
      selected: 1,
      body: ListView(
        padding: const EdgeInsets.fromLTRB(24, 16, 24, 120),
        children: [
          TextField(
            controller: _q,
            autofocus: widget.initial.isEmpty,
            textInputAction: TextInputAction.search,
            onSubmitted: (_) => _search(),
            decoration: InputDecoration(
              hintText: 'A question, a law, or a citation: "punishment for theft", "s.302 PPC"',
              prefixIcon: const Icon(Icons.search),
              suffixIcon: IconButton(tooltip: 'Search', onPressed: _search, icon: const Icon(Icons.arrow_forward)),
              border: OutlineInputBorder(borderRadius: BorderRadius.circular(14)),
            ),
          ),
          const SizedBox(height: 8),
          Text('Results come from the combined search: words (BM25), meaning (embeddings) and citations, ranked together.',
              style: theme.textTheme.bodySmall),
          if (_searching) const Padding(padding: EdgeInsets.all(32), child: Center(child: CircularProgressIndicator())),
          if (_asked.isNotEmpty && !_searching) ...[
            const SizedBox(height: 20),
            _AskCard(answering: _answering, answer: _answer, error: _answerError, onAsk: _ask),
            const SizedBox(height: 28),
            _heading(context, 'Laws', _laws == null ? null : '${_laws!.results.length} most relevant'),
            if (_lawError != null) Notice(_lawError!, icon: Icons.cloud_off_outlined),
            if (_laws != null) ..._lawResults(context, _laws!),
            const SizedBox(height: 28),
            _heading(context, 'Judgments', _judgments == null ? null : '${_judgments!.hits.length} found'),
            if (_judgmentError != null) Notice(_judgmentError!, icon: Icons.cloud_off_outlined),
            if (_judgments != null) ..._judgmentResults(context, _judgments!),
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
        Notice(p.scope_findings.isNotEmpty ? p.scope_findings.first.reason : 'No provision held matches this.',
            icon: Icons.search_off),
        if (p.refer_to == 'precedent') const Padding(padding: EdgeInsets.only(top: 8), child: Text('See the judgments below.')),
      ];
    }
    return [
      if (p.mode.degraded != null)
        Padding(padding: const EdgeInsets.only(bottom: 8), child: Text('Search mode: ${p.mode.degraded}', style: Theme.of(context).textTheme.bodySmall)),
      for (final h in p.results)
        Padding(
          padding: const EdgeInsets.only(bottom: 12),
          child: PaperCard(
            onTap: () => context.push('/provision/${h.provision_id}'),
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Text('${h.rank}. ${h.citation}', style: const TextStyle(fontWeight: FontWeight.w700)),
              if (h.heading != null) Padding(padding: const EdgeInsets.only(top: 4), child: Text(h.heading!)),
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
            onTap: () => context.push('/judgment/${h.judgment_id}'),
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Text(h.citation, style: const TextStyle(fontWeight: FontWeight.w700)),
              if (h.decided_on != null) Text('Decided ${h.decided_on}', style: Theme.of(context).textTheme.bodySmall),
              const SizedBox(height: 8),
              Text(h.text, maxLines: 4, overflow: TextOverflow.ellipsis, style: const TextStyle(fontSize: 13, height: 1.5)),
            ]),
          ),
        ),
      Text(p.coverage_note, style: Theme.of(context).textTheme.bodySmall),
    ];
  }
}

/// The written answer, kept apart from the search results. Abstention, an incomplete answer and a failed reply are
/// outcomes with their own words, never shown as errors (docs/13).
class _AskCard extends StatelessWidget {
  final bool answering;
  final Map<String, dynamic>? answer;
  final String? error;
  final VoidCallback onAsk;
  const _AskCard({required this.answering, required this.answer, required this.error, required this.onAsk});

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final a = answer;
    return Container(
      padding: const EdgeInsets.all(20),
      decoration: BoxDecoration(color: solidTint(context, .10), borderRadius: BorderRadius.circular(20)),
      child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Text('A WRITTEN ANSWER', style: theme.textTheme.labelSmall?.copyWith(letterSpacing: 1.4, fontWeight: FontWeight.w700)),
        const SizedBox(height: 8),
        if (a == null && !answering && error == null) ...[
          const Text('The writer reads the provisions that pass the check and states what the law provides, '
              'each sentence with its source. It never answers from memory.'),
          const SizedBox(height: 12),
          FilledButton.icon(onPressed: onAsk, icon: const Icon(Icons.auto_awesome_outlined), label: const Text('Write an answer')),
        ],
        if (answering) const Row(children: [
          SizedBox(width: 18, height: 18, child: CircularProgressIndicator(strokeWidth: 2)),
          SizedBox(width: 12),
          Expanded(child: Text('Finding the law, then writing and checking the answer. This can take a minute or two.')),
        ]),
        if (error != null) ...[Notice(error!, icon: Icons.cloud_off_outlined), TextButton(onPressed: onAsk, child: const Text('Try again'))],
        if (a != null) ..._outcome(context, a),
      ]),
    );
  }

  List<Widget> _outcome(BuildContext context, Map<String, dynamic> a) {
    switch (a['outcome']) {
      case 'answer':
        final citations = (a['citations'] as Map).cast<String, dynamic>();
        return [
          for (final b in (a['blocks'] as List))
            for (final c in ((b as Map)['claims'] as List))
              Padding(
                padding: const EdgeInsets.only(bottom: 10),
                child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                  Text('${(c as Map)['text']}',
                      style: TextStyle(fontSize: 15, height: 1.5, fontWeight: b['kind'] == 'short_answer' ? FontWeight.w700 : FontWeight.w400)),
                  // a citation is never cut: the chip wraps, so the section number always shows (INV-1, docs/13)
                  Wrap(spacing: 6, runSpacing: 6, children: [
                    for (final h in (c['citations'] as List))
                      if (citations[h] != null)
                        OutlinedButton(
                          style: OutlinedButton.styleFrom(
                            padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
                            shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(10)),
                          ),
                          onPressed: () {
                            final cit = citations[h] as Map;
                            if (cit['kind'] == 'provision' && cit['key'] != null) context.push('/provision/${cit['key']}');
                            if (cit['kind'] == 'judgment_paragraph' && cit['judgment_id'] != null) context.push('/judgment/${cit['judgment_id']}');
                          },
                          child: Text('${(citations[h] as Map)['label']}', softWrap: true, style: const TextStyle(fontSize: 12)),
                        ),
                  ]),
                ]),
              ),
          if ((a['missing_facts'] as List).isNotEmpty) ...[
            const SizedBox(height: 6),
            const Text('What the answer depends on:', style: TextStyle(fontWeight: FontWeight.w700)),
            for (final f in (a['missing_facts'] as List)) Text('• ${(f as Map)['question']}'),
          ],
          const SizedBox(height: 10),
          Text('Legal information, not legal advice. Check the sources; for your own matter, consult an advocate.',
              style: Theme.of(context).textTheme.bodySmall),
        ];
      case 'abstained':
        return [
          Notice('${a['reason']}', icon: Icons.help_outline),
          for (final s in (a['suggestions'] as List)) Text('• $s'),
          if ((a['nearest'] as List).isNotEmpty) ...[
            const SizedBox(height: 10),
            const Text('Nearest provisions (not an answer):', style: TextStyle(fontWeight: FontWeight.w700)),
            for (final n in (a['nearest'] as List))
              TextButton(onPressed: () => context.push('/provision/${(n as Map)['unit_id']}'), child: Text('${n['citation']}')),
          ],
        ];
      default:
        return [Notice('${a['note'] ?? 'No answer could be shown.'}', icon: Icons.info_outline)];
    }
  }
}
