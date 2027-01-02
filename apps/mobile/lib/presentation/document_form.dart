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
import 'document_checklist.dart';
import 'document_fields.dart';
import 'document_preview.dart';
import 'documents.dart';

/// The form, and then the finished document. What the user types lives only in this screen's state; it is dropped,
/// together with any temporary copy of the document, when the screen is closed (the privacy rule: the server keeps
/// nothing, and neither does the app).
class DocumentFormScreen extends ConsumerStatefulWidget {
  final String documentId;

  /// What the chat has already filled (D-462)
  final DocumentDraft? draft;
  const DocumentFormScreen({super.key, required this.documentId, this.draft});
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

  /// null until the user picks a size; then the server's recommendation applies.
  String? _paperChoice;
  final _marginController = TextEditingController();
  bool _lawyerAcknowledged = false;
  bool _busy = false;

  /// The chat asked for the document itself, not only the form: it is made once, as soon as the form is there.
  late bool _toMake = widget.draft?.make ?? false;

  /// The server lays the pages out with LibreOffice, which can take a while; the button says so.
  bool _previewing = false;

  /// Set once the document is made. The bytes stay in this state only.
  Uint8List? _word;
  Uint8List? _pdf;
  late final DocumentFiles _files = ref.read(documentFilesProvider);

  @override
  void initState() {
    super.initState();
    _files; // resolved now, because ref cannot be used in dispose()
    for (final e in (widget.draft?.values ?? const <String, String>{}).entries) {
      _controller(e.key).text = e.value;
    }
  }

  @override
  void dispose() {
    for (final controller in _controllers.values) {
      controller
        ..clear()
        ..dispose();
    }
    _marginController.dispose();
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

  String? _paper(DocumentDetail document) => _paperChoice ?? document.paper?.recommended;

  /// The user's own header space; null keeps the template's.
  num? _topMargin() => num.tryParse(_marginController.text.trim());

  String? _marginError(String? text) {
    final value = (text ?? '').trim();
    if (value.isEmpty) return null;
    final number = num.tryParse(value);
    return number == null || number < 0 || number > 200 ? 'Enter a height from 0 to 200 millimetres.' : null;
  }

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
            topMarginMm: _topMargin(),
            paperSize: _paper(document),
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
            if (_toMake && (detail.lawyerNotice == null || _lawyerAcknowledged)) {
              _toMake = false;
              WidgetsBinding.instance.addPostFrameCallback((_) {
                if (mounted) _create(detail);
              });
            }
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
                child: Text('${detail.summary.purpose}.', style: const TextStyle(height: 1.5)),
              ),
              _needed(detail),
              const SizedBox(height: 20),
              for (final field in detail.fields)
                Padding(
                  key: _fieldKeys.putIfAbsent(field.key, GlobalKey.new),
                  padding: const EdgeInsets.only(bottom: 20),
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
              if (detail.paper != null) _paperChooser(detail, detail.paper!),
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
              if (_estamp(detail))
                TextFormField(
                  key: const Key('top-margin'),
                  controller: _marginController,
                  keyboardType: const TextInputType.numberWithOptions(decimal: true),
                  validator: _marginError,
                  decoration: InputDecoration(
                    labelText: 'Height of the stamp header (mm)',
                    helperText: 'Measure your stamp paper. Leave empty to use ${detail.estampTopMarginMm} mm.',
                    helperMaxLines: 2,
                  ),
                ),
              const SizedBox(height: 16),
              _needed(detail),
              const SizedBox(height: 12),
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

  /// How many of the needed details are filled, at the top and above the button: what is left, never a guess at time.
  Widget _needed(DocumentDetail detail) {
    final needed = [for (final f in detail.fields) if (f.required) _controller(f.key)];
    if (needed.isEmpty) return const SizedBox.shrink();
    return ListenableBuilder(
      listenable: Listenable.merge(needed),
      builder: (context, _) {
        final done = needed.where((c) => c.text.trim().isNotEmpty).length, left = needed.length - done;
        return Semantics(
          container: true,
          child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
            Text(
              left == 0 ? 'Every needed detail is filled.' : '$done of ${needed.length} needed details filled. They are marked *.',
              style: const TextStyle(fontSize: 13),
            ),
            const SizedBox(height: 8),
            ExcludeSemantics(child: LinearProgressIndicator(value: done / needed.length, minHeight: 4, borderRadius: BorderRadius.circular(2))),
          ]),
        );
      },
    );
  }

  /// Which sheet the document will be laid out for, with what is known about it and where that comes from.
  Widget _paperChooser(DocumentDetail detail, PaperAdvice paper) {
    final theme = Theme.of(context);
    return Padding(
      padding: const EdgeInsets.only(bottom: 8),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          DropdownButtonFormField<String>(
            key: const Key('paper-size'),
            value: _paper(detail),
            isExpanded: true,
            decoration: const InputDecoration(labelText: 'Paper size to print on'),
            items: [
              for (final size in paper.options)
                DropdownMenuItem(
                  value: size.id,
                  child: Text(size.id == paper.recommended ? '${size.label} (suggested)' : size.label,
                      overflow: TextOverflow.ellipsis),
                ),
            ],
            onChanged: (value) => setState(() => _paperChoice = value),
          ),
          const SizedBox(height: 8),
          Text(
            paper.verified ? 'Size stated by an official source.' : 'Size not confirmed by an official source.',
            key: const Key('paper-status'),
            style: theme.textTheme.bodySmall?.copyWith(
              fontWeight: FontWeight.bold,
              color: paper.verified ? theme.colorScheme.primary : theme.colorScheme.error,
            ),
          ),
          Text(paper.advice, style: theme.textTheme.bodySmall),
          for (final source in paper.sources) SourceLink(source),
        ],
      ),
    );
  }

  // -- the finished document ------------------------------------------------------------------------------------

  /// The pages as the server laid them out, shown inside the app. The images are dropped when it is closed.
  Future<void> _preview(DocumentDetail detail) => _run(() async {
        setState(() => _previewing = true);
        try {
          final preview = await ref.read(documentsRepositoryProvider).preview(
                widget.documentId,
                _values(detail),
                estampMargin: _estamp(detail),
                topMarginMm: _topMargin(),
                paperSize: _paper(detail),
              );
          if (!mounted) return null;
          unawaited(Navigator.of(context, rootNavigator: true).push(
            MaterialPageRoute<void>(builder: (_) => DocumentPreviewScreen(preview: preview)),
          ));
          return null;
        } finally {
          if (mounted) setState(() => _previewing = false);
        }
      });

  /// What to set in the print dialog so the sheet comes out at its true size.
  String _printAdvice(DocumentDetail detail) {
    final size = detail.paper?.size(_paper(detail) ?? '');
    final sheet = size == null ? 'the paper size of the document' : '${size.label} (${size.widthMm} × ${size.heightMm} mm)';
    return 'To print, choose $sheet and "Actual size" (100%), not "Fit to page".';
  }

  String _name(DocumentFormat format) => '${widget.documentId}.${format.name}';

  Future<Uint8List> _bytes(DocumentFormat format, DocumentDetail detail) async {
    if (format == DocumentFormat.docx) return _word!;
    return _pdf ??= await ref.read(documentsRepositoryProvider).render(
          widget.documentId,
          _values(detail),
          format: DocumentFormat.pdf,
          estampMargin: _estamp(detail),
          topMarginMm: _topMargin(),
          paperSize: _paper(detail),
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
          FilledButton.icon(
            key: const Key('preview'),
            onPressed: _busy ? null : () => _preview(detail),
            icon: const Icon(Icons.visibility_outlined),
            label: Text(_previewing ? 'Preparing the preview, up to a minute…' : 'Preview before downloading'),
          ),
          Padding(
            padding: const EdgeInsets.only(top: 12),
            child: Text(_printAdvice(detail), key: const Key('print-advice'), textAlign: TextAlign.center),
          ),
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
                    child: const Text('Open with…'),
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
