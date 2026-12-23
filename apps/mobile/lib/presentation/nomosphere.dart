import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:http/http.dart' as http;
import '../data/courtroom_launcher.dart';
import '../data/nomosphere_client.dart';
import '../design/components.dart';

final nomosphereClientProvider = Provider<NomosphereClient>((ref) {
  final client = http.Client();
  ref.onDispose(client.close);
  return NomosphereClient(client);
});

/// Nomosphere: argue the fictional appeal Ahmed Khan v. The State as counsel for the appellant.
class NomosphereScreen extends ConsumerStatefulWidget {
  /// as the footer's Simulation tab (D-336): the app's header and navigation, not a pushed page
  final bool asTab;
  const NomosphereScreen({super.key, this.asTab = false});
  @override
  ConsumerState<NomosphereScreen> createState() => _NomosphereState();
}

class _NomosphereState extends ConsumerState<NomosphereScreen> {
  final _input = TextEditingController();
  final _turns = <NomosphereTurn>[];
  final _quotes = <String, String>{};
  String? _diaryId, _error, _model, _verdict;
  String _status = 'in_hearing';
  bool _busy = false;

  @override
  void initState() {
    super.initState();
    _check();
  }

  @override
  void dispose() {
    _input.dispose();
    super.dispose();
  }

  Future<void> _run(Future<void> Function(NomosphereClient) action) async {
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      await action(ref.read(nomosphereClientProvider));
    } on NomosphereFailure catch (e) {
      _error = e.message;
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _check() => _run((client) async {
        final state = await client.status();
        _model = state.ready ? 'Answering model: ${state.model} (${state.provider})' : null;
        if (!state.ready) _error = 'The courtroom model is not ready yet. Try again shortly.';
      });

  Future<void> _submit() => _run((client) async {
        final text = _input.text.trim();
        if (text.isEmpty) return;
        _diaryId ??= await client.openHearing();
        final reply = await client.submit(_diaryId!, text);
        _turns
          ..add(NomosphereTurn('student', text))
          ..addAll(reply.turns);
        _status = reply.status;
        _input.clear();
        for (final id in NomosphereClient.citedIds(reply.turns)) {
          if (_quotes.containsKey(id)) continue;
          try {
            _quotes[id] = await client.authorityText(id);
          } on NomosphereFailure {
            _error = 'The corpus could not be read, so the cited law is not quoted.';
          }
        }
      });

  Future<void> _judgment() => _run((client) async => _verdict = await client.verdict(_diaryId!));

  @override
  Widget build(BuildContext context) {
    final closed = _status == 'arguments_closed' || _status == 'decided';
    final body = ListView(
          padding: const EdgeInsets.fromLTRB(20, 20, 20, 120),
          children: [
            Text('Ahmed Khan v. The State', style: Theme.of(context).textTheme.titleLarge),
            const SizedBox(height: 4),
            const Text('A fictional appeal for advocacy practice. Not legal advice; not reviewed by a lawyer.'),
            if (_model != null) Padding(padding: const EdgeInsets.only(top: 8), child: Text(_model!)),
            for (final turn in _turns)
              Card(
                child: ListTile(title: Text(turn.label), subtitle: Text(turn.text)),
              ),
            // D-417 (E2E check finding 12): the authority by its title from the case's records, never its key (INV-1)
            for (final entry in _quotes.entries)
              Card(child: ExpansionTile(title: Text('Cited: ${citedTitle(entry.value)}'), children: [
                Padding(padding: const EdgeInsets.all(12), child: SelectableText(citedBody(entry.value))),
              ])),
            if (_verdict != null) Card(child: Padding(padding: const EdgeInsets.all(12), child: Text(_verdict!))),
            if (_error != null)
              Padding(
                padding: const EdgeInsets.symmetric(vertical: 12),
                // a model that is not ready is an outcome, not an error: neutral ink, never the red kept for law
                // that no longer exists (docs/12)
                child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
                  Icon(Icons.hourglass_empty, size: 18, color: Theme.of(context).colorScheme.secondary),
                  const SizedBox(width: 8),
                  Expanded(child: Text(_error!, style: TextStyle(color: Theme.of(context).colorScheme.secondary))),
                ]),
              ),
            if (_busy) const Padding(padding: EdgeInsets.all(12), child: LinearProgressIndicator()),
            if (!closed) ...[
              const SizedBox(height: 12),
              TextField(
                controller: _input,
                enabled: !_busy,
                minLines: 3,
                maxLines: 8,
                maxLength: 4000,
                decoration: const InputDecoration(labelText: 'Your submission', border: OutlineInputBorder()),
              ),
              FilledButton(onPressed: _busy ? null : _submit, child: const Text('Address the Court')),
              TextButton(onPressed: _busy ? null : _check, child: const Text('Check connection')),
            ] else if (_verdict == null)
              FilledButton(onPressed: _busy ? null : _judgment, child: const Text('Hear the judgment')),
          ],
        );
    if (widget.asTab) {
      return LibraryScaffold(title: 'Simulation', selected: 3, showScope: false, actions: [
        IconButton(
          tooltip: 'Open the 3D courtroom',
          icon: const Icon(Icons.view_in_ar_outlined),
          onPressed: () async {
            if (!await openCourtroom() && context.mounted) {
              ScaffoldMessenger.of(context).showSnackBar(const SnackBar(
                  content: Text('The 3D courtroom app is not installed on this device; the hearing runs here.')));
            }
          },
        ),
      ], body: body);
    }
    return Scaffold(appBar: AppBar(title: const Text('Nomosphere')), body: SafeArea(child: body));
  }
}

/// the authority's title: the first line of NomosphereClient.authorityText (the case record's own title)
String citedTitle(String text) => text.split(String.fromCharCode(10)).first.trim();

/// what follows the title: the corpus's passages and the notice
String citedBody(String text) {
  final lines = text.split(String.fromCharCode(10));
  return lines.skip(1).join(String.fromCharCode(10)).trim();
}
