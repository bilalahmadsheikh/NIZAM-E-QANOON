import 'dart:async';
import 'dart:convert';
import 'dart:typed_data';
import 'package:http/http.dart' as http;
import '../domain/documents_models.dart';
import 'library_repository.dart' show LibraryFailure;

/// A refused or failed document request. It is a [LibraryFailure] so the library's own failure panel can show it,
/// and it adds the per-field messages a form needs. A message never contains what the user typed.
class DocumentFailure extends LibraryFailure {
  final Map<String, String> fieldErrors;
  final String code;
  final int? status;
  const DocumentFailure(
    super.message, {
    super.offline,
    this.fieldErrors = const {},
    this.code = '',
    this.status,
  });
}

/// The document factory's HTTP client (`/v1/documents/*`). Stateless: it holds the base address and, for the
/// management screen only, a token that the caller passes in for each call and the app never writes to disk.
class DocumentsRepository {
  final http.Client _client;
  final String baseUrl;
  DocumentsRepository(this._client, this.baseUrl);

  static const _prefix = '/v1/documents';
  static const tokenHeader = 'X-Documents-Admin-Token';

  Uri _uri(String path, [Map<String, String>? query]) =>
      Uri.parse('$baseUrl$_prefix$path').replace(queryParameters: query == null || query.isEmpty ? null : query);

  /// What the server said, without echoing anything: its own message when it sent one, else a plain sentence.
  DocumentFailure _failure(http.Response response) {
    var message = 'The document service could not complete this request. Please try again.';
    var code = '';
    final fields = <String, String>{};
    try {
      final body = jsonDecode(utf8.decode(response.bodyBytes));
      final detail = body is Map ? body['detail'] : null;
      if (detail is Map) {
        message = detail['message'] as String? ?? message;
        code = detail['code'] as String? ?? '';
        for (final f in (detail['fields'] as List? ?? const [])) {
          if (f is Map && f['field'] is String && f['message'] is String) {
            fields.putIfAbsent(f['field'] as String, () => f['message'] as String);
          }
        }
      }
    } on Object {
      // keep the plain sentence
    }
    if (response.statusCode == 404 && code.isEmpty) {
      message = 'This document is no longer available. Return to the list to find the current ones.';
    }
    return DocumentFailure(message, fieldErrors: fields, code: code, status: response.statusCode);
  }

  Future<http.Response> _send(Future<http.Response> Function() request, {Duration? timeout}) async {
    try {
      return await request().timeout(timeout ?? const Duration(seconds: 20));
    } on TimeoutException {
      throw const DocumentFailure('The document service is taking longer than expected. Please try again.');
    } on http.ClientException {
      throw const DocumentFailure(
        'The server cannot be reached. Documents need a connection to the server.',
        offline: true,
      );
    }
  }

  /// A read that meets a refused or dropped connection is tried again twice before the reader is told, as the
  /// library's reads are. A 4xx or 5xx answer is reported at once.
  Future<http.Response> _read(Uri uri, {Map<String, String>? headers}) async {
    const waits = [Duration(milliseconds: 400), Duration(milliseconds: 1200)];
    for (var attempt = 0;; attempt++) {
      try {
        final response = await _send(() => _client.get(uri, headers: headers));
        if (response.statusCode != 200) throw _failure(response);
        return response;
      } on DocumentFailure catch (e) {
        if (!e.offline || attempt >= waits.length) rethrow;
        await Future<void>.delayed(waits[attempt]);
      }
    }
  }

  dynamic _json(http.Response response) {
    try {
      return jsonDecode(utf8.decode(response.bodyBytes));
    } on FormatException {
      throw const DocumentFailure('The server returned an unreadable response.');
    }
  }

  Future<DocumentsHealth> health() async =>
      DocumentsHealth.fromJson(_json(await _read(_uri('/health'))) as Json);

  Future<List<DocumentCategory>> categories() async => [
        for (final j in _json(await _read(_uri('/categories'))) as List) DocumentCategory.fromJson(j as Json),
      ];

  Future<List<DocumentSummary>> templates({String category = '', String q = ''}) async => [
        for (final j in _json(await _read(_uri('/templates', {
          if (category.isNotEmpty) 'category': category,
          if (q.trim().isNotEmpty) 'q': q.trim(),
        }))) as List)
          DocumentSummary.fromJson(j as Json),
      ];

  Future<DocumentDetail> detail(String id) async =>
      DocumentDetail.fromJson(_json(await _read(_uri('/templates/${Uri.encodeComponent(id)}'))) as Json);

  Future<DocumentChecklist> checklist(String id, {String province = 'punjab'}) async => DocumentChecklist.fromJson(
        _json(await _read(_uri('/templates/${Uri.encodeComponent(id)}/checklist', {'province': province}))) as Json,
      );

  /// One message to the document assistant (D-462): is a document asked for, which, and what does this message fill?
  Future<DocumentAssist> assist(String message, {String? templateId, DocumentAssist? so, Duration? timeout}) async {
    final response = await _send(
      () => _client.post(
        _uri('/assist'),
        headers: const {'Content-Type': 'application/json'},
        body: jsonEncode({
          'message': message,
          if (templateId != null) 'template_id': templateId,
          if (so != null) ...{
            'values': so.values,
            'asked': [for (final f in so.ask) f.key],
            'skipped': so.skipped,
          },
        }),
      ),
      timeout: timeout ?? const Duration(seconds: 40),
    );
    if (response.statusCode != 200) throw _failure(response);
    return DocumentAssist.fromJson(_json(response) as Json);
  }

  /// Fills a template and returns the file. The values are sent once, in the body, and kept nowhere.
  Future<Uint8List> render(
    String id,
    Map<String, Object> values, {
    DocumentFormat format = DocumentFormat.docx,
    bool estampMargin = false,
    num? topMarginMm,
    String? paperSize,
  }) async {
    final response = await _send(
      () => _client.post(
        _uri('/templates/${Uri.encodeComponent(id)}/render', {'format': format.name}),
        headers: const {'Content-Type': 'application/json'},
        body: _fill(values, estampMargin, topMarginMm, paperSize),
      ),
      timeout: format == DocumentFormat.pdf ? const Duration(seconds: 120) : const Duration(seconds: 40),
    );
    if (response.statusCode != 200) throw _failure(response);
    return response.bodyBytes;
  }

  /// The filled document as page images, to read before downloading.
  Future<DocumentPreview> preview(
    String id,
    Map<String, Object> values, {
    bool estampMargin = false,
    num? topMarginMm,
    String? paperSize,
  }) async {
    final response = await _send(
      () => _client.post(
        _uri('/templates/${Uri.encodeComponent(id)}/preview'),
        headers: const {'Content-Type': 'application/json'},
        body: _fill(values, estampMargin, topMarginMm, paperSize),
      ),
      timeout: const Duration(seconds: 120),
    );
    if (response.statusCode != 200) throw _failure(response);
    return DocumentPreview.fromJson(_json(response) as Json);
  }

  String _fill(Map<String, Object> values, bool estampMargin, num? topMarginMm, String? paperSize) => jsonEncode({
        'values': values,
        'estamp_margin': estampMargin,
        if (estampMargin && topMarginMm != null) 'top_margin_mm': topMarginMm,
        if (paperSize != null) 'paper_size': paperSize,
      });

  // -- management: every call carries the token, which is typed by the person who manages the templates --------

  Map<String, String> _auth(String token) => {tokenHeader: token};

  Future<List<ManagedDocument>> adminTemplates(String token) async => [
        for (final j in _json(await _read(_uri('/admin/templates'), headers: _auth(token))) as List)
          ManagedDocument.fromJson(j as Json),
      ];

  /// Uploads a .docx or .zip package. [metadata] describes a bare .docx (title, category, document_kind ...).
  Future<UploadResult> upload(
    String token,
    String fileName,
    Uint8List bytes, {
    Map<String, Object?> metadata = const {},
    bool replace = false,
  }) async {
    final request = http.MultipartRequest('POST', _uri('/admin/templates'))
      ..headers.addAll(_auth(token))
      ..fields['replace'] = replace ? 'true' : 'false'
      ..files.add(http.MultipartFile.fromBytes('file', bytes, filename: fileName));
    if (metadata.isNotEmpty) request.fields['metadata'] = jsonEncode(metadata);
    final response = await _send(
      () async => http.Response.fromStream(await _client.send(request)),
      timeout: const Duration(seconds: 60),
    );
    if (response.statusCode != 200) throw _failure(response);
    return UploadResult.fromJson(_json(response) as Json);
  }

  Future<ManagedDocument> review(String token, String id, String status, {String? reviewer, String? note}) async {
    final response = await _send(
      () => _client.post(
        _uri('/admin/templates/${Uri.encodeComponent(id)}/review'),
        headers: {..._auth(token), 'Content-Type': 'application/json'},
        body: jsonEncode({'status': status, if (reviewer != null) 'reviewer': reviewer, if (note != null) 'note': note}),
      ),
    );
    if (response.statusCode != 200) throw _failure(response);
    return ManagedDocument.fromJson(_json(response) as Json);
  }

  Future<void> remove(String token, String id) async {
    final response = await _send(
      () => _client.delete(_uri('/admin/templates/${Uri.encodeComponent(id)}'), headers: _auth(token)),
    );
    if (response.statusCode != 204) throw _failure(response);
  }
}
