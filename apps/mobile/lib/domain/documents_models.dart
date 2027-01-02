/// Plain data returned by the document routes (`/v1/documents/*`, nizam/api/documents.py).
library;

import 'dart:convert';
import 'dart:typed_data';

typedef Json = Map<String, dynamic>;

List<T> _list<T>(Object? value, T Function(Json) parse) => [
      for (final item in (value as List? ?? const [])) parse(item as Json),
    ];

List<String> _strings(Object? value) => [for (final v in (value as List? ?? const [])) '$v'];

class DocumentCategory {
  const DocumentCategory({required this.id, required this.name, required this.count, this.icon = 'folder'});

  factory DocumentCategory.fromJson(Json j) => DocumentCategory(
        id: j['id'] as String,
        name: j['name'] as String,
        count: j['count'] as int,
        icon: j['icon'] as String? ?? 'folder',
      );

  final String id;
  final String name;
  final int count;

  /// An icon name chosen by the server; the app maps it to its own icons.
  final String icon;
}

class DocumentSummary {
  const DocumentSummary({
    required this.id,
    required this.category,
    required this.title,
    required this.purpose,
    required this.status,
    this.categoryName = '',
    this.documentKind = 'form',
    this.needsLawyer = false,
  });

  factory DocumentSummary.fromJson(Json j) => DocumentSummary(
        id: j['id'] as String,
        category: j['category'] as String,
        categoryName: j['category_name'] as String? ?? '',
        title: j['title'] as String,
        purpose: j['purpose'] as String,
        status: j['status'] as String,
        documentKind: j['document_kind'] as String? ?? 'form',
        needsLawyer: j['needs_lawyer'] as bool? ?? false,
      );

  final String id;
  final String category;
  final String categoryName;
  final String title;
  final String purpose;
  final String status;
  final String documentKind;

  /// An advocate usually drafts, signs or files this document.
  final bool needsLawyer;

  /// A draft has not been reviewed by a person. The app says so wherever it is shown.
  bool get isDraft => status != 'approved';

  String get kindLabel => documentKind.replaceAll('_', ' ');
}

enum FieldType { text, multiline, number, date, cnic, phone }

class FieldSpec {
  const FieldSpec({
    required this.key,
    required this.label,
    required this.type,
    required this.required,
    this.help,
    this.pattern,
    this.maxLength,
    this.min,
    this.max,
    this.message,
  });

  factory FieldSpec.fromJson(Json j) {
    final rules = j['validation'] as Json? ?? const {};
    return FieldSpec(
      key: j['key'] as String,
      label: j['label'] as String,
      type: FieldType.values.asNameMap()[j['type']] ?? FieldType.text,
      required: j['required'] as bool,
      help: j['help'] as String?,
      pattern: rules['pattern'] as String?,
      maxLength: rules['max_length'] as int?,
      min: rules['min'] as num?,
      max: rules['max'] as num?,
      message: rules['message'] as String?,
    );
  }

  final String key;
  final String label;
  final FieldType type;
  final bool required;
  final String? help;
  final String? pattern;
  final int? maxLength;
  final num? min;
  final num? max;
  final String? message;
}

/// One detail the document assistant asks for or has filled (D-462).
class AssistField {
  const AssistField({required this.key, required this.label, required this.type, this.help, this.value = '', this.check = false});

  factory AssistField.fromJson(Json j) => AssistField(
        key: j['key'] as String,
        label: j['label'] as String,
        type: FieldType.values.asNameMap()[j['type']] ?? FieldType.text,
        help: j['help'] as String?,
        value: j['value'] as String? ?? '',
        check: j['check'] as bool? ?? false,
      );

  final String key;
  final String label;
  final FieldType type;
  final String? help;
  final String value;

  /// Read out of a longer message, so the person is asked to look at it.
  final bool check;
}

/// The assistant's reply: what is being made, what it holds so far and what is asked next. The server keeps none of it, so
/// the app holds it in memory and sends it back with the next message.
class DocumentAssist {
  const DocumentAssist({
    required this.status,
    this.templates = const [],
    this.template,
    this.lawyerNotice,
    this.before,
    this.values = const {},
    this.filled = const [],
    this.ask = const [],
    this.problems = const [],
    this.skipped = const [],
    this.left = 0,
    this.optional = const [],
  });

  factory DocumentAssist.fromJson(Json j) => DocumentAssist(
        status: j['status'] as String,
        templates: _list(j['templates'], DocumentSummary.fromJson),
        template: j['template'] == null ? null : DocumentSummary.fromJson(j['template'] as Json),
        lawyerNotice: j['lawyer_notice'] as String?,
        before: j['before'] as String?,
        values: {for (final e in (j['values'] as Json? ?? const {}).entries) e.key: '${e.value}'},
        filled: _list(j['filled'], AssistField.fromJson),
        ask: _list(j['ask'], AssistField.fromJson),
        problems: [for (final p in _list(j['problems'], (p) => p)) (label: '${p['label']}', message: '${p['message']}')],
        skipped: _strings(j['skipped']),
        left: j['left'] as int? ?? 0,
        optional: _list(j['optional'], AssistField.fromJson),
      );

  /// question, choose, nothing, collect or ready
  final String status;
  final List<DocumentSummary> templates;
  final DocumentSummary? template;
  final String? lawyerNotice;
  final String? before;
  final Map<String, String> values;
  final List<AssistField> filled;
  final List<AssistField> ask;
  final List<({String label, String message})> problems;
  final List<String> skipped;
  final int left;
  final List<AssistField> optional;

  bool get filling => status == 'collect' || status == 'ready';
}

/// Details to open a document's form with; [make] makes the document at once.
class DocumentDraft {
  const DocumentDraft(this.values, {this.make = false});
  final Map<String, String> values;
  final bool make;
}

class DocumentDetail {
  const DocumentDetail({
    required this.summary,
    required this.fields,
    this.estampMarginDefault = false,
    this.estampTopMarginMm = 0,
    this.paper,
    this.lawyerNotice,
    this.needsLawyerReason,
  });

  factory DocumentDetail.fromJson(Json j) => DocumentDetail(
        summary: DocumentSummary.fromJson(j),
        fields: _list(j['fields'], FieldSpec.fromJson),
        estampMarginDefault: j['estamp_margin_default'] as bool? ?? false,
        estampTopMarginMm: j['estamp_top_margin_mm'] as num? ?? 0,
        paper: j['paper'] == null ? null : PaperAdvice.fromJson(j['paper'] as Json),
        lawyerNotice: j['lawyer_notice'] as String?,
        needsLawyerReason: j['needs_lawyer_reason'] as String?,
      );

  final DocumentSummary summary;
  final List<FieldSpec> fields;

  /// True only where stamp paper is confirmed as required.
  final bool estampMarginDefault;

  /// How much room the template leaves at the top of page 1 for a stamp header.
  final num estampTopMarginMm;

  /// Which paper to print on; null when the server does not say.
  final PaperAdvice? paper;

  /// Shown before the form when an advocate usually handles the document.
  final String? lawyerNotice;
  final String? needsLawyerReason;
}

class PaperSize {
  const PaperSize({required this.id, required this.label, required this.widthMm, required this.heightMm});

  factory PaperSize.fromJson(Json j) => PaperSize(
        id: j['id'] as String,
        label: j['label'] as String,
        widthMm: j['width_mm'] as num,
        heightMm: j['height_mm'] as num,
      );

  final String id;
  final String label;
  final num widthMm;
  final num heightMm;
}

class PaperAdvice {
  const PaperAdvice({
    required this.recommended,
    required this.verified,
    required this.advice,
    required this.options,
    this.sources = const [],
  });

  factory PaperAdvice.fromJson(Json j) => PaperAdvice(
        recommended: j['recommended'] as String,
        verified: j['verified'] as bool? ?? false,
        advice: j['advice'] as String? ?? '',
        options: _list(j['options'], PaperSize.fromJson),
        sources: _list(j['sources'], StepSource.fromJson),
      );

  final String recommended;

  /// True only when an official source states this size for this use.
  final bool verified;
  final String advice;
  final List<PaperSize> options;
  final List<StepSource> sources;

  PaperSize? size(String id) => options.where((o) => o.id == id).firstOrNull;
}

/// The filled document as page images. Held in memory only.
class DocumentPreview {
  const DocumentPreview({required this.pages, required this.pageCount});

  factory DocumentPreview.fromJson(Json j) => DocumentPreview(
        pages: [for (final page in (j['pages'] as List)) base64Decode(page as String)],
        pageCount: j['page_count'] as int,
      );

  final List<Uint8List> pages;
  final int pageCount;
}

class StepSource {
  const StepSource({required this.url, this.type, this.lastVerified, this.note});

  factory StepSource.fromJson(Json j) => StepSource(
        url: j['url'] as String,
        type: j['source_type'] as String?,
        lastVerified: j['last_verified'] as String?,
        note: j['note'] as String?,
      );

  final String url;
  final String? type;
  final String? lastVerified;
  final String? note;
}

class StepLink {
  const StepLink({required this.label, required this.url, required this.official});

  factory StepLink.fromJson(Json j) =>
      StepLink(label: j['label'] as String, url: j['url'] as String, official: j['official'] as bool);

  final String label;
  final String url;
  final bool official;
}

class ChecklistStep {
  const ChecklistStep({
    required this.order,
    required this.id,
    required this.title,
    required this.detail,
    required this.status,
    this.items = const [],
    this.links = const [],
    this.sources = const [],
    this.applicability,
    this.verified = true,
  });

  factory ChecklistStep.fromJson(Json j) => ChecklistStep(
        applicability: j['applicability'] as String?,
        verified: j['verified'] as bool? ?? true,
        order: j['order'] as int,
        id: j['id'] as String,
        title: j['title'] as String,
        detail: j['detail'] as String,
        status: j['status'] as String,
        items: _strings(j['items']),
        links: _list(j['links'], StepLink.fromJson),
        sources: _list(j['sources'], StepSource.fromJson),
      );

  final int order;
  final String id;
  final String title;
  final String detail;

  /// info, sourced, unconfirmed or check ("Check with the office or an advocate").
  final String status;

  /// required, not_required, depends or unknown; null for steps that always apply.
  final String? applicability;

  /// False when the step rests on a starting guess for the kind of document.
  final bool verified;
  final List<String> items;
  final List<StepLink> links;
  final List<StepSource> sources;
}

class DocumentChecklist {
  const DocumentChecklist({
    required this.covered,
    required this.coveredProvinces,
    required this.steps,
    required this.openQuestions,
    this.needsLawyer = false,
  });

  factory DocumentChecklist.fromJson(Json j) => DocumentChecklist(
        needsLawyer: j['needs_lawyer'] as bool? ?? false,
        covered: j['covered'] as bool,
        coveredProvinces: _strings(j['covered_provinces']),
        steps: _list(j['steps'], ChecklistStep.fromJson),
        openQuestions: _strings(j['open_questions']),
      );

  final bool covered;
  final List<String> coveredProvinces;
  final List<ChecklistStep> steps;
  final List<String> openQuestions;
  final bool needsLawyer;
}

/// What the server says about itself, including whether template management is switched on.
class DocumentsHealth {
  const DocumentsHealth({
    required this.templates,
    required this.pdfAvailable,
    required this.managementEnabled,
    required this.allowDrafts,
  });

  factory DocumentsHealth.fromJson(Json j) => DocumentsHealth(
        templates: j['templates'] as int,
        pdfAvailable: j['pdf_available'] as bool? ?? false,
        managementEnabled: j['management_enabled'] as bool? ?? false,
        allowDrafts: j['allow_drafts'] as bool? ?? false,
      );

  final int templates;
  final bool pdfAvailable;
  final bool managementEnabled;
  final bool allowDrafts;
}

/// A template as the management screen sees it: any review status, and where the wording came from.
class ManagedDocument {
  const ManagedDocument({
    required this.summary,
    required this.origin,
    required this.licence,
    required this.fieldCount,
    required this.hasProcessData,
    this.reviewedBy,
    this.reviewedOn,
    this.reviewNote,
  });

  factory ManagedDocument.fromJson(Json j) => ManagedDocument(
        summary: DocumentSummary.fromJson(j),
        origin: j['origin'] as String? ?? '',
        licence: j['licence'] as String? ?? 'unknown',
        fieldCount: j['field_count'] as int? ?? 0,
        hasProcessData: j['has_process_data'] as bool? ?? false,
        reviewedBy: j['reviewed_by'] as String?,
        reviewedOn: j['reviewed_on'] as String?,
        reviewNote: j['review_note'] as String?,
      );

  final DocumentSummary summary;
  final String origin;
  final String licence;
  final int fieldCount;
  final bool hasProcessData;
  final String? reviewedBy;
  final String? reviewedOn;
  final String? reviewNote;
}

class UploadResult {
  const UploadResult({required this.document, required this.warnings, required this.replaced});

  factory UploadResult.fromJson(Json j) => UploadResult(
        document: ManagedDocument.fromJson(j['template'] as Json),
        warnings: _strings(j['warnings']),
        replaced: j['replaced'] as bool? ?? false,
      );

  final ManagedDocument document;
  final List<String> warnings;
  final bool replaced;
}

enum DocumentFormat { docx, pdf }
