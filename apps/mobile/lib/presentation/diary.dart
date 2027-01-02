import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import '../data/diary_store.dart' show openInCalendar;
import '../design/components.dart';
import '../domain/dates.dart';
import '../domain/diary.dart';
import '../domain/limits.dart' show fromToday;
import '../state/diary_state.dart';
import 'start_here.dart' show GoLine;

const _notKept = 'This phone could not keep the date. Write it down somewhere else.';

void _say(BuildContext context, String words) =>
    ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(words)));

/// 'today', '12 days from today', 'yesterday', '9 days ago'
String whenIs(int days) => days >= 0 ? fromToday(days) : days == -1 ? 'yesterday' : '${-days} days ago';

/// D-480: the reader's own hearing dates and last days, kept on this phone only.
class DiaryScreen extends ConsumerWidget {
  const DiaryScreen({super.key});

  Future<void> _removeAll(BuildContext context, WidgetRef ref) async {
    final yes = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        title: const Text('Delete every date?'),
        content: const Text('They are kept only on this phone, so they cannot be brought back.'),
        actions: [
          TextButton(onPressed: () => Navigator.pop(context, false), child: const Text('Keep them')),
          TextButton(onPressed: () => Navigator.pop(context, true), child: const Text('Delete all')),
        ],
      ),
    );
    if (yes != true) return;
    final done = await ref.read(diaryProvider.notifier).removeAll();
    if (context.mounted) _say(context, done ? 'Every date is deleted.' : 'The dates could not be deleted.');
  }

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final text = Theme.of(context).textTheme;
    final today = ref.watch(todayProvider)();
    Widget head(String s) => Padding(
          padding: const EdgeInsets.only(top: 26, bottom: 10),
          child: Semantics(header: true, child: Text(s, style: text.titleMedium)),
        );
    return LibraryScaffold(
      title: 'My dates',
      selected: 0,
      showScope: false,
      body: ReadingWidth(
        child: ListView(padding: const EdgeInsets.fromLTRB(20, 20, 20, 32), children: [
          Text('Hearings and last days', style: text.headlineMedium),
          const SizedBox(height: 8),
          Text('Kept on this phone only. We never receive them, and they are lost if the app is removed.', style: text.bodyMedium),
          const SizedBox(height: 18),
          ...ref.watch(diaryProvider).when(
                skipLoadingOnReload: true,
                loading: () => const [Center(child: Padding(padding: EdgeInsets.all(24), child: CircularProgressIndicator()))],
                error: (_, __) => [
                  const Notice('Your dates cannot be read or kept on this phone. Keep them on paper or in your calendar.', icon: Icons.lock_outline),
                  Align(alignment: Alignment.centerLeft, child: TextButton(onPressed: () => _removeAll(context, ref), child: const Text('Delete and start again'))),
                ],
                data: (dates) {
                  final d = inOrder(dates, today);
                  return [
                    FilledButton.icon(onPressed: () => context.push('/dates/new'), icon: const Icon(Icons.add), label: const Text('Add a date')),
                    if (dates.isEmpty) ...[
                      const SizedBox(height: 22),
                      Text('Nothing is kept yet. After each hearing, add the next date the court gives.', style: text.bodyMedium),
                      const SizedBox(height: 14),
                      GoLine(icon: Icons.event_outlined, text: 'Work out the last day to file', onTap: () => context.push('/limits')),
                    ],
                    if (d.coming.isNotEmpty) ...[head('Coming up'), for (final x in d.coming) _DateCard(x, today: today)],
                    if (d.past.isNotEmpty) ...[head('Past'), for (final x in d.past) _DateCard(x, today: today)],
                    if (dates.isNotEmpty) ...[
                      const SizedBox(height: 12),
                      const Notice('The court\'s own order and cause list decide the date. Check them the day before.', icon: Icons.account_balance_outlined),
                      Align(
                        alignment: Alignment.centerLeft,
                        child: TextButton(onPressed: () => _removeAll(context, ref), child: const Text('Delete every date')),
                      ),
                    ],
                  ];
                },
              ),
        ]),
      ),
    );
  }
}

class _DateCard extends ConsumerWidget {
  final DiaryDate d;
  final DateTime today;
  const _DateCard(this.d, {required this.today});

  Future<void> _next(BuildContext context, WidgetRef ref) async {
    final day = await pickDay(context, from: dayOf(today), help: 'The next hearing');
    if (day == null) return;
    // the past hearing stays as the record of what happened; the next one is a date of its own
    final kept = await ref.read(diaryProvider.notifier).keep(
        DiaryDate(id: DateTime.now().microsecondsSinceEpoch, kind: DateKind.hearing, title: d.title, day: day, where: d.where));
    if (context.mounted) _say(context, kept ? 'The next hearing is kept: ${humanDate(day)}.' : _notKept);
  }

  Future<void> _calendar(BuildContext context) async {
    if (!await openInCalendar(d) && context.mounted) _say(context, 'This phone has no calendar app to open.');
  }

  Future<void> _delete(BuildContext context, WidgetRef ref) async {
    final diary = ref.read(diaryProvider.notifier);
    final bar = ScaffoldMessenger.of(context);
    final gone = await diary.remove(d);
    bar.showSnackBar(SnackBar(
      content: Text(gone ? 'The date is deleted.' : 'The date could not be deleted.'),
      action: gone ? SnackBarAction(label: 'Undo', onPressed: () => diary.keep(d)) : null,
    ));
  }

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final theme = Theme.of(context);
    final text = theme.textTheme;
    final days = daysUntil(d.day, today);
    final near = days >= 0 && days <= 7;
    return Padding(
      padding: const EdgeInsets.only(bottom: 12),
      child: PaperCard(
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Expanded(
              child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                Text('${d.kind.label}, ${whenIs(days)}',
                    style: text.bodySmall?.copyWith(color: near ? theme.colorScheme.error : null, fontWeight: near ? FontWeight.w700 : null)),
                const SizedBox(height: 4),
                Text(longDate(d.day), style: text.titleLarge),
              ]),
            ),
            PopupMenuButton<String>(
              tooltip: 'Change or delete ${d.title}',
              onSelected: (v) => v == 'change' ? context.push('/dates/new', extra: d) : _delete(context, ref),
              itemBuilder: (_) => const [
                PopupMenuItem(value: 'change', child: Text('Change')),
                PopupMenuItem(value: 'delete', child: Text('Delete')),
              ],
            ),
          ]),
          const SizedBox(height: 6),
          Text(d.title, style: const TextStyle(fontSize: 16, height: 1.4)),
          if (d.where.isNotEmpty) Text(d.where, style: text.bodyMedium),
          if (d.note.isNotEmpty) ...[const SizedBox(height: 6), Text(d.note, style: text.bodyMedium)],
          const SizedBox(height: 6),
          if (days >= 0)
            TextButton.icon(
                style: TextButton.styleFrom(padding: EdgeInsets.zero),
                onPressed: () => _calendar(context), icon: const Icon(Icons.notifications_none, size: 20), label: const Text('Add to my calendar'))
          else if (d.kind == DateKind.hearing)
            TextButton.icon(
                style: TextButton.styleFrom(padding: EdgeInsets.zero),
                onPressed: () => _next(context, ref), icon: const Icon(Icons.event_repeat_outlined, size: 20), label: const Text('Set the next date')),
        ]),
      ),
    );
  }
}

Future<String?> pickDay(BuildContext context, {String? from, required String help}) async {
  final start = DateTime.tryParse(from ?? '') ?? DateTime.now();
  final day = await showDatePicker(
      context: context, initialDate: start, firstDate: DateTime(2000), lastDate: DateTime(DateTime.now().year + 20), helpText: help);
  return day == null ? null : dayOf(day);
}

/// Adding a date, or changing one ([given], whose id 0 means it is not kept yet).
class DiaryEntryScreen extends ConsumerStatefulWidget {
  final DiaryDate? given;
  const DiaryEntryScreen({super.key, this.given});
  @override
  ConsumerState<DiaryEntryScreen> createState() => _DiaryEntryScreenState();
}

class _DiaryEntryScreenState extends ConsumerState<DiaryEntryScreen> {
  late final _title = TextEditingController(text: widget.given?.title);
  late final _where = TextEditingController(text: widget.given?.where);
  late final _note = TextEditingController(text: widget.given?.note);
  late DateKind _kind = widget.given?.kind ?? DateKind.hearing;
  late String? _day = widget.given?.day;
  bool _asked = false, _busy = false;

  @override
  void dispose() {
    _title.dispose();
    _where.dispose();
    _note.dispose();
    super.dispose();
  }

  Future<void> _save() async {
    setState(() => _asked = true);
    if (_day == null || _title.text.trim().isEmpty) return;
    setState(() => _busy = true);
    final id = widget.given?.id ?? 0;
    final kept = await ref.read(diaryProvider.notifier).keep(DiaryDate(
        id: id == 0 ? DateTime.now().microsecondsSinceEpoch : id,
        kind: _kind, title: _title.text.trim(), day: _day!, where: _where.text.trim(), note: _note.text.trim()));
    if (!mounted) return;
    setState(() => _busy = false);
    if (!kept) return _say(context, _notKept);
    // a date worked out elsewhere goes on to the diary; one added from the diary goes back to it
    if (id == 0 && widget.given != null) {
      context.pushReplacement('/dates');
    } else {
      context.canPop() ? context.pop() : context.go('/dates');
    }
  }

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    Widget field(TextEditingController c, String label, {String? hint, int max = 120, int lines = 1, String? error}) => Padding(
          padding: const EdgeInsets.only(top: 16),
          child: TextField(
            controller: c,
            maxLength: max,
            minLines: 1,
            maxLines: lines,
            textCapitalization: TextCapitalization.sentences,
            // what is typed here names a case: the keyboard is asked not to learn it
            enableIMEPersonalizedLearning: false,
            decoration: InputDecoration(labelText: label, hintText: hint, errorText: error, counterText: '', border: const OutlineInputBorder()),
          ),
        );
    return LibraryScaffold(
      title: 'My dates',
      selected: 0,
      showScope: false,
      body: ReadingWidth(
        child: ListView(padding: const EdgeInsets.fromLTRB(20, 20, 20, 32), children: [
          Text((widget.given?.id ?? 0) == 0 ? 'Add a date' : 'Change this date', style: text.headlineMedium),
          const SizedBox(height: 16),
          Wrap(spacing: 8, runSpacing: 4, children: [
            for (final k in DateKind.values) ChoiceChip(label: Text(k.label), selected: _kind == k, onSelected: (_) => setState(() => _kind = k)),
          ]),
          const SizedBox(height: 14),
          OutlinedButton.icon(
            onPressed: () async {
              final day = await pickDay(context, from: _day, help: _kind.label);
              if (day != null && mounted) setState(() => _day = day);
            },
            style: OutlinedButton.styleFrom(minimumSize: const Size.fromHeight(52), alignment: Alignment.centerLeft),
            icon: const Icon(Icons.calendar_today_outlined, size: 18),
            label: Text(_day == null ? 'Choose the day' : longDate(_day!)),
          ),
          if (_asked && _day == null)
            Padding(padding: const EdgeInsets.only(top: 6, left: 12), child: Text('Choose the day.', style: text.bodySmall?.copyWith(color: Theme.of(context).colorScheme.error))),
          field(_title, 'What is it about?', hint: 'The rent case', error: _asked && _title.text.trim().isEmpty ? 'Write a few words.' : null),
          field(_where, 'Court or office (optional)'),
          field(_note, 'What to bring (optional)', max: 500, lines: 4),
          const SizedBox(height: 20),
          FilledButton(onPressed: _busy ? null : _save, child: const Text('Keep this date')),
          const SizedBox(height: 12),
          Text('Kept on this phone only.', style: text.bodySmall),
        ]),
      ),
    );
  }
}

/// On the home page: the next date, when there is one; otherwise nothing but the way in.
class NextDateLine extends ConsumerWidget {
  const NextDateLine({super.key});
  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final today = ref.watch(todayProvider)();
    final coming = inOrder(ref.watch(diaryProvider).valueOrNull ?? const [], today).coming;
    final next = coming.firstOrNull;
    return GoLine(
      icon: Icons.event_available_outlined,
      // the title is not shown here: the home page is what someone else sees over a shoulder
      text: next == null ? 'Keep my court dates' : 'My dates: ${next.kind.label.toLowerCase()} ${whenIs(daysUntil(next.day, today))}',
      onTap: () => context.push('/dates'),
    );
  }
}
