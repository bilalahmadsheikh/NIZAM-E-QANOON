import 'dart:async';
import 'dart:convert';
import 'dart:io';

import '../models.dart';

const defaultBaseUrl = String.fromEnvironment(
  'NQ_BASE_URL',
  defaultValue: 'http://127.0.0.1:8100',
);
const scriptedBanner = 'SCRIPTED DEMONSTRATION - NOT LIVE AI';
const responseTimeoutSeconds = int.fromEnvironment(
  'NQ_RESPONSE_TIMEOUT_SECONDS',
  defaultValue: 700,
);

class AgentException implements Exception {
  AgentException(this.message);
  final String message;
  @override
  String toString() => message;
}

abstract class AgentGateway {
  Future<Map<String, dynamic>> readiness();
  Future<AgentResult> respond(
    String side,
    String round,
    String prompt,
    List<Turn> transcript,
  );
  Future<ScorecardResult> scorecard(String side, List<Turn> transcript);
}

class AgentService implements AgentGateway {
  AgentService({this.baseUrl = defaultBaseUrl, HttpClient? client})
    : _client = client ?? HttpClient();
  final String baseUrl;
  final HttpClient _client;

  Future<Map<String, dynamic>> _request(
    String method,
    String path, [
    Object? body,
  ]) async {
    try {
      final request = await _client
          .openUrl(method, Uri.parse('$baseUrl$path'))
          .timeout(const Duration(seconds: 5));
      request.headers.contentType = ContentType.json;
      if (body != null) request.write(jsonEncode(body));
      final response = await request.close().timeout(
        const Duration(seconds: responseTimeoutSeconds),
      );
      final text = await utf8.decoder.bind(response).join();
      final decoded = text.isEmpty
          ? <String, dynamic>{}
          : jsonDecode(text) as Map<String, dynamic>;
      if (response.statusCode < 200 || response.statusCode >= 300) {
        throw AgentException(
          decoded['detail']?.toString() ??
              'Service returned ${response.statusCode}.',
        );
      }
      return decoded;
    } on AgentException {
      rethrow;
    } on TimeoutException {
      throw AgentException(
        'The courtroom service timed out. Your transcript is safe; retry when ready.',
      );
    } on Object catch (error) {
      throw AgentException('The courtroom service is unavailable: $error');
    }
  }

  Map<String, dynamic> _body(
    String side,
    String round,
    String prompt,
    List<Turn> transcript,
  ) => {
    'case_id': 'ahmed_appeal',
    'user_side': side,
    'round': round,
    'prompt_version': prompt,
    'transcript': transcript.map((turn) => turn.toJson()).toList(),
  };

  @override
  Future<Map<String, dynamic>> readiness() => _request('GET', '/ready');

  @override
  Future<AgentResult> respond(
    String side,
    String round,
    String prompt,
    List<Turn> transcript,
  ) async {
    try {
      final data = await _request(
        'POST',
        '/session/respond',
        _body(side, round, prompt, transcript),
      );
      return AgentResult(
        speaker: data['speaker'] as String,
        text: data['text'] as String,
        banner: data['banner'] as String?,
      );
    } on AgentException {
      rethrow;
    } on Object catch (error) {
      throw AgentException(
        'The courtroom service returned an invalid response: $error',
      );
    }
  }

  @override
  Future<ScorecardResult> scorecard(
    String side,
    List<Turn> transcript,
  ) async {
    try {
      final data = await _request(
        'POST',
        '/session/scorecard',
        _body(side, 'closing_order', 'judge_v1', transcript),
      );
      final items = (data['items'] as List<dynamic>)
          .cast<Map<String, dynamic>>()
          .map(
            (item) => FeedbackItem(
              quote: item['transcript_quote'] as String,
              issue: item['issue'] as String,
              explanation: item['explanation'] as String,
              reference: item['reference_id'] as String,
              improvement: item['improvement'] as String,
            ),
          )
          .toList();
      final rubric = (data['rubric'] as List<dynamic>)
          .cast<Map<String, dynamic>>()
          .map((item) => RubricItem(
                criterion: item['criterion'] as String,
                score: item['score'] as int,
                explanation: item['explanation'] as String,
                nextStep: item['next_step'] as String,
              ))
          .toList();
      return ScorecardResult(items: items, rubric: rubric);
    } on AgentException {
      rethrow;
    } on Object catch (error) {
      throw AgentException(
        'The courtroom service returned an invalid scorecard: $error',
      );
    }
  }
}
