import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:url_launcher/url_launcher.dart';
import '../design/components.dart';
import '../domain/dates.dart';
import '../domain/documents_models.dart';
import '../state/documents_state.dart';

const _sourceNames = {
  'government': 'Government source',
  'court': 'Court source',
  'regulator': 'Regulator source',
  'law_firm': 'Law firm (unofficial)',
  'news': 'News or guide site (unofficial)',
};

const _provinces = {
  'punjab': 'Punjab', 'sindh': 'Sindh', 'kp': 'Khyber Pakhtunkhwa', 'balochistan': 'Balochistan',
  'ict': 'Islamabad', 'ajk': 'Azad Kashmir', 'gb': 'Gilgit-Baltistan',
};

Future<void> openDocumentLink(BuildContext context, String url) async {
  final messenger = ScaffoldMessenger.of(context);
  final uri = Uri.tryParse(url);
  var opened = false;
  // Only web addresses are opened.
  if (uri != null && (uri.scheme == 'https' || uri.scheme == 'http')) {
    try {
      opened = await launchUrl(uri, mode: LaunchMode.externalApplication);
    } on Object {
      opened = false;
    }
  }
  if (!opened) messenger.showSnackBar(SnackBar(content: Text('Could not open $url')));
}

final _numbered = RegExp(r'^\d+\. ');

const _checkLead = 'Check with the office or an advocate.';

/// The badge above a "check" step already says this, so the sentence is not repeated in the text.
String _withoutLead(String detail) => detail.startsWith(_checkLead) ? detail.substring(_checkLead.length).trim() : detail;

/// The steps after the form is filled: only those that apply, each with its source, or an honest "check with the office".
class DocumentChecklistScreen extends ConsumerStatefulWidget {
  final String documentId;
  const DocumentChecklistScreen({super.key, required this.documentId});
  @override
  ConsumerState<DocumentChecklistScreen> createState() => _DocumentChecklistScreenState();
}

class _DocumentChecklistScreenState extends ConsumerState<DocumentChecklistScreen> {
  /// Ticks are kept only while this screen is open.
  final _done = <String>{};

  @override
  Widget build(BuildContext context) {
    final province = ref.watch(documentProvinceProvider);
    final query = (id: widget.documentId, province: province);
    final checklist = ref.watch(documentChecklistProvider(query));
    return LibraryScaffold(
      title: 'Checklist',
      selected: 4,
      showScope: false,
      body: ReadingWidth(
        child: SingleChildScrollView(
          key: const Key('checklist-scroll'),
          padding: const EdgeInsets.all(24),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              const Eyebrow('After you fill the form'),
              const SizedBox(height: 10),
              Semantics(
                header: true,
                child: Text('Steps in ${_provinces[province] ?? province}', style: Theme.of(context).textTheme.titleLarge),
              ),
              const SizedBox(height: 10),
              Wrap(
                spacing: 8,
                runSpacing: 4,
                children: [
                  for (final e in _provinces.entries)
                    ChoiceChip(
                      key: Key('province-${e.key}'),
                      label: Text(e.value),
                      selected: province == e.key,
                      onSelected: (_) => ref.read(documentProvinceProvider.notifier).state = e.key,
                    ),
                ],
              ),
              const SizedBox(height: 16),
              checklist.when(
                loading: () => const LoadingStructure(),
                error: (error, _) => LoadFailure(error, onRetry: () => ref.invalidate(documentChecklistProvider(query))),
                data: (data) => data.covered
                    ? _steps(context, data)
                    : Notice(
                        'The steps in ${_provinces[province] ?? province} are not held for this document yet. Ask the office that '
                        'will receive it before you sign or pay.',
                        icon: Icons.map_outlined,
                      ),
              ),
            ],
          ),
        ),
      ),
    );
  }

  Widget _steps(BuildContext context, DocumentChecklist data) => Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Text('${_done.length} of ${data.steps.length} done'),
          const SizedBox(height: 8),
          for (final step in data.steps) _stepCard(context, step),
          if (data.openQuestions.isNotEmpty)
            ExpansionTile(
              title: const Text('Not yet confirmed'),
              subtitle: const Text('Questions to put to a lawyer or the office'),
              children: [for (final question in data.openQuestions) ListTile(dense: true, title: Text(question))],
            ),
        ],
      );

  Widget _stepCard(BuildContext context, ChecklistStep step) {
    final theme = Theme.of(context);
    final unconfirmed = step.status == 'unconfirmed';
    final check = step.status == 'check';
    return Padding(
      padding: const EdgeInsets.only(bottom: 12),
      child: PaperCard(
        key: Key('step-${step.id}'),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            CheckboxListTile(
              key: Key('tick-${step.id}'),
              contentPadding: EdgeInsets.zero,
              controlAffinity: ListTileControlAffinity.leading,
              value: _done.contains(step.id),
              onChanged: (value) => setState(() => value! ? _done.add(step.id) : _done.remove(step.id)),
              title: Text('${step.order}. ${step.title}', style: theme.textTheme.titleMedium),
            ),
            if (unconfirmed) Text('Not confirmed', style: TextStyle(color: theme.colorScheme.error)),
            if (check)
              Row(
                key: Key('check-${step.id}'),
                children: [
                  Icon(Icons.help_outline, size: 18, color: theme.colorScheme.secondary),
                  const SizedBox(width: 6),
                  Expanded(
                    child: Text(
                      'Check with the office or an advocate',
                      style: TextStyle(color: theme.colorScheme.secondary, fontWeight: FontWeight.bold),
                    ),
                  ),
                ],
              ),
            Text(_withoutLead(step.detail), style: const TextStyle(height: 1.5)),
            // The procedure's lines arrive numbered; other lists get a bullet.
            for (final item in step.items)
              Padding(
                padding: const EdgeInsets.only(top: 4),
                child: Text(_numbered.hasMatch(item) ? item : '• $item', style: const TextStyle(height: 1.5)),
              ),
            for (final link in step.links)
              Padding(
                padding: const EdgeInsets.only(top: 8),
                child: FilledButton.tonalIcon(
                  onPressed: () => openDocumentLink(context, link.url),
                  icon: const Icon(Icons.open_in_new),
                  label: Text(link.official ? 'Official portal: ${link.label}' : 'Portal (unconfirmed): ${link.label}'),
                ),
              ),
            const SizedBox(height: 8),
            if (step.sources.isEmpty)
              Text(
                !step.verified
                    ? 'A starting guess for this kind of document, not a confirmed fact.'
                    : unconfirmed || check
                        ? 'No source found.'
                        : 'App guidance, no legal source.',
                style: theme.textTheme.bodySmall,
              ),
            for (final source in step.sources) SourceLink(source),
          ],
        ),
      ),
    );
  }

}

/// Where a fact comes from: the site, what kind of source it is, and when it was last checked. Tapping the site opens it; what was
/// read there, and its limits, are one tap away rather than under every step (D-468).
class SourceLink extends StatefulWidget {
  final StepSource source;
  const SourceLink(this.source, {super.key});
  @override
  State<SourceLink> createState() => _SourceLinkState();
}

class _SourceLinkState extends State<SourceLink> {
  bool open = false;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final source = widget.source;
    final host = Uri.tryParse(source.url)?.host ?? source.url;
    final checked = source.lastVerified == null ? 'date checked not recorded' : 'checked ${humanDate(source.lastVerified!)}';
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Row(children: [
          Expanded(
            child: InkWell(
              onTap: () => openDocumentLink(context, source.url),
              child: ConstrainedBox(
                constraints: const BoxConstraints(minHeight: 48),
                child: Align(
                  alignment: Alignment.centerLeft,
                  child: Text.rich(TextSpan(children: [
                    TextSpan(
                      text: 'Source: $host',
                      style: TextStyle(color: theme.colorScheme.primary, decoration: TextDecoration.underline),
                    ),
                    TextSpan(text: '\n${_sourceNames[source.type] ?? 'Source'}, $checked'),
                  ]), style: theme.textTheme.bodySmall),
                ),
              ),
            ),
          ),
          if (source.note != null)
            IconButton(
              tooltip: open ? 'Hide what was read there' : 'What was read there',
              icon: Icon(open ? Icons.expand_less : Icons.info_outline, size: 20),
              onPressed: () => setState(() => open = !open),
            ),
        ]),
        if (open && source.note != null) Text(source.note!, style: theme.textTheme.bodySmall?.copyWith(height: 1.45)),
      ],
    );
  }
}
