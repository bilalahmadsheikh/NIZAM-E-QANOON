import 'dart:async';
import 'dart:typed_data';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import '../design/components.dart';
import '../domain/documents_models.dart';
import '../domain/documents_validators.dart';
import '../platform/document_files.dart';
import '../state/documents_state.dart';
import 'document_fields.dart';
import 'documents.dart';

/// The form, and then the finished document. What the user types lives only in this screen's state; it is dropped,
/// together with any temporary copy of the document, when the screen is closed (the privacy rule: the server keeps
/// nothing, and neither does the app).
class DocumentFormScreen extends ConsumerStatefulWidget {
  final String documentId;
  const DocumentFormScreen({super.key, required this.documentId});
  @override
  ConsumerState<DocumentFormScreen> createState() => _DocumentFormScreenState();
}

class _DocumentFormScreenState extends ConsumerState<DocumentFormScreen> {
  final _formKey = GlobalKey<FormState>();
  final _controllers = <String, TextEditingController>{};
  final _fieldKeys = <String, GlobalKey>{};
  Map<String, String> _serverErrors = {};

  /// null until the user touches the switch; then the template's default applies.
  bool? _estampOverride;
  bool _lawyerAcknowledged = false;
  bool _busy = false;

  /// Set once the document is made. The bytes stay in this state only.
  Uint8List? _word;
  Uint8List? _pdf;
  late final DocumentFiles _files = ref.read(documentFilesProvider);

  @override
  void initState() {
    super.initState();
    _files; // resolved now, because ref cannot be used in dispose()
  }

  @override
  void dispose() {
    for (final controller in _controllers.values) {
      controller
        ..clear()
        ..dispose();
    }
    _word = null;
    _pdf = null;
    unawaited(_files.clear());
    super.dispose();
  }

  TextEditingController _controller(String key) => _controllers.putIfAbsent(key, TextEditingController.new);

  Map<String, Object> _values(DocumentDetail document) => {
        for (final field in document.fields)
          if (_controller(field.key).text.trim().isNotEmpty) field.key: _controller(field.key).text.trim(),
      };

  void _show(String message) => ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(message)));

  void _scrollToFirstError(DocumentDetail document) {
    for (final field in document.fields) {
      final error = _serverErrors[field.key] ?? validateField(field, _controller(field.key).text);
      final target = _fieldKeys[field.key]?.currentContext;
      if (error != null && target != null) {
        Scrollable.ensureVisible(target, alignment: 0.1, duration: const Duration(milliseconds: 300));
        return;
      }
    }
  }

  bool _estamp(DocumentDetail document) => _estampOverride ?? document.estampMarginDefault;

  Future<void> _create(DocumentDetail document) async {
    FocusScope.of(context).unfocus();
    setState(() => _serverErrors = {});
    if (!_formKey.currentState!.validate()) {
      _show('Please correct the highlighted fields.');
      _scrollToFirstError(document);
      return;
    }
    setState(() => _busy = true);
    try {
      final word = await ref.read(documentsRepositoryProvider).render(
            widget.documentId,
            _values(document),
            estampMargin: _estamp(document),
          );
      if (!mounted) return;
      setState(() {
        _word = word;
        _pdf = null;
      });
    } on DocumentFailure catch (error) {
      if (!mounted) return;
      setState(() => _serverErrors = error.fieldErrors);
      _show(error.message);
      if (error.fieldErrors.isNotEmpty) {
        WidgetsBinding.instance.addPostFrameCallback((_) => _scrollToFirstError(document));
      }
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final document = ref.watch(documentDetailProvider(widget.documentId));
    final title = document.valueOrNull?.summary.title ?? 'Document';
    return LibraryScaffold(
      title: title,
      selected: 4,
      showScope: false,
      actions: [
        IconButton(
          tooltip: 'Checklist',
          icon: const Icon(Icons.checklist),
          onPressed: () => context.push('/documents/${widget.documentId}/checklist'),
        ),
      ],
      body: ReadingWidth(
        child: document.when(
          loading: () => const Padding(padding: EdgeInsets.all(24), child: LoadingStructure()),
          error: (error, _) => Padding(
            padding: const EdgeInsets.all(24),
            child: LoadFailure(error, onRetry: () => ref.invalidate(documentDetailProvider(widget.documentId))),
          ),
          // A Column, not a lazy list: every field must exist for the whole form to be validated.
          data: (detail) {
            if (_word != null) return _ready(detail);
            return detail.lawyerNotice != null && !_lawyerAcknowledged ? _lawyerNotice(detail) : _form(detail);
          },
        ),
      ),
    );
  }

  /// Shown before the form for documents an advocate usually drafts, signs or files.
  Widget _lawyerNotice(DocumentDetail detail) => SingleChildScrollView(
        key: const Key('lawyer-notice'),
        padding: const EdgeInsets.all(24),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Icon(Icons.gavel, size: 56, color: Theme.of(context).colorScheme.error),
            const SizedBox(height: 16),
            Text(detail.lawyerNotice!, textAlign: TextAlign.center, style: Theme.of(context).textTheme.titleLarge),
            if (detail.needsLawyerReason != null) ...[
              const SizedBox(height: 12),
              Text(detail.needsLawyerReason!, textAlign: TextAlign.center),
            ],
            const SizedBox(height: 24),
            FilledButton(
              key: const Key('lawyer-continue'),
              onPressed: () => setState(() => _lawyerAcknowledged = true),
              child: const Text('I understand, continue'),
            ),
            const SizedBox(height: 8),
            OutlinedButton(onPressed: () => context.go('/documents'), child: const Text('Go back')),
          ],
        ),
      );

  Widget _form(DocumentDetail detail) => SingleChildScrollView(
        key: const Key('form-scroll'),
        padding: const EdgeInsets.all(24),
        child: Form(
          key: _formKey,
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Eyebrow('${detail.summary.categoryName} · ${detail.summary.kindLabel}'),
              const SizedBox(height: 8),
              if (detail.lawyerNotice != null)
                Padding(
                  padding: const EdgeInsets.only(bottom: 12),
                  child: Container(
                    key: const Key('lawyer-banner'),
                    child: Notice(detail.lawyerNotice!, icon: Icons.gavel),
                  ),
                ),
              if (detail.summary.isDraft) const Align(alignment: Alignment.centerLeft, child: DraftChip()),
              Padding(
                padding: const EdgeInsets.symmetric(vertical: 8),
                child: Text('${detail.summary.purpose}. Fields marked * are required.', style: const TextStyle(height: 1.5)),
              ),
              const SizedBox(height: 8),
              for (final field in detail.fields)
                Padding(
                  key: _fieldKeys.putIfAbsent(field.key, GlobalKey.new),
                  padding: const EdgeInsets.only(bottom: 14),
                  child: DocumentFieldInput(
                    key: ValueKey('field-${field.key}'),
                    field: field,
                    controller: _controller(field.key),
                    serverError: _serverErrors[field.key],
                    onChanged: () {
                      if (_serverErrors.containsKey(field.key)) setState(() => _serverErrors.remove(field.key));
                    },
                  ),
                ),
              SwitchListTile(
                contentPadding: EdgeInsets.zero,
                title: const Text('Leave space for the e-stamp header'),
                subtitle: Text(
                  detail.estampMarginDefault
                      ? 'Adds room at the top of page 1. A long form may then need a second page.'
                      : 'Turn this on only if you will print on e-stamp paper. It adds room at the top of page 1.',
                ),
                value: _estamp(detail),
                onChanged: (value) => setState(() => _estampOverride = value),
              ),
              const SizedBox(height: 8),
              FilledButton.icon(
                key: const Key('create-document'),
                onPressed: _busy ? null : () => _create(detail),
                icon: _busy
                    ? const SizedBox.square(dimension: 18, child: CircularProgressIndicator(strokeWidth: 2))
                    : const Icon(Icons.description),
                label: Text(_busy ? 'Creating…' : 'Create document'),
              ),
              const SizedBox(height: 16),
              const Notice(documentsNotAdvice, icon: Icons.gavel_outlined),
            ],
          ),
        ),
      );

  // -- the finished document ------------------------------------------------------------------------------------

  String _name(DocumentFormat format) => '${widget.documentId}.${format.name}';

  Future<Uint8List> _bytes(DocumentFormat format, DocumentDetail detail) async {
    if (format == DocumentFormat.docx) return _word!;
    return _pdf ??= await ref.read(documentsRepositoryProvider).render(
          widget.documentId,
          _values(detail),
          format: DocumentFormat.pdf,
          estampMargin: _estamp(detail),
        );
  }

  /// Runs one action with a progress indicator and shows what happened.
  Future<void> _run(Future<String?> Function() action) async {
    setState(() => _busy = true);
    String? message;
    try {
      message = await action();
    } on DocumentFailure catch (error) {
      message = error.message;
    } on Object {
      message = 'That did not work. Try again.';
    }
    if (!mounted) return;
    setState(() => _busy = false);
    if (message != null) _show(message);
  }

  /// Makes the file, then hands it to [use]. Does nothing if the user has left this screen meanwhile: no dialog should
  /// appear, and no temporary copy should be written after the clean-up.
  Future<void> _deliver(
    DocumentDetail detail,
    DocumentFormat format,
    Future<String?> Function(DocumentFiles files, String name, Uint8List bytes) use,
  ) =>
      _run(() async {
        final bytes = await _bytes(format, detail);
        if (!mounted) return null;
        return use(_files, _name(format), bytes);
      });

  Future<void> _chooseShare(DocumentDetail detail) async {
    final format = await showModalBottomSheet<DocumentFormat>(
      context: context,
      builder: (context) => SafeArea(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            for (final (format, label) in const [
              (DocumentFormat.docx, 'Share Word file'),
              (DocumentFormat.pdf, 'Share PDF'),
            ])
              ListTile(title: Text(label), onTap: () => Navigator.of(context).pop(format)),
          ],
        ),
      ),
    );
    if (format != null && mounted) {
      await _deliver(detail, format, (files, name, bytes) async {
        await files.share(name, bytes);
        return null;
      });
    }
  }

  void _done() {
    for (final controller in _controllers.values) {
      controller.clear();
    }
    _word = null;
    _pdf = null;
    context.go('/documents');
  }

  Widget _ready(DocumentDetail detail) => ListView(
        key: const Key('document-ready'),
        padding: const EdgeInsets.all(24),
        children: [
          const Icon(Icons.check_circle_outline, size: 56),
          const SizedBox(height: 8),
          Text('${detail.summary.title} is ready.', textAlign: TextAlign.center, style: Theme.of(context).textTheme.titleLarge),
          if (detail.summary.isDraft) ...[const SizedBox(height: 8), const Center(child: DraftChip())],
          const SizedBox(height: 20),
          if (_busy) const LinearProgressIndicator(),
          for (final (format, label, icon) in const [
            (DocumentFormat.docx, 'Download Word file', Icons.description_outlined),
            (DocumentFormat.pdf, 'Download PDF', Icons.picture_as_pdf_outlined),
          ])
            Padding(
              padding: const EdgeInsets.only(top: 12),
              child: Row(
                children: [
                  Expanded(
                    child: FilledButton.icon(
                      key: Key('download-${format.name}'),
                      onPressed: _busy
                          ? null
                          : () => _deliver(detail, format, (files, name, bytes) async =>
                              await files.save(name, bytes) ? 'Saved $name.' : null),
                      icon: Icon(icon),
                      label: Text(label),
                    ),
                  ),
                  const SizedBox(width: 8),
                  OutlinedButton(
                    key: Key('open-${format.name}'),
                    onPressed: _busy ? null : () => _deliver(detail, format, (files, name, bytes) => files.open(name, bytes)),
                    child: const Text('Open'),
                  ),
                ],
              ),
            ),
          const SizedBox(height: 12),
          OutlinedButton.icon(
            key: const Key('share'),
            onPressed: _busy ? null : () => _chooseShare(detail),
            icon: const Icon(Icons.share),
            label: const Text('Share'),
          ),
          const Divider(height: 36),
          FilledButton.tonalIcon(
            key: const Key('view-checklist'),
            onPressed: () => context.push('/documents/${widget.documentId}/checklist'),
            icon: const Icon(Icons.checklist),
            label: const Text('What to do next (checklist)'),
          ),
          const SizedBox(height: 8),
          TextButton(
            key: const Key('edit-details'),
            onPressed: () => setState(() {
              _word = null;
              _pdf = null;
            }),
            child: const Text('Change my answers'),
          ),
          TextButton(key: const Key('done'), onPressed: _done, child: const Text('Done (clears the form)')),
        ],
      );
}
