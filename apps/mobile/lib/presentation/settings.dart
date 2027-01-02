import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import '../design/components.dart';
import '../domain/starting_points.dart' show emergencyLine;
import '../state/library_state.dart';
import 'answer_view.dart' show answerTerritories;
import 'chat.dart' show ReaderChoice, savedQuestionsNotice;
import 'start_here.dart' show GoLine, HelpLineTile;

/// D-468: everything the reader can set, in one place, each kept on this device as one word (data/area_store.dart). The same
/// choices stand in the band under the header; here each says what it changes.
class SettingsScreen extends ConsumerWidget {
  const SettingsScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final text = Theme.of(context).textTheme;
    Widget head(String title, String says) => Padding(
          padding: const EdgeInsets.only(top: 30, bottom: 12),
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Semantics(header: true, child: Text(title, style: text.titleLarge)),
            const SizedBox(height: 4),
            Text(says, style: text.bodyMedium),
          ]),
        );
    final size = ref.watch(readerSizeProvider);
    return LibraryScaffold(
      title: 'Settings',
      selected: 0,
      showScope: false,
      body: ReadingWidth(
        child: ListView(padding: const EdgeInsets.fromLTRB(24, 0, 24, 32), children: [
          head('Where you live', 'Answers and search then use your area\'s law together with federal law.'),
          Wrap(spacing: 8, runSpacing: 4, children: [
            for (final e in {'': 'All areas', ...answerTerritories}.entries)
              ChoiceChip(
                  label: Text(e.value),
                  selected: ref.watch(territoryProvider) == e.key,
                  onSelected: (_) => ref.read(territoryProvider.notifier).choose(e.key)),
          ]),
          head('Who you read as', 'This changes the wording and the order, never the law.'),
          for (final m in ReadingMode.values)
            ReaderChoice(m, selected: ref.watch(readingModeProvider) == m, onChoose: () => ref.read(readingModeProvider.notifier).choose(m)),
          head('Language of answers', 'An Urdu answer explains the same checked answer. The law\'s own words stay as they were enacted.'),
          SegmentedButton<String>(
            segments: const [ButtonSegment(value: 'en', label: Text('English')), ButtonSegment(value: 'ur', label: Text('اردو'))],
            selected: {ref.watch(answerLanguageProvider)},
            onSelectionChanged: (s) => ref.read(answerLanguageProvider.notifier).choose(s.first),
          ),
          head('Appearance', 'Follow the phone, or keep one.'),
          SegmentedButton<ThemeMode>(
            segments: const [
              ButtonSegment(value: ThemeMode.system, label: Text('Phone')),
              ButtonSegment(value: ThemeMode.light, label: Text('Light')),
              ButtonSegment(value: ThemeMode.dark, label: Text('Dark')),
            ],
            selected: {ref.watch(appearanceProvider)},
            onSelectionChanged: (s) => ref.read(appearanceProvider.notifier).choose(s.first),
          ),
          head('Size of the law\'s text', 'Used when you read a law or a judgment.'),
          Slider(
            min: 15,
            max: 29,
            divisions: 7,
            value: size,
            label: '${size.round()}',
            semanticFormatterCallback: (v) => 'Text size ${v.round()}',
            onChanged: (v) => ref.read(readerSizeProvider.notifier).choose(v),
          ),
          Text('Be it enacted as follows', style: TextStyle(fontFamily: 'Spectral', fontSize: size, height: 1.5)),
          head('If someone is in danger', 'This app cannot call for help.'),
          const HelpLineTile(emergencyLine),
          head('What is kept', 'What you choose on this page stays on this phone.'),
          const Notice(savedQuestionsNotice, icon: Icons.schedule_outlined),
          const SizedBox(height: 10),
          GoLine(icon: Icons.event_available_outlined, text: 'My dates are kept on this phone only', onTap: () => context.push('/dates')),
          const SizedBox(height: 10),
          const Notice(
              'This is a preview. The law in it is still being checked, so open the official source before you rely on it. It is legal '
              'information, not legal advice.',
              icon: Icons.balance_outlined),
          const SizedBox(height: 16),
          TextButton.icon(
            onPressed: () => context.push('/sign-in'),
            icon: const Icon(Icons.account_circle_outlined),
            label: const Text('Accounts (proposed, not built yet)'),
          ),
        ]),
      ),
    );
  }
}
