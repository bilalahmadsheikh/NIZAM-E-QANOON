import 'dart:async';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import '../contracts/library_models.g.dart';
import '../data/area_store.dart';
import '../design/components.dart';
import '../state/library_state.dart';
import 'answer_view.dart';

/// One question and what came back for it.
class ChatExchange {
  final String question;
  final String territory;
  SearchPage? found;                 // the combined search, shown within seconds while the answer is written
  Map<String, dynamic>? answer;      // POST /v1/answers: answer | abstained | incomplete | failed
  String? error;
  final DateTime asked = DateTime.now();
  ChatExchange(this.question, this.territory);
  bool get pending => answer == null && error == null;
}

/// The conversation is kept while the app is open (not stored: nothing a person asks is written to the device).
final chatProvider = StateProvider<List<ChatExchange>>((ref) => []);

/// null until the device's remembered area has been read; '' after that means all areas (or never chosen)
final areaChosenProvider = StateProvider<bool?>((ref) => null);

/// The main chat (D-336): ask in your own words; each question is answered on its own through the trust path
/// (retrieve -> gate -> the writer -> the checks, D-334). The sections the combined search found come first, in
/// seconds; the written answer follows with the records' citations, or the abstention in its own words.
class ChatScreen extends ConsumerStatefulWidget {
  final String initial;
  const ChatScreen({super.key, this.initial = ''});
  @override
  ConsumerState<ChatScreen> createState() => _ChatScreenState();
}

class _ChatScreenState extends ConsumerState<ChatScreen> {
  final _input = TextEditingController();
  final _scroll = ScrollController();
  Timer? _tick;

  static const _examples = [
    'Can my landlord evict me without notice?',
    'What is the punishment for theft?',
    'How is a khula obtained?',
    'What does section 302 PPC provide?',
  ];

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) async {
      if (ref.read(areaChosenProvider) == null) {
        final saved = await AreaStore.load();
        if (!mounted) return;
        if (saved != null) ref.read(territoryProvider.notifier).state = saved;
        ref.read(areaChosenProvider.notifier).state = saved != null;
      }
      if (widget.initial.trim().length >= 3) _send(widget.initial);
    });
  }

  void _setArea(String area) {
    ref.read(territoryProvider.notifier).state = area;
    ref.read(areaChosenProvider.notifier).state = true;
    AreaStore.save(area);
  }

  @override
  void dispose() {
    _tick?.cancel();
    _input.dispose();
    _scroll.dispose();
    super.dispose();
  }

  void _toEnd() => WidgetsBinding.instance.addPostFrameCallback((_) {
        if (_scroll.hasClients) {
          _scroll.animateTo(_scroll.position.maxScrollExtent,
              duration: const Duration(milliseconds: 250), curve: Curves.easeOut);
        }
      });

  Future<void> _send(String text, {String? territory}) async {
    final q = text.trim();
    if (q.length < 3 || ref.read(chatProvider).any((e) => e.pending)) return;
    _input.clear();
    FocusScope.of(context).unfocus();
    final String t = territory ?? ref.read<String>(territoryProvider);
    final ex = ChatExchange(q, t);
    ref.read(chatProvider.notifier).state = [...ref.read(chatProvider), ex];
    _tick ??= Timer.periodic(const Duration(seconds: 1), (_) {
      if (mounted) setState(() {});
    });
    _toEnd();
    final repo = ref.read(repositoryProvider);
    final day = ref.read(asOfProvider);
    final level = switch (ref.read(readingModeProvider)) {
      ReadingMode.everyday => 'citizen',
      ReadingMode.student => 'student',
      ReadingMode.lawyer => 'lawyer',
      ReadingMode.judge => 'judge',
    };
    // the two run together: the search comes back in seconds, the written answer in a minute or two
    unawaited(repo.lawSearch(q, day, territory: t, limit: 5).then((p) {
      ex.found = p;
      if (mounted) setState(() {});
      _toEnd();
    }).catchError((Object _) {}));
    try {
      ex.answer = await repo.answer(q, day, territory: t, readingLevel: level);
    } on LibraryFailure catch (e) {
      ex.error = e.message;
    }
    if (!mounted) return;
    if (!ref.read(chatProvider).any((e) => e.pending)) {
      _tick?.cancel();
      _tick = null;
    }
    setState(() {});
    _toEnd();
  }

  @override
  Widget build(BuildContext context) {
    final chat = ref.watch(chatProvider);
    final busy = chat.any((e) => e.pending);
    return LibraryScaffold(
      title: 'Ask',
      selected: 0,
      body: Column(children: [
        _areaBar(context),
        Expanded(
          child: ListView(
            controller: _scroll,
            padding: const EdgeInsets.fromLTRB(20, 16, 20, 16),
            children: [
              if (chat.isEmpty) ..._welcome(context),
              for (final ex in chat) ..._exchange(context, ex),
            ],
          ),
        ),
        _composer(context, busy),
      ]),
    );
  }

  /// the area filter (D-336): the reader's province's law plus federal law, or all areas
  Widget _areaBar(BuildContext context) {
    final current = ref.watch(territoryProvider);
    return SizedBox(
      height: 52,
      child: ListView(
        scrollDirection: Axis.horizontal,
        padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
        children: [
          for (final e in {'': 'All areas', ...answerTerritories}.entries)
            Padding(
              padding: const EdgeInsets.only(right: 6),
              child: ChoiceChip(label: Text(e.value), selected: current == e.key, onSelected: (_) => _setArea(e.key)),
            ),
        ],
      ),
    );
  }

  List<Widget> _welcome(BuildContext context) => [
        if (ref.watch(areaChosenProvider) == false) ...[
          Text('Where do you live?', style: Theme.of(context).textTheme.titleLarge),
          const SizedBox(height: 6),
          const Text("Answers then use your province's law together with federal law. You can change this any time "
              'with the buttons above, or choose all areas to see the law everywhere.'),
          const SizedBox(height: 10),
          Wrap(spacing: 8, runSpacing: 8, children: [
            for (final e in answerTerritories.entries)
              ActionChip(label: Text(e.value), onPressed: () => _setArea(e.key)),
            ActionChip(label: const Text('All areas'), onPressed: () => _setArea('')),
          ]),
          const SizedBox(height: 24),
        ],
        Text('Ask about the law', style: Theme.of(context).textTheme.headlineSmall),
        const SizedBox(height: 8),
        const Text('Ask in your own words. Every answer is written only from the provisions found for it, '
            'each sentence with its source, as the law stood on the date and in the place shown above. '
            'If nothing found is strong enough, it says so instead of guessing.'),
        const SizedBox(height: 16),
        Wrap(spacing: 8, runSpacing: 8, children: [
          for (final e in _examples) ActionChip(label: Text(e), onPressed: () => _send(e)),
        ]),
        const SizedBox(height: 16),
        const Notice('Legal information, not legal advice. For your own matter, consult an advocate.',
            icon: Icons.balance_outlined),
      ];

  List<Widget> _exchange(BuildContext context, ChatExchange ex) {
    final theme = Theme.of(context);
    final secs = DateTime.now().difference(ex.asked).inSeconds;
    return [
      Align(
        alignment: Alignment.centerRight,
        child: Container(
          margin: const EdgeInsets.only(left: 48, bottom: 10, top: 6),
          padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
          decoration: BoxDecoration(color: theme.colorScheme.primary, borderRadius: BorderRadius.circular(18)),
          child: Text(ex.question, style: TextStyle(color: theme.colorScheme.onPrimary, fontSize: 15, height: 1.4)),
        ),
      ),
      Container(
        margin: const EdgeInsets.only(right: 12, bottom: 14),
        padding: const EdgeInsets.all(16),
        decoration: BoxDecoration(color: solidTint(context, .10), borderRadius: BorderRadius.circular(18)),
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          if (ex.territory.isNotEmpty)
            Padding(
              padding: const EdgeInsets.only(bottom: 8),
              child: Text('Scope: ${answerTerritories[ex.territory] ?? ex.territory}', style: theme.textTheme.bodySmall),
            ),
          if (ex.pending) ...[
            Row(children: [
              const SizedBox(width: 16, height: 16, child: CircularProgressIndicator(strokeWidth: 2)),
              const SizedBox(width: 10),
              Expanded(
                  child: Text(ex.found == null
                      ? 'Searching the law…'
                      : 'Writing the answer from what was found, then checking every sentence… ${secs}s')),
            ]),
          ],
          if (ex.error != null) Notice(ex.error!, icon: Icons.cloud_off_outlined),
          if (ex.answer != null)
            AnswerBody(ex.answer!, onPickTerritory: ex.territory.isNotEmpty ? null : (t) {
              _setArea(t);
              _send(ex.question, territory: t);
            }),
          // while waiting, and after a failed reply: what the search found (an abstention lists its own nearest)
          if (ex.found != null && ex.found!.results.isNotEmpty &&
              !const {'answer', 'abstained'}.contains(ex.answer?['outcome'])) ...[
            const SizedBox(height: 10),
            Text(ex.pending ? 'Found so far (not yet an answer):' : 'Sections found (not an answer):',
                style: const TextStyle(fontWeight: FontWeight.w700)),
            for (final h in ex.found!.results.take(3))
              Align(
                alignment: Alignment.centerLeft,
                child: TextButton(
                  onPressed: () => context.push('/provision/${h.provision_id}'),
                  child: Text(h.heading == null ? h.citation : '${h.citation}: ${h.heading}'),
                ),
              ),
          ],
        ]),
      ),
    ];
  }

  Widget _composer(BuildContext context, bool busy) => SafeArea(
        top: false,
        child: Padding(
          padding: const EdgeInsets.fromLTRB(16, 4, 16, 8),
          child: Row(children: [
            Expanded(
              child: TextField(
                controller: _input,
                enabled: !busy,
                minLines: 1,
                maxLines: 4,
                textInputAction: TextInputAction.send,
                onSubmitted: _send,
                decoration: InputDecoration(
                  hintText: busy ? 'Waiting for the answer…' : 'Ask a legal question',
                  border: OutlineInputBorder(borderRadius: BorderRadius.circular(24)),
                  contentPadding: const EdgeInsets.symmetric(horizontal: 18, vertical: 12),
                ),
              ),
            ),
            const SizedBox(width: 8),
            IconButton.filled(
              tooltip: 'Ask',
              onPressed: busy ? null : () => _send(_input.text),
              icon: const Icon(Icons.send),
            ),
          ]),
        ),
      );
}
