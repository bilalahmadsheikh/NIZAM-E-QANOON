import 'dart:async';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import '../design/components.dart';
import '../platform/share_text.dart';
import '../domain/starting_points.dart' show examplesFor;
import '../domain/documents_models.dart';
import '../state/documents_state.dart';
import 'start_here.dart' show ReaderChips;
import '../state/library_state.dart';
import 'answer_text.dart';
import 'answer_view.dart';
import 'document_assistant.dart';
import 'thinking.dart';
import 'trail_sheet.dart';
import 'voice_question.dart';

/// One question and what came back for it.
class ChatExchange {
  final String question;
  final String territory;
  Map<String, dynamic>? found;       // D-358: the sections that passed the gate, from the records, before the writer
  Map<String, dynamic>? precedent;   // what the judgment search found, before the answer is written
  Map<String, dynamic>? writing;     // D-398: the writer has been asked, and from how many records (counts only)
  Map<String, dynamic>? reading;     // D-399: how much of the writer's prompt has been read (processed, total, percent)
  Map<String, dynamic>? drafting;    // D-399: points and words written so far, and the found sections it cites (ids)
  bool explaining = false;           // D-399: the checked answer is being explained in Urdu
  final Map<String, int> marks = {}; // seconds from the question to each step's event, for the waiting steps
  Map<String, dynamic>? answer;      // the checked outcome: answer | abstained | incomplete | failed
  String? error;
  bool stopped = false;              // D-436: the reader stopped waiting; nothing was answered
  final DateTime asked = DateTime.now();
  DocumentAssist? document;          // D-462: this message is part of a document being made, not a question of law
  List<DocumentSummary> related = const [];   // D-462: the papers here that the answer is about
  bool readingPaper = false;         // the document assistant has the message
  /// D-361 (C1): the question this one follows, and the facts the reader has given in the thread (kept in memory only)
  final String? previous;
  final List<Map<String, String>> facts;
  final ReadingMode mode;            // D-432: who this answer is written for, and whose view it is shown in
  ChatExchange(this.question, this.territory, {this.previous, this.facts = const [], this.mode = ReadingMode.everyday});
  Map<String, Object?>? get followUp =>
      previous == null && facts.isEmpty ? null : {'previous': previous, 'facts': facts};
  bool get pending => answer == null && error == null && !stopped && document == null;
}

/// The conversation is kept while the app is open (not stored: nothing a person asks is written to the device).
final chatProvider = StateNotifierProvider<ChatNotifier, List<ChatExchange>>((ref) => ChatNotifier(ref));

/// The exchange that has just been answered or has failed, for whoever tells a reader who is on another page (main.dart)
final chatDoneProvider = StateProvider<ChatExchange?>((ref) => null);

/// D-436: the asking belongs to the conversation, not to the page that sent the question. An answer takes a minute or
/// two, and a reader who goes to read a section meanwhile finds it still being made, or finished, when they come back.
class ChatNotifier extends StateNotifier<List<ChatExchange>> {
  final Ref _ref;
  StreamSubscription<SseEvent>? _asking;
  ChatNotifier(this._ref) : super([]);

  bool get busy => state.any((e) => e.pending);

  void _changed() {
    if (mounted) state = [...state];
  }

  /// The document being filled in this conversation, or null. Kept in memory only, like the conversation itself.
  DocumentAssist? get filling => _filling;
  DocumentAssist? _filling;

  /// The reader puts the document aside; what was filled stays in the card above until the conversation is cleared.
  void leaveDocument() {
    _filling = null;
    _changed();
  }

  void ask(ChatExchange ex) {
    if (busy) return;
    state = [...state, ex];
    final fresh = ex.previous == null && ex.facts.isEmpty;
    // a message that names a paper, and every message while one is being filled, goes to the document assistant first;
    // it is not stored there, and the answer route, which keeps questions for 30 days, never sees it (D-462)
    if (fresh && (_filling != null || mayNameDocument(ex.question))) {
      unawaited(_assist(ex, ex.question, _filling?.template?.id, _filling));
    } else {
      _answer(ex);
    }
  }

  /// The reader picked a document for [words], from a choice or from beneath an answer.
  void choose(DocumentSummary t, String words) {
    if (busy) return;
    final ex = ChatExchange(t.title, '');
    state = [...state, ex];
    unawaited(_assist(ex, words, t.id, null));
  }

  /// The same words as a question of law, when the assistant took them for a document
  void askInstead(ChatExchange ex) {
    if (busy) return;
    final again = ChatExchange(ex.question, ex.territory, mode: ex.mode);
    state = [...state, again];
    _answer(again);
  }

  Future<void> _assist(ChatExchange ex, String words, String? templateId, DocumentAssist? so) async {
    ex.readingPaper = true;
    _changed();
    try {
      final got = await _ref.read(documentsRepositoryProvider).assist(words, templateId: templateId, so: so);
      if (!mounted || ex.stopped) return;
      ex.readingPaper = false;
      if (got.status == 'question') {
        ex.related = got.templates;
        _answer(ex);
        return;
      }
      ex.document = got;
      if (got.filling) _filling = got;
    } on LibraryFailure catch (e) {
      if (!mounted || ex.stopped) return;
      ex.readingPaper = false;
      ex.error = e.message;
    }
    _changed();
  }

  void _answer(ChatExchange ex) {
    _changed();
    void done() {
      _asking = null;
      if (!mounted || ex.stopped) return;
      _changed();
      _ref.read(chatDoneProvider.notifier).state = ex;
    }

    // one request: the passed sections arrive in seconds, the checked answer in a minute or two (D-358)
    _asking = _ref
        .read(repositoryProvider)
        .answerStream(ex.question, _ref.read(asOfProvider), territory: ex.territory, readingLevel: ex.mode.apiLevel,
            language: _ref.read(answerLanguageProvider), followUp: ex.followUp)
        .listen((e) {
      if (ex.stopped) return;
      if (const {'found', 'precedent', 'writing', 'drafting', 'explaining'}.contains(e.event)) {
        ex.marks.putIfAbsent(e.event, () => DateTime.now().difference(ex.asked).inSeconds);
      }
      switch (e.event) {
        case 'found':
          ex.found = e.data;
        case 'precedent':
          ex.precedent = e.data;
        case 'writing':
          ex.writing = e.data;
        case 'reading':
          ex.reading = e.data;
        case 'drafting':
          ex.drafting = e.data;
        case 'explaining':
          ex.explaining = true;
        case 'answer':
          ex.answer = e.data;
        case 'error':
          ex.error = unavailableMessage(e.data);       // D-364: the models being down says which
      }
      _changed();
    }, onError: (Object e) {
      ex.error = e is LibraryFailure ? e.message : 'The answer could not be read. Please try again.';
      done();
    }, onDone: () {
      // a stream that closed without an answer or an error is said to have, never left waiting
      if (ex.pending) ex.error = 'The connection closed before the answer was finished. Please try again.';
      done();
    }, cancelOnError: true);
  }

  /// The reader stops waiting. What was found so far stays, marked as not an answer.
  void stop(ChatExchange ex) {
    if (!ex.pending) return;
    ex.stopped = true;
    _asking?.cancel();
    _asking = null;
    _changed();
  }

  /// A fresh page. Nothing is deleted from the device, because nothing was kept on it.
  void clear() {
    if (busy) return;
    _filling = null;
    state = [];
  }

  @override
  void dispose() {
    _asking?.cancel();
    super.dispose();
  }
}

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
  bool _speaking = false;             // D-437: the question is being asked aloud
  final _latest = GlobalKey();        // the newest exchange's card
  ChatExchange? _revealed;            // the answer the page has already been brought to
  ChatExchange? _following;           // D-361: the answered exchange the next question follows, when the reader chose so

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) {
      final chat = ref.read(chatProvider);
      if (chat.isNotEmpty) {
        _revealed = chat.last.answer == null ? null : chat.last;
        _toLatest();                 // coming back: the last question, not the first
      }
      if (widget.initial.trim().length >= 3) _send(widget.initial);
    });
  }

  void _setArea(String area) => ref.read(territoryProvider.notifier).choose(area);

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

  bool get _atEnd => _scroll.hasClients && _scroll.position.extentAfter < 120;

  /// Brings the newest exchange's card to the top. The list builds only what is near, so it is walked down to first.
  void _toLatest([int tries = 12]) => WidgetsBinding.instance.addPostFrameCallback((_) {
        if (!mounted || !_scroll.hasClients) return;
        final card = _latest.currentContext;
        if (card != null) {
          Scrollable.ensureVisible(card, duration: const Duration(milliseconds: 250), curve: Curves.easeOut);
        } else if (tries > 0) {
          _scroll.jumpTo(_scroll.position.maxScrollExtent);
          _toLatest(tries - 1);
          WidgetsBinding.instance.scheduleFrame();
        }
      });

  void _send(String text, {String? territory, String? previous, List<Map<String, String>>? facts, ReadingMode? mode}) {
    final q = text.trim();
    final chat = ref.read(chatProvider.notifier);
    if (q.isEmpty || (q.length < 3 && chat.filling == null) || chat.busy) return;      // "34" answers "Age"
    _input.clear();
    FocusScope.of(context).unfocus();
    // a follow-up the reader chose carries the question it follows and the facts given in that thread (D-361)
    final on = territory == null ? _following : null;      // a question asked again keeps its own thread
    if (on != null) _following = null;
    chat.ask(ChatExchange(q, on?.territory ?? territory ?? ref.read<String>(territoryProvider),
        previous: previous ?? on?.question, facts: facts ?? on?.facts ?? const [],
        mode: mode ?? ref.read(readingModeProvider)));
  }

  /// the same question again, exactly as it was asked
  void _again(ChatExchange ex) =>
      _send(ex.question, territory: ex.territory, previous: ex.previous, facts: ex.facts, mode: ex.mode);

  /// the waiting clock, on whichever page is showing the conversation while an answer is being made
  void _keepTime(bool busy) {
    if (!busy) {
      _tick?.cancel();
      _tick = null;
    } else {
      _tick ??= Timer.periodic(const Duration(seconds: 1), (_) => setState(() {}));
    }
  }

  /// D-361 (C1): the reader answers one of the answer's "It depends on" questions; the same question is asked again
  /// with the fact, retrieved afresh and passed through its own gate (INV-2)
  Future<void> _answerFact(ChatExchange ex, String question, [String? tapped]) async {
    // D-423: a tap answer of the reply's question is the reader's answer as it stands; else they write their own
    if (tapped != null) {
      _send(ex.question, territory: ex.territory, previous: ex.previous, mode: ex.mode,
          facts: [...ex.facts.where((f) => f['question'] != question), {'question': question, 'answer': tapped}]);
      return;
    }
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
    _keepTime(busy);
    ref.listen(chatProvider, (before, now) {
      if (now.isEmpty) return;
      if (now.length > (before?.length ?? 0)) {
        _toEnd();
      } else if (now.last.answer != null && !identical(_revealed, now.last)) {
        _revealed = now.last;
        _toLatest();                 // the reader starts at the short answer, not at the last source
      } else if (now.last.pending && _atEnd) {
        _toEnd();                    // a reader who scrolled up to read a found section is left where they are
      }
    });
    return LibraryScaffold(
      title: 'Ask',
      selected: 0,
      actions: [
        if (chat.isNotEmpty)
          IconButton(
            tooltip: 'New conversation',
            onPressed: busy ? null : () {
              setState(() => _following = null);
              ref.read(chatProvider.notifier).clear();
            },
            icon: const Icon(Icons.add_comment_outlined),
          ),
      ],
      body: Column(children: [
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

  List<Widget> _welcome(BuildContext context) => [
        Text('Ask about the law', style: Theme.of(context).textTheme.headlineMedium),
        const SizedBox(height: 8),
        const Text('Ask in your own words, in English, Urdu or Roman Urdu. Every answer is written only from the law found for it, '
            'each sentence with its source. If nothing found is strong enough, it says so instead of guessing.'),
        const SizedBox(height: 16),
        // the first question of each of this reader's first starting points (D-465), so a student is not shown a landlord
        for (final q in examplesFor(ref.watch(readingModeProvider))) _Example(q, () => _send(q)),
        const SizedBox(height: 18),
        if (ref.watch(areaChosenProvider) == false) ...[
          Text('Where do you live?', style: Theme.of(context).textTheme.titleLarge),
          const SizedBox(height: 4),
          const Text("Answers then use your area's law together with federal law."),
          const SizedBox(height: 8),
          Wrap(spacing: 8, runSpacing: 4, children: [
            for (final e in answerTerritories.entries)
              ActionChip(label: Text(e.value), onPressed: () => _setArea(e.key)),
            ActionChip(label: const Text('All areas'), onPressed: () => _setArea('')),
          ]),
          const SizedBox(height: 22),
        ],
        Text('Who is the answer for?', style: Theme.of(context).textTheme.titleLarge),
        const SizedBox(height: 8),
        ReaderChips(ref.watch(readingModeProvider), ref.read(readingModeProvider.notifier).choose),
        const SizedBox(height: 4),
        Text('${ref.watch(readingModeProvider).answerShape} This changes the wording and the order, never the law.',
            style: Theme.of(context).textTheme.bodySmall),
        const SizedBox(height: 24),
        const Notice('Legal information, not legal advice. For your own matter, consult an advocate.',
            icon: Icons.balance_outlined),
        const SizedBox(height: 10),
        const Notice(savedQuestionsNotice, icon: Icons.schedule_outlined),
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
        key: identical(ex, ref.read(chatProvider).last) ? _latest : null,
        margin: const EdgeInsets.only(right: 12, bottom: 14),
        padding: const EdgeInsets.all(16),
        decoration: BoxDecoration(color: solidTint(context, .10), borderRadius: BorderRadius.circular(18)),
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          if (ex.territory.isNotEmpty)
            Padding(
              padding: const EdgeInsets.only(bottom: 8),
              child: Text('Scope: ${answerTerritories[ex.territory] ?? ex.territory}', style: theme.textTheme.bodySmall),
            ),
          if (ex.mode != ReadingMode.everyday)
            Padding(
              padding: const EdgeInsets.only(bottom: 8),
              child: Text('${ex.pending ? 'Being written' : 'Written'} for: ${ex.mode.label}', style: theme.textTheme.bodySmall),
            ),
          if (ex.document != null)
            DocumentCard(ex.document!,
                current: identical(ex, ref.read(chatProvider).lastWhere((e) => e.document != null)),
                onChoose: (t) => ref.read(chatProvider.notifier).choose(t, ex.question),
                onReply: _send,
                onAskInstead: () => ref.read(chatProvider.notifier).askInstead(ex)),
          if (ex.readingPaper)
            const Row(children: [
              SizedBox.square(dimension: 16, child: CircularProgressIndicator(strokeWidth: 2)),
              SizedBox(width: 10),
              Expanded(child: Text('Reading what you wrote')),
            ]),
          if (ex.pending && !ex.readingPaper)
            ThinkingIndicator(
                thinkingSteps(ex.found, ex.precedent, ex.writing,
                    reading: ex.reading, drafting: ex.drafting, explaining: ex.explaining, marks: ex.marks),
                secs,
                writing: ex.writing != null),
          if (ex.pending)
            Align(
              alignment: Alignment.centerRight,
              child: TextButton.icon(
                onPressed: () => ref.read(chatProvider.notifier).stop(ex),
                icon: const Icon(Icons.stop_circle_outlined, size: 18),
                label: const Text('Stop'),
              ),
            ),
          if (ex.error != null) Notice(ex.error!, icon: Icons.cloud_off_outlined),
          if (ex.stopped) const Notice('You stopped this question before it was answered.', icon: Icons.stop_circle_outlined),
          if (ex.error != null || ex.stopped)
            TextButton.icon(
              onPressed: ref.read(chatProvider.notifier).busy ? null : () => _again(ex),
              icon: const Icon(Icons.refresh, size: 18),
              label: const Text('Ask this again'),
            ),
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
                mode: ex.mode,
                question: ex.question,
                onPickTerritory: ex.territory.isNotEmpty ? null : (t) {
                  _setArea(t);
                  _send(ex.question, territory: t, mode: ex.mode);
                },
                onAnswerFact: ex.answer!['outcome'] == 'answer' ? (q, [t]) => _answerFact(ex, q, t) : null,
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
              // D-436: the answer to send to family, an advocate or oneself, with every source it rests on
              if (ex.answer!['outcome'] == 'answer')
                TextButton.icon(
                  onPressed: () => ref.read(shareTextProvider)(answerText(ex.question, ex.answer!, mode: ex.mode)),
                  icon: const Icon(Icons.ios_share, size: 18),
                  label: const Text('Share'),
                ),
              // D-432: the same question, written again for another reader
              if (ex.answer!['outcome'] == 'answer')
                PopupMenuButton<ReadingMode>(
                  tooltip: 'Write this answer for another reader',
                  onSelected: (m) => _send(ex.question, territory: ex.territory, previous: ex.previous, facts: ex.facts, mode: m),
                  itemBuilder: (_) => [
                    for (final m in ReadingMode.values)
                      if (m != ex.mode) PopupMenuItem(value: m, child: Text('Write it for: ${m.label}')),
                  ],
                  child: Padding(
                    padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 14),
                    child: Row(mainAxisSize: MainAxisSize.min, children: [
                      Icon(Icons.people_outline, size: 18, color: theme.colorScheme.primary),
                      const SizedBox(width: 8),
                      Text('Another reader', style: TextStyle(color: theme.colorScheme.primary, fontWeight: FontWeight.w500)),
                    ]),
                  ),
                ),
            ]),
          if (ex.answer != null)
            RelatedDocuments(ex.related, onChoose: (t) => ref.read(chatProvider.notifier).choose(t, '')),
          if (ex.answer != null) BeforeFiling(limits: ex.answer!['time_limits'] as List? ?? const [], places: ex.answer!['where_to_go'] as List? ?? const [], courses: ex.answer!['courses'] as List? ?? const []),
          // while waiting, and after a reply that did not pass: the sections that passed the gate (an abstention
          // never has these; it lists its own nearest). Records only: citation, heading, Parts and Chapters, standing.
          if (foundItems(ex.found).isNotEmpty && ex.answer?['outcome'] != 'answer') ...[
            const SizedBox(height: 10),
            Text(ex.pending ? 'Found and checked so far (not yet an answer):' : 'Sections found (not an answer):',
                style: const TextStyle(fontWeight: FontWeight.w700)),
            // D-399: while the writer writes, the sections it is citing are marked (records only, never its words);
            // a cited section past the first five is shown too
            for (final h in shownFound(ex.found, ex.pending ? ex.drafting : null))
              FoundRow(h, citing: ex.pending ? citingOf(ex.drafting, h['unit_id']) : null,
                  place: copyPlace(h, foundItems(ex.found))),
          ],
        ]),
      ),
    ];
  }

  Widget _composer(BuildContext context, bool busy) {
    final filling = ref.read(chatProvider.notifier).filling;      // watched through chatProvider in build()
    return SafeArea(
        top: false,
        child: Padding(
          padding: const EdgeInsets.fromLTRB(16, 4, 16, 8),
          child: Column(mainAxisSize: MainAxisSize.min, children: [
            if (filling != null && _following == null)
              Align(
                alignment: Alignment.centerLeft,
                child: InputChip(
                  avatar: const Icon(Icons.description_outlined, size: 18),
                  label: Text('Filling: ${filling.template!.title}', overflow: TextOverflow.ellipsis),
                  deleteButtonTooltipMessage: 'Put this document aside',
                  onDeleted: busy ? null : () => ref.read(chatProvider.notifier).leaveDocument(),
                ),
              ),
            if (_following != null)
              Align(
                alignment: Alignment.centerLeft,
                child: InputChip(
                  label: Text('Following up on: ${_following!.question}', overflow: TextOverflow.ellipsis),
                  onDeleted: () => setState(() => _following = null),
                ),
              ),
            if (_speaking)
              VoiceQuestion(
                // the words join what is already in the box, for the reader to check and send
                onWords: (words) => setState(() {
                  _speaking = false;
                  final text = [_input.text.trim(), words].where((t) => t.isNotEmpty).join(' ');
                  _input.value = TextEditingValue(text: text, selection: TextSelection.collapsed(offset: text.length));
                }),
                onClosed: ([why]) {
                  setState(() => _speaking = false);
                  if (why != null) ScaffoldMessenger.maybeOf(context)?.showSnackBar(SnackBar(content: Text(why)));
                },
              )
            else
            Row(crossAxisAlignment: CrossAxisAlignment.end, children: [
            if (ref.watch(voiceAvailableProvider).valueOrNull == true)
              IconButton(
                tooltip: 'Ask by voice, in English or Urdu',
                onPressed: () => setState(() => _speaking = true),
                icon: const Icon(Icons.mic_none),
              ),
            Expanded(
              child: ValueListenableBuilder<TextEditingValue>(
                valueListenable: _input,
                builder: (context, value, _) => TextField(
                controller: _input,
                textDirection: startsInUrdu(value.text) ? TextDirection.rtl : TextDirection.ltr,
                minLines: 1,
                maxLines: filling?.ask.firstOrNull?.type == FieldType.multiline ? 8 : 4,
                textInputAction: TextInputAction.send,
                onSubmitted: _send,
                decoration: InputDecoration(
                  hintText: busy
                      ? 'Write your next question while you wait'
                      : filling != null && _following == null ? documentHint(filling) : 'Ask a question, or ask for a document',
                  border: OutlineInputBorder(borderRadius: BorderRadius.circular(24)),
                  contentPadding: const EdgeInsets.symmetric(horizontal: 18, vertical: 12),
                ),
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
}

/// Whether a text's first letter is of the Arabic script, so it is laid out from the right (docs/08 §6.2)
bool startsInUrdu(String text) => RegExp(r'^[^A-Za-z\u0600-\u06FF]*[\u0600-\u06FF]').hasMatch(text);

/// One of the four readers, on the Ask screen (D-432): who picks it, and what their answers look like.
class _Example extends StatelessWidget {
  final String question;
  final VoidCallback onTap;
  const _Example(this.question, this.onTap);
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
          child: Padding(
            padding: const EdgeInsets.fromLTRB(16, 13, 12, 13),
            child: Row(children: [
              Expanded(child: Text(question, style: const TextStyle(fontSize: 15, height: 1.35))),
              const SizedBox(width: 8),
              Icon(Icons.north_east, size: 16, color: scheme.secondary),
            ]),
          ),
        ),
      ),
    );
  }
}

class ReaderChoice extends StatelessWidget {
  final ReadingMode mode;
  final bool selected;
  final VoidCallback onChoose;
  const ReaderChoice(this.mode, {super.key, required this.selected, required this.onChoose});
  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final accent = theme.colorScheme.secondary;
    return Semantics(
      button: true,
      selected: selected,
      child: Padding(
        padding: const EdgeInsets.only(bottom: 8),
        child: Material(
          color: selected ? solidTint(context, .16) : Colors.transparent,
          shape: RoundedRectangleBorder(
              borderRadius: BorderRadius.circular(14),
              side: BorderSide(color: selected ? accent : theme.dividerColor, width: selected ? 1.6 : 1)),
          child: InkWell(
            borderRadius: BorderRadius.circular(14),
            onTap: onChoose,
            child: Padding(
              padding: const EdgeInsets.fromLTRB(14, 12, 14, 12),
              child: Row(children: [
                Icon(switch (mode) {
                  ReadingMode.everyday => Icons.person_outline,
                  ReadingMode.student => Icons.school_outlined,
                  ReadingMode.lawyer => Icons.work_outline,
                  ReadingMode.judge => Icons.gavel_outlined,
                }, color: selected ? accent : null),
                const SizedBox(width: 12),
                Expanded(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                  Text(mode.askingAs, style: const TextStyle(fontWeight: FontWeight.w700)),
                  const SizedBox(height: 2),
                  Text(mode.answerShape, style: theme.textTheme.bodySmall),
                ])),
                if (selected) Icon(Icons.check_circle, color: accent, size: 20),
              ]),
            ),
          ),
        ),
      ),
    );
  }
}

/// D-427: what happens to a question, said before one is asked. The server deletes at 30 days (migration 0163).
const savedQuestionsNotice = 'Your question and its answer are saved on our server for 30 days, so an answer can be '
    'checked, then deleted. Leave out names, phone numbers and CNIC numbers; the law does not need them. What you write '
    'to fill in a document is not saved.';

/// the found sections shown: the first five, and any section the writer has cited beyond them (D-399)
List<Map<String, dynamic>> shownFound(Map<String, dynamic>? found, Map<String, dynamic>? drafting) {
  final all = foundItems(found);
  final cited = {for (final s in (drafting?['sections'] as List?) ?? const []) '$s'};
  return [for (var i = 0; i < all.length; i++) if (i < 5 || cited.contains('${all[i]['unit_id']}')) all[i]];
}

/// how the writer stands to one found section while it writes: 'now' (its latest citation), 'cited', or null
String? citingOf(Map<String, dynamic>? drafting, Object? unitId) {
  if (drafting == null || unitId == null) return null;
  if ('${drafting['current']}' == '$unitId') return 'now';
  return ((drafting['sections'] as List?) ?? const []).map((s) => '$s').contains('$unitId') ? 'cited' : null;
}

/// the found event's items, or none
List<Map<String, dynamic>> foundItems(Map<String, dynamic>? found) =>
    [for (final i in (found?['items'] as List?) ?? const []) if (i is Map<String, dynamic>) i];

/// one section that passed the gate, as the records give it: citation and heading, its Parts and Chapters, and its
/// law's standing when that is anything but in force and current
class FoundRow extends StatelessWidget {
  final Map<String, dynamic> item;
  final String? citing;              // D-399: 'now' | 'cited' while the writer writes, else null
  final String? place;               // D-417: whose text, when another place's copy of the section is listed too
  const FoundRow(this.item, {super.key, this.citing, this.place});
  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final small = theme.textTheme.bodySmall;
    final divisions = [for (final d in (item['divisions'] as List?) ?? const []) '$d'];
    final status = lawStatusLine(item);
    final heading = item['heading'];
    final accent = theme.colorScheme.secondary;
    final row = Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
      if (citing != null)
        Padding(
          padding: const EdgeInsets.only(bottom: 2),
          child: Row(children: [
            Icon(citing == 'now' ? Icons.edit_note : Icons.check, size: 14, color: accent),
            const SizedBox(width: 4),
            Text(citing == 'now' ? 'Citing now' : 'Cited',
                style: small?.copyWith(color: accent, fontWeight: FontWeight.w700)),
          ]),
        ),
      Text(heading == null ? '${item['citation']}' : '${item['citation']}: $heading',
          style: TextStyle(color: theme.colorScheme.primary, fontWeight: FontWeight.w600)),
      if (place != null) Text(place!, style: small),
      if (divisions.isNotEmpty) Text(divisions.join(' › '), style: small),
      if (status != null && !status.startsWith('In force')) Text(status, style: small),
    ]);
    return InkWell(
      onTap: () => context.push('/provision/${item['unit_id']}'),
      child: AnimatedContainer(
        duration: MediaQuery.disableAnimationsOf(context) ? Duration.zero : const Duration(milliseconds: 220),
        margin: const EdgeInsets.symmetric(vertical: 2),
        padding: EdgeInsets.fromLTRB(citing == null ? 0 : 10, 6, 0, 6),
        decoration: BoxDecoration(
          border: Border(left: BorderSide(color: citing == null ? Colors.transparent : accent,
              width: citing == 'now' ? 3 : 2)),
        ),
        child: row,
      ),
    );
  }
}
