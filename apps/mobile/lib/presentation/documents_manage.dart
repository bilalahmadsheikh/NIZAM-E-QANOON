import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../design/components.dart';
import '../domain/documents_models.dart';
import '../state/documents_state.dart';

const _kinds = {
  'form': 'Form',
  'affidavit': 'Affidavit',
  'declaration_undertaking': 'Declaration or undertaking',
  'agreement': 'Agreement',
  'application_or_letter': 'Application or letter',
  'legal_notice': 'Legal notice',
  'petition_or_pleading': 'Petition or pleading',
  'complaint': 'Complaint',
};

/// Adding, replacing, approving and removing templates without a code change. Needs the management token the server was
/// started with (NIZAM_DOCUMENTS_ADMIN_TOKEN); the token is typed here, kept in memory only, and never stored.
class DocumentsManageScreen extends ConsumerStatefulWidget {
  const DocumentsManageScreen({super.key});
  @override
  ConsumerState<DocumentsManageScreen> createState() => _DocumentsManageScreenState();
}

class _DocumentsManageScreenState extends ConsumerState<DocumentsManageScreen> {
  final _token = TextEditingController();
  bool _busy = false;

  @override
  void dispose() {
    _token.clear();
    _token.dispose();
    super.dispose();
  }

  void _show(String message) => ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(message)));

  Future<void> _guard(Future<String?> Function() action) async {
    setState(() => _busy = true);
    try {
      final message = await action();
      if (message != null && mounted) _show(message);
      ref.invalidate(managedDocumentsProvider);
      ref.invalidate(documentSearchProvider);
      ref.invalidate(documentCategoriesProvider);
    } on DocumentFailure catch (error) {
      if (!mounted) return;
      final details = error.fieldErrors.entries.map((e) => '${e.key}: ${e.value}').join('\n');
      await showDialog<void>(
        context: context,
        builder: (context) => AlertDialog(
          title: const Text('That was not accepted'),
          content: Text(details.isEmpty ? error.message : '${error.message}\n\n$details'),
          actions: [TextButton(onPressed: () => Navigator.of(context).pop(), child: const Text('OK'))],
        ),
      );
    } on Object {
      if (mounted) _show('That did not work. Try again.');
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<String?> _askName() => showDialog<String>(
        context: context,
        builder: (context) {
          final name = TextEditingController();
          return AlertDialog(
            title: const Text('Approve this template'),
            content: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                const Text('Only approved templates are shown to citizens. Say who has reviewed the wording.'),
                const SizedBox(height: 12),
                TextField(
                  key: const Key('reviewer-name'),
                  controller: name,
                  decoration: const InputDecoration(labelText: 'Reviewer name'),
                ),
              ],
            ),
            actions: [
              TextButton(onPressed: () => Navigator.of(context).pop(), child: const Text('Cancel')),
              FilledButton(onPressed: () => Navigator.of(context).pop(name.text.trim()), child: const Text('Approve')),
            ],
          );
        },
      );

  Future<void> _review(ManagedDocument doc, String status) async {
    String? reviewer;
    if (status == 'approved') {
      reviewer = await _askName();
      if (reviewer == null || reviewer.isEmpty) return;
    }
    final token = ref.read(documentAdminTokenProvider);
    await _guard(() async {
      await ref.read(documentsRepositoryProvider).review(token, doc.summary.id, status, reviewer: reviewer);
      return status == 'approved' ? 'Approved. It is now shown to citizens.' : 'Updated.';
    });
  }

  Future<void> _remove(ManagedDocument doc) async {
    final yes = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        title: const Text('Remove this template?'),
        content: Text('"${doc.summary.title}" stops being served. A copy is kept in the server\'s _backups folder.'),
        actions: [
          TextButton(onPressed: () => Navigator.of(context).pop(false), child: const Text('Cancel')),
          FilledButton(onPressed: () => Navigator.of(context).pop(true), child: const Text('Remove')),
        ],
      ),
    );
    if (yes != true) return;
    final token = ref.read(documentAdminTokenProvider);
    await _guard(() async {
      await ref.read(documentsRepositoryProvider).remove(token, doc.summary.id);
      return 'Removed.';
    });
  }

  /// Picks a file and uploads it. A .zip package carries its own details; a bare .docx needs a title and a category.
  Future<void> _upload({ManagedDocument? replacing}) async {
    final picked = await ref.read(documentFilesProvider).pickTemplate();
    if (picked == null || !mounted) return;
    Map<String, Object?> metadata = const {};
    if (!picked.name.toLowerCase().endsWith('.zip')) {
      final asked = await showDialog<Map<String, Object?>>(
        context: context,
        builder: (context) => _MetadataDialog(replacing: replacing),
      );
      if (asked == null) return;
      metadata = asked;
    }
    final token = ref.read(documentAdminTokenProvider);
    await _guard(() async {
      final result = await ref.read(documentsRepositoryProvider).upload(
            token,
            picked.name,
            picked.bytes,
            metadata: metadata,
            replace: replacing != null,
          );
      final extra = result.warnings.isEmpty ? '' : ' (${result.warnings.length} note${result.warnings.length == 1 ? '' : 's'})';
      return '${result.replaced ? 'Replaced' : 'Added'} "${result.document.summary.title}" as a draft$extra. Review it, then approve it.';
    });
  }

  @override
  Widget build(BuildContext context) {
    final health = ref.watch(documentsHealthProvider);
    final token = ref.watch(documentAdminTokenProvider);
    return LibraryScaffold(
      title: 'Manage templates',
      selected: 4,
      showScope: false,
      body: ReadingWidth(
        child: ListView(
          padding: const EdgeInsets.all(24),
          children: [
            const Eyebrow('For the person who maintains the templates'),
            const SizedBox(height: 10),
            Text('Add, review and remove documents', style: Theme.of(context).textTheme.headlineMedium),
            const SizedBox(height: 10),
            const Text(
              'Upload a Word file with {{ placeholders }} where the blanks are, or a .zip package. Whatever you upload '
              'arrives as a draft: nothing reaches citizens until you approve it here.',
              style: TextStyle(height: 1.5),
            ),
            const SizedBox(height: 18),
            health.when(
              loading: () => const LoadingStructure(),
              error: (error, _) => LoadFailure(error, onRetry: () => ref.invalidate(documentsHealthProvider)),
              data: (h) => !h.managementEnabled
                  ? const Notice(
                      'Template management is switched off on this server. Set NIZAM_DOCUMENTS_ADMIN_TOKEN on the '
                      'server and restart it to turn it on.',
                      icon: Icons.lock_outline,
                    )
                  : _unlocked(token),
            ),
          ],
        ),
      ),
    );
  }

  Widget _unlocked(String token) {
    final templates = token.isEmpty ? null : ref.watch(managedDocumentsProvider);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        TextField(
          key: const Key('admin-token'),
          controller: _token,
          obscureText: true,
          autocorrect: false,
          enableSuggestions: false,
          enableIMEPersonalizedLearning: false,
          decoration: InputDecoration(
            labelText: 'Management token',
            helperText: 'Kept in memory only. It is not saved.',
            suffixIcon: IconButton(
              key: const Key('admin-unlock'),
              tooltip: 'Unlock',
              icon: const Icon(Icons.lock_open),
              onPressed: () => ref.read(documentAdminTokenProvider.notifier).state = _token.text.trim(),
            ),
          ),
          onSubmitted: (value) => ref.read(documentAdminTokenProvider.notifier).state = value.trim(),
        ),
        const SizedBox(height: 16),
        if (templates != null)
          templates.when(
            loading: () => const LoadingStructure(),
            error: (error, _) => error is DocumentFailure && error.status == 401
                ? const Notice('That token was not accepted.', icon: Icons.lock_outline)
                : LoadFailure(error, onRetry: () => ref.invalidate(managedDocumentsProvider)),
            data: (items) => Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                if (_busy) const LinearProgressIndicator(),
                FilledButton.icon(
                  key: const Key('upload-template'),
                  onPressed: _busy ? null : () => _upload(),
                  icon: const Icon(Icons.upload_file),
                  label: const Text('Upload a template (.docx or .zip)'),
                ),
                const SizedBox(height: 16),
                Text('${items.length} templates', style: Theme.of(context).textTheme.titleMedium),
                const SizedBox(height: 8),
                for (final doc in items) _card(doc),
              ],
            ),
          ),
      ],
    );
  }

  Widget _card(ManagedDocument doc) {
    final s = doc.summary;
    final theme = Theme.of(context);
    return Padding(
      padding: const EdgeInsets.only(bottom: 12),
      child: PaperCard(
        key: Key('managed-${s.id}'),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Eyebrow('${s.categoryName} · ${s.kindLabel}'),
            const SizedBox(height: 6),
            Text(s.title, style: theme.textTheme.titleLarge),
            const SizedBox(height: 4),
            Text(s.id, style: theme.textTheme.bodySmall),
            const SizedBox(height: 8),
            Wrap(
              spacing: 8,
              runSpacing: 4,
              children: [
                Chip(
                  key: Key('status-${s.id}'),
                  label: Text(s.status),
                  visualDensity: VisualDensity.compact,
                  avatar: Icon(s.status == 'approved' ? Icons.verified_outlined : Icons.edit_note, size: 16),
                ),
                Chip(label: Text('${doc.fieldCount} fields'), visualDensity: VisualDensity.compact),
                if (!doc.hasProcessData)
                  const Chip(label: Text('No checklist data'), visualDensity: VisualDensity.compact),
              ],
            ),
            const SizedBox(height: 6),
            Text('Source: ${doc.origin}. Licence: ${doc.licence}.', style: theme.textTheme.bodySmall),
            if (doc.reviewedBy != null)
              Text('Reviewed by ${doc.reviewedBy}${doc.reviewedOn == null ? '' : ' on ${doc.reviewedOn}'}.',
                  style: theme.textTheme.bodySmall),
            const SizedBox(height: 8),
            Wrap(
              spacing: 8,
              children: [
                if (s.status != 'approved')
                  FilledButton.tonal(
                    key: Key('approve-${s.id}'),
                    onPressed: _busy ? null : () => _review(doc, 'approved'),
                    child: const Text('Approve'),
                  ),
                if (s.status == 'approved')
                  OutlinedButton(
                    key: Key('unapprove-${s.id}'),
                    onPressed: _busy ? null : () => _review(doc, 'draft'),
                    child: const Text('Back to draft'),
                  ),
                if (s.status != 'rejected')
                  OutlinedButton(
                    key: Key('reject-${s.id}'),
                    onPressed: _busy ? null : () => _review(doc, 'rejected'),
                    child: const Text('Reject'),
                  ),
                OutlinedButton(
                  key: Key('replace-${s.id}'),
                  onPressed: _busy ? null : () => _upload(replacing: doc),
                  child: const Text('Replace file'),
                ),
                TextButton(
                  key: Key('remove-${s.id}'),
                  onPressed: _busy ? null : () => _remove(doc),
                  child: Text('Remove', style: TextStyle(color: theme.colorScheme.error)),
                ),
              ],
            ),
          ],
        ),
      ),
    );
  }
}

/// What a bare .docx needs: a title and a category. The server turns the {{ placeholders }} into form fields.
class _MetadataDialog extends ConsumerStatefulWidget {
  final ManagedDocument? replacing;
  const _MetadataDialog({this.replacing});
  @override
  ConsumerState<_MetadataDialog> createState() => _MetadataDialogState();
}

class _MetadataDialogState extends ConsumerState<_MetadataDialog> {
  late final _title = TextEditingController(text: widget.replacing?.summary.title ?? '');
  late final _category = TextEditingController(text: widget.replacing?.summary.category ?? '');
  final _purpose = TextEditingController();
  final _profile = TextEditingController();
  final _origin = TextEditingController();
  final _licence = TextEditingController();
  late String _kind = widget.replacing?.summary.documentKind ?? 'form';
  late bool _lawyer = widget.replacing?.summary.needsLawyer ?? false;

  @override
  void dispose() {
    for (final c in [_title, _category, _purpose, _profile, _origin, _licence]) {
      c.dispose();
    }
    super.dispose();
  }

  Map<String, Object?> _result() => {
        'title': _title.text.trim(),
        'category': _category.text.trim(),
        if (widget.replacing != null) 'id': widget.replacing!.summary.id,
        if (_purpose.text.trim().isNotEmpty) 'purpose': _purpose.text.trim(),
        'document_kind': _kind,
        'needs_lawyer': _lawyer,
        if (_profile.text.trim().isNotEmpty) 'profile': _profile.text.trim(),
        if (_origin.text.trim().isNotEmpty) 'origin': _origin.text.trim(),
        if (_licence.text.trim().isNotEmpty) 'licence': _licence.text.trim(),
      };

  @override
  Widget build(BuildContext context) {
    final categories = ref.watch(documentCategoriesProvider).valueOrNull ?? const <DocumentCategory>[];
    return AlertDialog(
      title: Text(widget.replacing == null ? 'About this template' : 'Replace "${widget.replacing!.summary.title}"'),
      content: SingleChildScrollView(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            TextField(key: const Key('meta-title'), controller: _title, decoration: const InputDecoration(labelText: 'Title *')),
            const SizedBox(height: 10),
            TextField(
              key: const Key('meta-category'),
              controller: _category,
              decoration: const InputDecoration(
                labelText: 'Category *',
                helperText: 'Lower-case words with underscores, e.g. civil_law. A new name makes a new category.',
                helperMaxLines: 3,
              ),
            ),
            if (categories.isNotEmpty)
              Wrap(
                spacing: 6,
                children: [
                  for (final c in categories)
                    ActionChip(
                      label: Text(c.id, style: const TextStyle(fontSize: 11)),
                      visualDensity: VisualDensity.compact,
                      onPressed: () => setState(() => _category.text = c.id),
                    ),
                ],
              ),
            const SizedBox(height: 10),
            TextField(controller: _purpose, decoration: const InputDecoration(labelText: 'What it is for (optional)')),
            const SizedBox(height: 10),
            DropdownButtonFormField<String>(
              value: _kind, // `initialValue` exists only from Flutter 3.33; the project's SDK is 3.29
              decoration: const InputDecoration(labelText: 'Kind of document'),
              items: [for (final e in _kinds.entries) DropdownMenuItem(value: e.key, child: Text(e.value))],
              onChanged: (v) => setState(() => _kind = v ?? 'form'),
            ),
            SwitchListTile(
              contentPadding: EdgeInsets.zero,
              title: const Text('An advocate usually drafts and files this'),
              value: _lawyer,
              onChanged: (v) => setState(() => _lawyer = v),
            ),
            TextField(
              controller: _profile,
              decoration: const InputDecoration(
                labelText: 'Process profile (optional)',
                helperText: 'e.g. nadra. Gives the document a checklist.',
              ),
            ),
            const SizedBox(height: 10),
            TextField(controller: _origin, decoration: const InputDecoration(labelText: 'Where the wording came from')),
            const SizedBox(height: 10),
            TextField(controller: _licence, decoration: const InputDecoration(labelText: 'Licence (blank = unknown)')),
          ],
        ),
      ),
      actions: [
        TextButton(onPressed: () => Navigator.of(context).pop(), child: const Text('Cancel')),
        FilledButton(
          key: const Key('meta-submit'),
          onPressed: () => Navigator.of(context).pop(_result()),
          child: const Text('Upload as draft'),
        ),
      ],
    );
  }
}
