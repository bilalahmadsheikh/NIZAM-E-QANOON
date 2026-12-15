import 'dart:async';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import '../data/area_store.dart';
import '../design/components.dart';
import '../state/library_state.dart';
import 'answer_view.dart';
import 'trail_sheet.dart';

/// One question and what came back for it.
class ChatExchange {
  final String question;
  final String territory;
  Map<String, dynamic>? found;       // D-358: the sections that passed the gate, from the records, before the writer
  Map<String, dynamic>? precedent;   // what the judgment search found, before the answer is written
  Map<String, dynamic>? answer;      // the checked outcome: answer | abstained | incomplete | failed
  String? error;
  final DateTime asked = DateTime.now();
  /// D-361 (C1): the question this one follows, and the facts the reader has given in the thread (kept in memory only)
  final String? previous;
  final List<Map<String, String>> facts;
  ChatExchange(this.question, this.territory, {this.previous, this.facts = const []});
  Map<String, Object?>? get followUp =>
      previous == null && facts.isEmpty ? null : {'previous': previous, 'facts': facts};
  bool get pending => answer == null && error == null;
}

/// The conversation is kept while the app is open (not stored: nothing a person asks is written to the device).
final chatProvider = StateProvider<List<ChatExchange>>((ref) => []);

/// null until the device's remembered area has been read; '' after that means all areas (or never chosen)
final areaChosenProvider = StateProvider<bool?>((ref) => null);

/// The main chat (D-336): ask in your own words; each question is answered on its own through the trust path
/// (retrieve -> gate -> the writer -> the checks, D-334). One stream carries each step (D-358): the sections that
/// passed the gate come first, then what the judgment search found, then the checked answer with the records'
/// citations, or the abstention in its own words. Nothing the writer wrote is shown before the checks pass it.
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
  ChatExchange? _following;           // D-361: the answered exchange the next question follows, when the reader chose so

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
        final language = await AnswerLanguageStore.load();
        if (!mounted) return;
        ref.read(answerLanguageProvider.notifier).state = language;
      }
      if (widget.initial.trim().length >= 3) _send(widget.initial);
    });
  }

  void _setArea(String area) {
    ref.read(territoryProvider.notifier).state = area;
    ref.read(areaChosenProvider.notifier).state = true;
    AreaStore.save(area);
  }

  void _setLanguage(String language) {
    ref.read(answerLanguageProvider.notifier).state = language;
    AnswerLanguageStore.save(language);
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

  Future<void> _send(String text, {String? territory, String? previous, List<Map<String, String>>? facts}) async {
    final q = text.trim();
    if (q.length < 3 || ref.read(chatProvider).any((e) => e.pending)) return;
    _input.clear();
    FocusScope.of(context).unfocus();
    final String t = territory ?? ref.read<String>(territoryProvider);
    // a follow-up the reader chose carries the question it follows and the facts given in that thread (D-361)
    final on = _following;
    _following = null;
    final ex = ChatExchange(q, on?.territory ?? t,
        previous: previous ?? on?.question, facts: facts ?? on?.facts ?? const []);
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
    // one request: the passed sections arrive in seconds, the checked answer in a minute or two (D-358)
    try {
      await for (final e in repo.answerStream(q, day, territory: ex.territory, readingLevel: level,
          language: ref.read(answerLanguageProvider), followUp: ex.followUp)) {
        switch (e.event) {
          case 'found':
            ex.found = e.data;
          case 'precedent':
            ex.precedent = e.data;
          case 'answer':
            ex.answer = e.data;
          case 'error':
            ex.error = unavailableMessage(e.data);       // D-364: the models being down says which
        }
        if (mounted) setState(() {});
        _toEnd();
      }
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

  /// D-361 (C1): the reader answers one of the answer's "It depends on" questions; the same question is asked again
  /// with the fact, retrieved afresh and passed through its own gate (INV-2)
  Future<void> _answerFact(ChatExchange ex, String question) async {
    final field = TextEditingController();
    final given = await showDialog<String>(
      context: context,
      builder: (c) => AlertDialog(
        title: Text(question),
        content: TextField(controller: field, autofocus: true, maxLength: 300,
            decoration: const InputDecoration(hintText: 'Your answer, in your own words')),
        actions: [
          TextButton(onPressed: () => Navigator.pop(c), child: const Text('Cancel')),
          FilledButton(onPressed: () => Navigator.pop(c, field.text.trim()), child: const Text('Ask again with this')),
        ],
      ),
    );
    field.dispose();
    if (given == null || given.isEmpty || !mounted) return;
    _send(ex.question, territory: ex.territory, previous: ex.previous,
        facts: [...ex.facts.where((f) => f['question'] != question), {'question': question, 'answer': given}]);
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
          // D-367: the answer's language, beside the area; the law's own words stay as enacted
          Padding(
            padding: const EdgeInsets.only(right: 12),
            child: ChoiceChip(
              avatar: const Icon(Icons.translate, size: 18),
              label: Text(ref.watch(answerLanguageProvider) == 'ur' ? 'اردو' : 'English'),
              selected: ref.watch(answerLanguageProvider) == 'ur',
              tooltip: 'Answer language: English or Urdu',
              onSelected: (_) => _setLanguage(ref.read(answerLanguageProvider) == 'ur' ? 'en' : 'ur'),
            ),
          ),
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
              Expanded(child: Text(progressLine(ex.found, ex.precedent, secs))),
            ]),
          ],
          if (ex.error != null) Notice(ex.error!, icon: Icons.cloud_off_outlined),
          if (ex.previous != null || ex.facts.isNotEmpty)
            Padding(
              padding: const EdgeInsets.only(bottom: 8),
              child: Text(
                  [
                    if (ex.previous != null) 'Following up on: ${ex.previous}',
                    for (final f in ex.facts) '${f['question']} ${f['answer']}',
                  ].join('\n'),
                  style: theme.textTheme.bodySmall),
            ),
          if (ex.answer != null)
            AnswerBody(ex.answer!,
                onPickTerritory: ex.territory.isNotEmpty ? null : (t) {
                  _setArea(t);
                  _send(ex.question, territory: t);
                },
                onAnswerFact: ex.answer!['outcome'] == 'answer' ? (q) => _answerFact(ex, q) : null,
                // D-386: the declined question goes back into the box, to be asked in other words
                onRephrase: () => setState(() => _input.value = TextEditingValue(
                    text: ex.question, selection: TextSelection.collapsed(offset: ex.question.length)))),
          if (ex.answer != null)
            Wrap(spacing: 8, children: [
              if (ex.answer!['trail'] is Map)
                TextButton.icon(
                  onPressed: () => showTrail(context, ex.answer!),
                  icon: const Icon(Icons.manage_search, size: 18),
                  label: const Text('How this was found'),
                ),
              if (ex.answer!['outcome'] == 'answer')
                TextButton.icon(
                  onPressed: () => setState(() => _following = ex),
                  icon: const Icon(Icons.reply, size: 18),
                  label: const Text('Follow up'),
                ),
            ]),
          // while waiting, and after a reply that did not pass: the sections that passed the gate (an abstention
          // never has these; it lists its own nearest). Records only: citation, heading, Parts and Chapters, standing.
          if (foundItems(ex.found).isNotEmpty && ex.answer?['outcome'] != 'answer') ...[
            const SizedBox(height: 10),
            Text(ex.pending ? 'Found and checked so far (not yet an answer):' : 'Sections found (not an answer):',
                style: const TextStyle(fontWeight: FontWeight.w700)),
            for (final h in foundItems(ex.found).take(5)) FoundRow(h),
          ],
        ]),
      ),
    ];
  }

  Widget _composer(BuildContext context, bool busy) => SafeArea(
        top: false,
        child: Padding(
          padding: const EdgeInsets.fromLTRB(16, 4, 16, 8),
          child: Column(mainAxisSize: MainAxisSize.min, children: [
            if (_following != null)
              Align(
                alignment: Alignment.centerLeft,
                child: InputChip(
                  label: Text('Following up on: ${_following!.question}', overflow: TextOverflow.ellipsis),
                  onDeleted: () => setState(() => _following = null),
                ),
              ),
            Row(children: [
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
          ]),
        ),
      );
}

/// the found event's items, or none
List<Map<String, dynamic>> foundItems(Map<String, dynamic>? found) =>
    [for (final i in (found?['items'] as List?) ?? const []) if (i is Map<String, dynamic>) i];

/// what the reader is told while waiting, step by step (D-358)
String progressLine(Map<String, dynamic>? found, Map<String, dynamic>? precedent, int secs) {
  if (found == null) return 'Searching the law…';
  final n = foundItems(found).length;
  final law = n == 1 ? '1 section passed the check' : '$n sections passed the check';
  if (precedent == null) return '$law. Searching the judgments that apply them… ${secs}s';
  final j = (precedent['judgments'] as num?)?.toInt() ?? 0;
  final judged = switch ('${precedent['outcome']}') {
    'joined' => j == 1 ? '1 judgment joins them' : '$j judgments join them',
    'none' => 'no judgment applies them to a situation like this',
    _ => 'the judgment search did not complete',
  };
  return '$law; $judged. Writing the answer, then checking every sentence… ${secs}s';
}

/// one section that passed the gate, as the records give it: citation and heading, its Parts and Chapters, and its
/// law's standing when that is anything but in force and current
class FoundRow extends StatelessWidget {
  final Map<String, dynamic> item;
  const FoundRow(this.item, {super.key});
  @override
  Widget build(BuildContext context) {
    final small = Theme.of(context).textTheme.bodySmall;
    final divisions = [for (final d in (item['divisions'] as List?) ?? const []) '$d'];
    final status = lawStatusLine(item);
    final heading = item['heading'];
    return InkWell(
      onTap: () => context.push('/provision/${item['unit_id']}'),
      child: Padding(
        padding: const EdgeInsets.symmetric(vertical: 8),
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Text(heading == null ? '${item['citation']}' : '${item['citation']}: $heading',
              style: TextStyle(color: Theme.of(context).colorScheme.primary, fontWeight: FontWeight.w600)),
          if (divisions.isNotEmpty) Text(divisions.join(' › '), style: small),
          if (status != null && !status.startsWith('In force')) Text(status, style: small),
        ]),
      ),
    );
  }
}
