import 'package:flutter/foundation.dart';

import 'models.dart';
import 'services/agent_service.dart';

class SessionController extends ChangeNotifier {
  SessionController({required this.side, required this.agent});

  final String side;
  final AgentGateway agent;
  final List<Turn> transcript = [];
  int roundIndex = 0;
  bool busy = false;
  bool finished = false;
  bool scoreLoading = false;
  String? error;
  String? banner;
  int? _pendingRound;
  ScorecardResult? scorecard;

  Future<void> checkReadiness() async {
    try {
      final status = await agent.readiness();
      banner = status['mode'] == 'scripted' ? scriptedBanner : null;
      error = status['ready'] == true ? null : status['detail']?.toString();
    } on AgentException catch (failure) {
      error = failure.message;
    }
    notifyListeners();
  }

  Future<void> submit(String value) async {
    final text = value.trim();
    if (text.isEmpty || busy || finished || _pendingRound != null) return;
    transcript.add(Turn('student', text));
    _pendingRound = roundIndex;
    notifyListeners();
    await retry();
  }

  bool _hasPendingStateReply() => transcript.isNotEmpty && transcript.last.speaker == 'state_counsel';

  Future<void> _appendStateReply(int round) async {
    final state = await agent.respond(
      side,
      rounds[round].id,
      'state_v1',
      List.unmodifiable(transcript),
    );
    transcript.add(Turn(state.speaker, state.text));
    banner = state.banner ?? banner;
  }

  Future<void> retry() async {
    if (_pendingRound == null || busy) return;
    final pending = _pendingRound!;
    busy = true;
    error = null;
    notifyListeners();
    try {
      // Every appellant submission receives a packet-bound State reply before the bench responds.
      // On retry, retain an already delivered reply rather than duplicating the opposing advocate.
      if (side == 'appellant' && !_hasPendingStateReply()) {
        await _appendStateReply(pending);
      }
      final judge = await agent.respond(
        side,
        rounds[pending].id,
        'judge_v1',
        List.unmodifiable(transcript),
      );
      transcript.add(Turn(judge.speaker, judge.text));
      banner = judge.banner ?? banner;
      _pendingRound = null;
      if (pending == rounds.length - 1) {
        finished = true;
      } else {
        roundIndex = pending + 1;
      }
    } on AgentException catch (failure) {
      error = failure.message;
    } finally {
      busy = false;
      notifyListeners();
    }
    if (finished) await loadScorecard();
  }

  Future<void> loadScorecard() async {
    if (scoreLoading) return;
    scoreLoading = true;
    error = null;
    notifyListeners();
    try {
      scorecard = await agent.scorecard(side, List.unmodifiable(transcript));
    } on AgentException catch (failure) {
      error = failure.message;
    } finally {
      scoreLoading = false;
      notifyListeners();
    }
  }

  Future<void> retryFailure() => _pendingRound != null
      ? retry()
      : finished
      ? loadScorecard()
      : checkReadiness();

  String hearingRecord() {
    final sideLabel = side == 'appellant' ? 'Appellant' : 'State / Respondent';
    final buffer = StringBuffer()
      ..writeln('NIZAM-E-QANOON — FICTIONAL EDUCATIONAL HEARING RECORD')
      ..writeln('Ahmed Khan v. The State')
      ..writeln('Lahore High Court | Criminal Appeal No. 247/2026')
      ..writeln('Appearance: Counsel for the $sideLabel')
      ..writeln('')
      ..writeln('This is a practice transcript, not an official court record, legal advice, or an order.')
      ..writeln('')
      ..writeln('PROCEEDINGS');
    for (var index = 0; index < transcript.length; index++) {
      final turn = transcript[index];
      final speaker = switch (turn.speaker) {
        'student' => 'COUNSEL',
        'judge' => 'THE COURT',
        'state_counsel' => 'STATE COUNSEL',
        _ => turn.speaker.toUpperCase(),
      };
      buffer
        ..writeln('${index + 1}. $speaker')
        ..writeln(turn.text)
        ..writeln('');
    }
    if (scorecard != null) {
      buffer.writeln('FORMATIVE SCORECARD');
      for (final item in scorecard!.items) {
        buffer
          ..writeln('- Issue: ${item.issue}')
          ..writeln('  Packet reference: ${item.reference}')
          ..writeln('  Feedback: ${item.explanation}')
          ..writeln('  Try next: ${item.improvement}');
      }
      buffer.writeln('ADVOCACY RUBRIC');
      for (final item in scorecard!.rubric) {
        buffer.writeln('- ${item.criterion}: ${item.score}/5 — ${item.explanation}');
        buffer.writeln('  Next: ${item.nextStep}');
      }
    }
    return buffer.toString().trimRight();
  }

}
