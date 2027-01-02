import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import '../design/components.dart';
import '../design/search_box.dart';
import '../domain/dates.dart';
import '../domain/diary.dart';
import '../domain/limits.dart';
import '../state/library_state.dart';
import 'answer_view.dart' show answerTerritories;

/// Time limits (docs/06 §7): what brings the reader here, then the cases the law prints for it, then the last day. The reader
/// chooses the case, in the law's own words. Nothing typed here is kept, on the phone or on the server.
class TimeLimitsScreen extends ConsumerStatefulWidget {
  const TimeLimitsScreen({super.key});
  @override
  ConsumerState<TimeLimitsScreen> createState() => _TimeLimitsScreenState();
}

class _TimeLimitsScreenState extends ConsumerState<TimeLimitsScreen> {
  final _words = TextEditingController();
  @override
  void dispose() {
    _words.dispose();
    super.dispose();
  }

  void _find(String q) {
    if (q.trim().isNotEmpty) context.push('/limits/cases?q=${Uri.encodeQueryComponent(q.trim())}');
  }

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    final list = ref.watch(limitSituationsProvider);
    return LibraryScaffold(
      title: 'Time limits',
      selected: 0,
      showScope: false,
      body: ReadingWidth(
        child: ListView(padding: const EdgeInsets.fromLTRB(20, 20, 20, 32), children: [
          Text('How long is there to file?', style: text.headlineSmall),
          const SizedBox(height: 6),
          Text('A case or an appeal filed late is dismissed, however good it is. Find the time the law gives, and its last day.', style: text.bodyMedium),
          const SizedBox(height: 18),
          const LimitArea(),
          const SizedBox(height: 16),
          SearchBox(controller: _words, hint: 'Or describe it: arrears of rent', asked: '', onSearch: _find),
          ...list.when(
            loading: () => const [Padding(padding: EdgeInsets.only(top: 24), child: LoadingStructure())],
            error: (e, _) => [LoadFailure(e, onRetry: () => ref.invalidate(limitSituationsProvider))],
            data: (groups) => [
              for (final g in groups) ...[
                Padding(
                  padding: const EdgeInsets.only(top: 26, bottom: 10),
                  child: Semantics(header: true, child: Text(g.say, style: text.titleMedium)),
                ),
                for (final s in g.situations) _Situation(s),
              ],
              const SizedBox(height: 18),
              OutlinedButton.icon(
                  onPressed: () => context.push('/fees'), icon: const Icon(Icons.payments_outlined), label: const Text('What does it cost to file?')),
            ],
          ),
        ]),
      ),
    );
  }
}

/// The area decides which law sets the time, so it is asked for here and never guessed.
class LimitArea extends ConsumerWidget {
  const LimitArea({super.key});
  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final area = ref.watch(territoryProvider);
    return Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
      Text('Where is the case?', style: Theme.of(context).textTheme.titleSmall),
      const SizedBox(height: 8),
      Wrap(spacing: 8, runSpacing: 4, children: [
        for (final e in answerTerritories.entries)
          ChoiceChip(
              label: Text(e.value), selected: area == e.key, showCheckmark: false, onSelected: (_) => ref.read(territoryProvider.notifier).choose(e.key)),
      ]),
    ]);
  }
}

class _Situation extends StatelessWidget {
  final LimitSituation s;
  const _Situation(this.s);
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
          onTap: () => context.push('/limits/cases?about=${s.key}'),
          child: Padding(
            padding: const EdgeInsets.fromLTRB(16, 11, 12, 11),
            child: Row(children: [
              Expanded(
                child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
                  Text(s.say, style: const TextStyle(fontSize: 15, height: 1.35)),
                  Text(s.sayUr,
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
    );
  }
}

/// The cases the law prints for what the reader chose or typed.
class LimitCasesScreen extends ConsumerWidget {
  final String about, q;
  const LimitCasesScreen({super.key, this.about = '', this.q = ''});
  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final text = Theme.of(context).textTheme;
    final area = ref.watch(territoryProvider);
    final said = [
      for (final g in ref.watch(limitSituationsProvider).valueOrNull ?? const <LimitGroup>[])
        for (final s in g.situations) if (s.key == about) s.say
    ].firstOrNull;
    return LibraryScaffold(
      title: 'Time limits',
      selected: 0,
      showScope: false,
      body: ReadingWidth(
        child: ListView(padding: const EdgeInsets.fromLTRB(20, 20, 20, 32), children: [
          Text(said ?? (q.isEmpty ? 'Time limits' : '“$q”'), style: text.headlineSmall),
          const SizedBox(height: 14),
          const LimitArea(),
          const SizedBox(height: 18),
          if (area.isEmpty)
            const Notice('Choose where the case is. Some areas have a law of their own, with a shorter time.', icon: Icons.place_outlined)
          else
            ...ref.watch(limitCasesProvider((area: area, about: about, q: q))).when(
                  loading: () => const [LoadingStructure()],
                  error: (e, _) => [LoadFailure(e, onRetry: () => ref.invalidate(limitCasesProvider))],
                  data: (page) => page.cases.isEmpty
                      ? [
                          Notice(
                              about.isEmpty
                                  ? 'The general law of time limits has no case in those words. Try the words of a claim: rent, trespass, contract, ex parte.'
                                  : 'We do not hold a time the law sets for this in ${answerTerritories[area]}. There may still be one.',
                              icon: Icons.search_off_outlined),
                          const SizedBox(height: 12),
                          OutlinedButton.icon(
                              onPressed: () => context.push(
                                  '/chat?q=${Uri.encodeQueryComponent('What is the time limit: ${said ?? q}?')}'),
                              icon: const Icon(Icons.forum_outlined, size: 18),
                              label: const Text('Ask Nizam')),
                        ]
                      : [
                          Text('Choose the one that is yours. These are the law\'s own words.', style: text.bodyMedium),
                          const SizedBox(height: 12),
                          if (page.adopted) ...[
                            Notice(
                                'The general rows below are the federal text. ${answerTerritories[area]} adopts that law by a law of its own, and may have changed a time.'),
                            const SizedBox(height: 12),
                          ],
                          for (final c in page.cases) ...[
                            _CaseCard(c, onTap: c.whyNot == null ? () => context.push('/limits/day/${c.id}', extra: c) : null),
                            const SizedBox(height: 12),
                          ],
                        ],
                ),
        ]),
      ),
    );
  }
}

class _CaseCard extends StatelessWidget {
  final LimitCase c;
  final VoidCallback? onTap;
  const _CaseCard(this.c, {this.onTap});
  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final quiet = theme.textTheme.bodySmall;
    return Material(
      color: theme.colorScheme.surface,
      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(18), side: BorderSide(color: theme.colorScheme.outline)),
      clipBehavior: Clip.antiAlias,
      child: InkWell(
        onTap: onTap,
        child: Padding(padding: const EdgeInsets.fromLTRB(18, 16, 18, 16), child: CaseWords(c, quiet: quiet, arrow: onTap != null)),
      ),
    );
  }
}

/// One printed case: how long first, then what for and from when, then where it is printed.
class CaseWords extends StatelessWidget {
  final LimitCase c;
  final TextStyle? quiet;
  final bool arrow;
  const CaseWords(this.c, {super.key, this.quiet, this.arrow = false});
  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    Widget part(String label, String words) => Padding(
          padding: const EdgeInsets.only(top: 10),
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Text(label, style: TextStyle(fontSize: 12, fontWeight: FontWeight.w600, color: theme.colorScheme.secondary)),
            const SizedBox(height: 2),
            Text(words, style: const TextStyle(fontFamily: 'Spectral', fontSize: 16.5, height: 1.45)),
          ]),
        );
    return Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
      Text(c.files, style: quiet),
      const SizedBox(height: 2),
      Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Expanded(
          child: Text(c.whyNot == null ? _capital(c.period!) : 'No date can be worked out',
              style: theme.textTheme.headlineSmall?.copyWith(fontSize: 23)),
        ),
        if (arrow) const Icon(Icons.chevron_right),
      ]),
      if (c.what.isNotEmpty) part('What for', c.what),
      if (c.begins.isNotEmpty) part(c.special ? 'The law\'s words' : 'Time begins', c.begins),
      for (final line in c.clauses) Padding(padding: const EdgeInsets.only(top: 4), child: Text(line, style: const TextStyle(fontFamily: 'Spectral', fontSize: 16, height: 1.4))),
      if (c.whyNot == 'print_looks_wrong')
        const Padding(
          padding: EdgeInsets.only(top: 12),
          child: Notice('The official print gives a time here that cannot be right for this kind of case, so no date is worked out. Ask a lawyer before relying on it.',
              icon: Icons.report_gmailerrorred_outlined),
        ),
      if (c.whyNot == 'no_single_period')
        const Padding(
          padding: EdgeInsets.only(top: 12),
          child: Notice('This row gives more than one time, depending on what has happened since. Read it in full, or ask a lawyer.'),
        ),
      if (c.otherPeriod != null)
        Padding(
          padding: const EdgeInsets.only(top: 12),
          child: Notice('The ${c.otherOf == 'punjab' ? 'Punjab' : 'federal'} print of this law gives ${c.otherPeriod!.toLowerCase()}. Work to the shorter one until a lawyer has checked.',
              icon: Icons.report_gmailerrorred_outlined),
        ),
      if (c.heldFrom != null)
        Padding(
          padding: const EdgeInsets.only(top: 12),
          child: Notice('This is the text ${answerTerritories[c.heldFrom] ?? c.heldFrom} publishes. We do not hold your area\'s own print of it.'),
        ),
      const SizedBox(height: 10),
      InkWell(
        onTap: () => context.push('/provision/${c.id}'),
        child: Padding(
          padding: const EdgeInsets.symmetric(vertical: 6),
          child: Text(c.citation, style: quiet?.copyWith(decoration: TextDecoration.underline)),
        ),
      ),
    ]);
  }
}

/// The day to keep: the one that stands even if what the reader added is not proved (D-469), unless it has gone by
String _safest(LastDay r) => r.base != null && daysUntil(r.base!, DateTime.now()) >= 0 ? r.base! : r.lastDay!;

String _capital(String s) => s.isEmpty ? s : s[0].toUpperCase() + s.substring(1);

/// The date the reader gives, and the last day it leads to, with every step shown.
class LastDayScreen extends ConsumerStatefulWidget {
  final String id;
  final LimitCase? chosen;
  const LastDayScreen({super.key, required this.id, this.chosen});
  @override
  ConsumerState<LastDayScreen> createState() => _LastDayScreenState();
}

class _LastDayScreenState extends ConsumerState<LastDayScreen> {
  final Map<String, String> _dates = {};
  LastDay? _result;
  LibraryFailure? _failure;
  bool _working = false;
  int _turn = 0;

  Future<void> _pick(String key, String help) async {
    final held = DateTime.tryParse(_dates[key] ?? '');
    final day = await showDatePicker(
        context: context, initialDate: held ?? DateTime.now(), firstDate: DateTime(1950), lastDate: DateTime.now().add(const Duration(days: 730)), helpText: help);
    if (day == null || !mounted) return;
    setState(() => _dates[key] = day.toIso8601String().substring(0, 10));
    await _work();
  }

  void _clear(List<String> keys) {
    setState(() => keys.forEach(_dates.remove));
    _work();
  }

  Future<void> _work() async {
    // a pair (asked for a copy, copy ready) waits for its second date
    bool half(String a, String b) => _dates.containsKey(a) != _dates.containsKey(b);
    if (!_dates.containsKey('begins') || half('copy_asked', 'copy_ready') || half('elsewhere_from', 'elsewhere_to')) {
      setState(() => _failure = _result = null);
      return;
    }
    final turn = ++_turn;
    setState(() {
      _working = true;
      _failure = null;
    });
    try {
      final r = await ref.read(repositoryProvider).limitLastDay(widget.id, ref.read(territoryProvider), _dates);
      if (mounted && turn == _turn) setState(() => _result = r);
    } on LibraryFailure catch (e) {
      if (mounted && turn == _turn) setState(() => (_failure = e, _result = null));
    } finally {
      if (mounted && turn == _turn) setState(() => _working = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    final c = widget.chosen;
    if (c == null) {
      return LibraryScaffold(
          title: 'Time limits', selected: 0, showScope: false,
          body: Center(child: Padding(padding: const EdgeInsets.all(24), child: Column(mainAxisSize: MainAxisSize.min, children: [
            const Notice('Choose the case first.'),
            const SizedBox(height: 12),
            FilledButton(onPressed: () => context.go('/limits'), child: const Text('Time limits')),
          ]))));
    }
    return LibraryScaffold(
      title: 'Time limits',
      selected: 0,
      showScope: false,
      body: ReadingWidth(
        child: ListView(padding: const EdgeInsets.fromLTRB(20, 20, 20, 32), children: [
          CaseWords(c, quiet: text.bodySmall),
          const SizedBox(height: 18),
          Text('When did that happen?', style: text.titleMedium),
          const SizedBox(height: 4),
          Text('The day time begins, in the words above. Not the day you learnt of it, unless the words say so.', style: text.bodySmall),
          const SizedBox(height: 10),
          _DateRow(key: const Key('begins'), label: _dates['begins'] == null ? 'Choose the date' : 'Time begins', value: _dates['begins'], onTap: () => _pick('begins', 'The day time begins')),
          if (_dates.containsKey('begins') && c.kind != 'notice') ..._facts(c, text),
          const SizedBox(height: 8),
          if (_working) const Padding(padding: EdgeInsets.symmetric(vertical: 20), child: Center(child: CircularProgressIndicator())),
          if (_failure != null) Padding(padding: const EdgeInsets.only(top: 14), child: Notice(_failure!.message, icon: Icons.edit_calendar_outlined)),
          if (_result != null && !_working) LastDayView(_result!),
          if (_result?.lastDay != null && !_result!.passed && !_working) ...[
            const SizedBox(height: 16),
            OutlinedButton.icon(
              onPressed: () => context.push('/dates/new',
                  extra: DiaryDate(id: 0, kind: DateKind.lastDay, title: '', day: _safest(_result!), note: 'Counted under ${c.citation}.')),
              icon: const Icon(Icons.event_available_outlined, size: 20),
              label: const Text('Keep this date'),
            ),
          ],
        ]),
      ),
    );
  }

  /// Only the facts the Act lets count for this kind of case
  List<Widget> _facts(LimitCase c, TextTheme text) => [
        const SizedBox(height: 16),
        if (c.copies)
          _Fact('Did you wait for a certified copy?', open: _dates.containsKey('copy_asked') || _dates.containsKey('copy_ready'), onClear: () => _clear(['copy_asked', 'copy_ready']), children: [
            _DateRow(label: 'The day it was asked for', value: _dates['copy_asked'], onTap: () => _pick('copy_asked', 'The day the copy was asked for')),
            _DateRow(label: 'The day it was said to be ready', value: _dates['copy_ready'], onTap: () => _pick('copy_ready', 'The day the copy was ready')),
          ]),
        if (c.kind != 'appeal' && !c.special)
          _Fact('Did the other side admit it in writing?', open: _dates.containsKey('acknowledged'), onClear: () => _clear(['acknowledged']), children: [
            _DateRow(label: 'The day they signed it', value: _dates['acknowledged'], onTap: () => _pick('acknowledged', 'The day it was signed')),
          ]),
        if (c.kind == 'suit' && !c.special)
          _Fact('Was the person under age or of unsound mind on that day?', open: _dates.containsKey('disability_ended'), onClear: () => _clear(['disability_ended']), children: [
            _DateRow(label: 'The day that ended', value: _dates['disability_ended'], onTap: () => _pick('disability_ended', 'The day that ended')),
          ]),
        if (c.kind != 'appeal')
          _Fact('Was it first filed in a court that could not hear it?', open: _dates.containsKey('elsewhere_from') || _dates.containsKey('elsewhere_to'), onClear: () => _clear(['elsewhere_from', 'elsewhere_to']), children: [
            _DateRow(label: 'The day it was filed there', value: _dates['elsewhere_from'], onTap: () => _pick('elsewhere_from', 'The day it was filed there')),
            _DateRow(label: 'The day it ended there', value: _dates['elsewhere_to'], onTap: () => _pick('elsewhere_to', 'The day it ended there')),
          ]),
      ];
}

class _DateRow extends StatelessWidget {
  final String label;
  final String? value;
  final VoidCallback onTap;
  const _DateRow({super.key, required this.label, required this.value, required this.onTap});
  @override
  Widget build(BuildContext context) => Padding(
        padding: const EdgeInsets.only(bottom: 8),
        child: OutlinedButton(
          onPressed: onTap,
          style: OutlinedButton.styleFrom(minimumSize: const Size.fromHeight(52), alignment: Alignment.centerLeft, padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 10)),
          child: Row(children: [
            const Icon(Icons.calendar_today_outlined, size: 18),
            const SizedBox(width: 12),
            Expanded(child: Text(value == null ? label : '$label: ${humanDate(value!)}')),
          ]),
        ),
      );
}

class _Fact extends StatelessWidget {
  final String question;
  final bool open;
  final VoidCallback onClear;
  final List<Widget> children;
  const _Fact(this.question, {required this.open, required this.onClear, required this.children});
  @override
  Widget build(BuildContext context) => ExpansionTile(
        title: Text(question, style: const TextStyle(fontSize: 15)),
        tilePadding: EdgeInsets.zero,
        childrenPadding: const EdgeInsets.only(bottom: 8),
        initiallyExpanded: open,
        shape: const Border(),
        children: [
          ...children,
          if (open) Align(alignment: Alignment.centerLeft, child: TextButton(onPressed: onClear, child: const Text('Leave this out'))),
        ],
      );
}

/// The last day, how it was counted, and what could still change it.
class LastDayView extends StatelessWidget {
  final LastDay r;
  const LastDayView(this.r, {super.key});
  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    Widget heading(String s) => Padding(
          padding: const EdgeInsets.only(top: 24, bottom: 8),
          child: Semantics(header: true, child: Text(s, style: theme.textTheme.titleMedium)),
        );
    final moved = r.base != r.lastDay;
    return Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
      const SizedBox(height: 12),
      Semantics(
        liveRegion: true,
        container: true,
        child: Container(
          width: double.infinity,
          padding: const EdgeInsets.all(20),
          decoration: BoxDecoration(
            color: solidTint(context, .09),
            borderRadius: BorderRadius.circular(18),
            border: Border.all(color: r.passed ? theme.colorScheme.error : theme.colorScheme.secondary, width: 1.4),
          ),
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Text(r.passed ? 'The last day has passed' : 'The last day', style: theme.textTheme.bodyMedium),
            const SizedBox(height: 4),
            MediaQuery.withClampedTextScaling(maxScaleFactor: 1.5, child: Text(longDate(r.lastDay!), style: theme.textTheme.headlineMedium)),
            if (!r.passed) Text(_capital(fromToday(r.daysLeft)), style: theme.textTheme.bodyMedium),
            if (moved) ...[
              const SizedBox(height: 10),
              Text('If what you added is not proved, it is ${humanDate(r.base!)}. File before that day if you can.', style: const TextStyle(fontSize: 14.5, height: 1.45)),
            ],
            if (r.sunday) ...[
              const SizedBox(height: 10),
              const Text('That is a Sunday, when courts are closed.', style: TextStyle(fontSize: 14.5, height: 1.45)),
            ],
          ]),
        ),
      ),
      const SizedBox(height: 12),
      Notice(r.note, icon: Icons.balance_outlined),
      heading('How it was counted'),
      for (final s in r.steps) _Line(s, trailing: s.code == 'first_day_left_out' ? null : s.day == null ? null : humanDate(s.day!)),
      if (r.conditions.isNotEmpty) ...[heading('What must be shown'), for (final c in r.conditions) _Line(c)],
      if (r.rules.isNotEmpty) ...[heading('What the law says about the last day'), for (final c in r.rules) _Line(c)],
      if (r.mayChange.isNotEmpty) ...[
        heading('What else can change it'),
        for (final c in r.mayChange) _Line(c),
      ],
    ]);
  }
}

class _Line extends StatelessWidget {
  final LimitLine line;
  final String? trailing;
  const _Line(this.line, {this.trailing});
  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final on = line.restsOn;
    return Padding(
      padding: const EdgeInsets.only(bottom: 12),
      child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Text(
            [
              line.say,
              if (line.days != null) '${line.days} ${line.days == 1 ? 'day' : 'days'}.',
              if (trailing != null) 'Ends $trailing.',
            ].join(' '),
            style: const TextStyle(fontSize: 15, height: 1.45)),
        if (on != null)
          InkWell(
            onTap: () => context.push('/provision/${on.id}'),
            child: Padding(
              padding: const EdgeInsets.symmetric(vertical: 5),
              child: Text(on.citation, style: theme.textTheme.bodySmall?.copyWith(decoration: TextDecoration.underline)),
            ),
          ),
      ]),
    );
  }
}
