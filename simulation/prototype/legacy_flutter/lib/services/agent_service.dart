import 'dart:convert';
import 'package:http/http.dart' as http;
import '../models/models.dart';

/// HTTP client that talks to the Python voice-agent backend.
/// Default base URL assumes the backend runs locally on port 8000.
class AgentService {
  final String baseUrl;
  AgentService({this.baseUrl = 'http://10.0.2.2:8000'});
  // 10.0.2.2 = host loopback from Android emulator; change for real device.

  Map<String, String> get _headers => {'Content-Type': 'application/json'};

  /// Ask the opponent (Barrister Zara) for a response.
  Future<AgentReply> opponent({
    required String side,
    required int round,
    required String phase,
    required String userArg,
    required String transcript,
  }) async {
    return _post('/agent/opponent', {
      'side': side,
      'round': round,
      'phase': phase,
      'user_arg': userArg,
      'transcript': transcript,
    });
  }

  /// Ask the judge for a response.
  Future<AgentReply> judge({
    required String side,
    required int round,
    required String phase,
    required String userArg,
    String zaraText = '',
    required String transcript,
    bool repeated = false,
  }) async {
    return _post('/agent/judge', {
      'side': side,
      'round': round,
      'phase': phase,
      'user_arg': userArg,
      'zara_text': zaraText,
      'transcript': transcript,
      'repeated': repeated,
    });
  }

  /// Ask a witness a question.
  Future<AgentReply> witness({
    required String side,
    required String question,
    required String history,
    required String witnessId,
    bool intro = false,
  }) async {
    return _post('/agent/witness', {
      'side': side,
      'question': question,
      'history': history,
      'witness_id': witnessId,
      'intro': intro,
    });
  }

  /// Get the verdict.
  Future<VerdictResult> verdict({
    required String side,
    required String transcript,
  }) async {
    final body = await _postRaw('/agent/verdict', {
      'side': side,
      'transcript': transcript,
    });
    return VerdictResult(
      outcome: body['outcome'] ?? 'acquittal',
      text: body['text'] ?? '',
      textUr: body['text_ur'],
    );
  }

  /// Get the scorecard.
  Future<Scorecard> scorecard({
    required String side,
    required String transcript,
  }) async {
    final body = await _postRaw('/agent/scorecard', {
      'side': side,
      'transcript': transcript,
    });
    ScoreItem _si(Map<String, dynamic>? m) =>
        ScoreItem(m?['score'] ?? 0, m?['note'] ?? '');
    return Scorecard(
      legal: _si(body['legal']),
      precedent: _si(body['precedent']),
      persuasion: _si(body['persuasion']),
      procedure: _si(body['procedure']),
      total: body['total'] ?? 0,
      grade: body['grade'] ?? '—',
      overall: body['overall'] ?? '',
      zara: body['zara'] ?? 'Well argued, learned friend.',
    );
  }

  /// Send recorded audio for speech-to-text.
  Future<String> transcribeAudio(List<int> wavBytes) async {
    final uri = Uri.parse('$baseUrl/voice/stt');
    final req = http.MultipartRequest('POST', uri)
      ..files.add(http.MultipartFile.fromBytes('audio', wavBytes,
          filename: 'recording.wav'));
    final res = await req.send();
    final respBody = await res.stream.bytesToString();
    final json = jsonDecode(respBody);
    return json['text'] ?? '';
  }

  /// Fetch TTS audio bytes for a character's line.
  Future<List<int>> synthesize({
    required String text,
    required String voice, // judge | opponent | witness
  }) async {
    final uri = Uri.parse('$baseUrl/voice/tts');
    final res = await http.post(uri,
        headers: _headers,
        body: jsonEncode({'text': text, 'voice': voice}));
    if (res.statusCode == 200) return res.bodyBytes;
    return [];
  }

  // ---- internal helpers ----

  Future<AgentReply> _post(String path, Map<String, dynamic> payload) async {
    final body = await _postRaw(path, payload);
    return AgentReply(
      text: body['text'] ?? '',
      textUr: body['text_ur'],
      expr: body['expr'] ?? 'neutral',
      citations: (body['citations'] as List<dynamic>?)
              ?.map((c) => Citation(
                  c['ref']?.toString() ?? '', c['note']?.toString() ?? ''))
              .toList() ??
          [],
      score: body['score'],
      conceded: body['conceded'] == true,
      audioUrl: body['audio_url'],
    );
  }

  Future<Map<String, dynamic>> _postRaw(
      String path, Map<String, dynamic> payload) async {
    try {
      final uri = Uri.parse('$baseUrl$path');
      final res = await http.post(uri,
          headers: _headers, body: jsonEncode(payload));
      if (res.statusCode == 200) {
        return jsonDecode(res.body) as Map<String, dynamic>;
      }
    } catch (_) {}
    return {};
  }
}

/// Parsed reply from any agent endpoint (judge / opponent / witness).
class AgentReply {
  final String text;
  final String? textUr;
  final String expr;
  final List<Citation> citations;
  final String? score; // Strong | Moderate | Weak (opponent only)
  final bool conceded; // witness only
  final String? audioUrl; // optional pre-rendered TTS URL
  const AgentReply({
    required this.text,
    this.textUr,
    this.expr = 'neutral',
    this.citations = const [],
    this.score,
    this.conceded = false,
    this.audioUrl,
  });
}
