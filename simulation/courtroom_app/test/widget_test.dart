import 'package:courtroom_app/main.dart';
import 'package:courtroom_app/models.dart';
import 'package:courtroom_app/services/agent_service.dart';
import 'package:courtroom_app/session_controller.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

class FakeAgent implements AgentGateway {
  int stateCalls = 0;

  @override
  Future<Map<String, dynamic>> readiness() async => {
    'ready': true,
    'mode': 'live',
  };

  @override
  Future<AgentResult> respond(
    String side,
    String round,
    String prompt,
    List<Turn> transcript,
  ) async {
    if (prompt == 'state_v1') stateCalls++;
    return AgentResult(
      speaker: prompt == 'state_v1' ? 'state_counsel' : 'judge',
      text: '$prompt response',
    );
  }

  @override
  Future<ScorecardResult> scorecard(
    String side,
    List<Turn> transcript,
  ) async => ScorecardResult(items: [
    FeedbackItem(
      quote: transcript.first.text,
      issue: 'Issue',
      explanation: 'Explanation',
      reference: 'SC-NAVEED-2021',
      improvement: 'Improve',
    ),
  ], rubric: const [
    RubricItem(criterion: 'clarity', score: 3, explanation: 'Developing.', nextStep: 'Practise.'),
    RubricItem(criterion: 'authorities', score: 3, explanation: 'Developing.', nextStep: 'Practise.'),
    RubricItem(criterion: 'rebuttal', score: 3, explanation: 'Developing.', nextStep: 'Practise.'),
    RubricItem(criterion: 'courtroom_manner', score: 3, explanation: 'Developing.', nextStep: 'Practise.'),
    RubricItem(criterion: 'structure', score: 3, explanation: 'Developing.', nextStep: 'Practise.'),
  ]);
}

class PartialFailureAgent extends FakeAgent {
  var failJudgeOnce = true;

  @override
  Future<AgentResult> respond(
    String side,
    String round,
    String prompt,
    List<Turn> transcript,
  ) async {
    if (prompt == 'judge_v1' && round == 'response_rebuttal' && failJudgeOnce) {
      failJudgeOnce = false;
      throw AgentException('judge unavailable');
    }
    return super.respond(side, round, prompt, transcript);
  }
}

class StateOpeningFailureAgent extends FakeAgent {
  var failStateOnce = true;

  @override
  Future<AgentResult> respond(
    String side,
    String round,
    String prompt,
    List<Turn> transcript,
  ) async {
    if (prompt == 'state_v1' && failStateOnce) {
      failStateOnce = false;
      stateCalls++;
      throw AgentException('state unavailable');
    }
    return super.respond(side, round, prompt, transcript);
  }
}

class UnavailableAgent extends FakeAgent {
  int readinessCalls = 0;

  @override
  Future<Map<String, dynamic>> readiness() async {
    readinessCalls++;
    return {'ready': false, 'mode': 'live', 'detail': 'model missing'};
  }
}

void main() {
  testWidgets('case selection is explicitly appellate', (tester) async {
    await tester.pumpWidget(CourtroomApp(agent: FakeAgent()));
    expect(find.text('Ahmed Khan v. The State'), findsOneWidget);
    await tester.drag(find.byType(ListView), const Offset(0, -700));
    await tester.pumpAndSettle();
    expect(find.text('Counsel for the Appellant'), findsOneWidget);
    expect(find.textContaining('cross-examination'), findsOneWidget);
    expect(find.textContaining('not legal advice'), findsOneWidget);
  });

  test(
    'five appellate rounds give the appellant a State reply before every bench reply',
    () async {
      final agent = FakeAgent();
      final session = SessionController(side: 'appellant', agent: agent);
      for (var round = 0; round < rounds.length; round++) {
        await session.submit('Student submission ${round + 1}');
      }
      expect(session.finished, isTrue);
      expect(agent.stateCalls, 5);
      expect(
        session.transcript.where((turn) => turn.speaker == 'student'),
        hasLength(5),
      );
      expect(session.scorecard!.items, hasLength(1));
      expect(session.scorecard!.rubric, hasLength(5));
      for (var round = 0; round < rounds.length; round++) {
        final first = round * 3;
        expect(
          [session.transcript[first].speaker, session.transcript[first + 1].speaker, session.transcript[first + 2].speaker],
          ['student', 'state_counsel', 'judge'],
        );
      }
    },
  );

  test(
    'State-side user completes all five rounds without AI State counsel',
    () async {
      final agent = FakeAgent();
      final session = SessionController(side: 'state', agent: agent);
      for (var round = 0; round < rounds.length; round++) {
        await session.submit('State submission ${round + 1}');
      }
      expect(session.finished, isTrue);
      expect(agent.stateCalls, 0);
      expect(session.scorecard!.items, hasLength(1));
    },
  );

  test('hearing record preserves the transcript and labels its educational scope', () async {
    final session = SessionController(side: 'appellant', agent: FakeAgent());
    await session.submit('May it please the Court, the CDR is broad-area only.');
    final record = session.hearingRecord();
    expect(record, contains('FICTIONAL EDUCATIONAL HEARING RECORD'));
    expect(record, contains('not an official court record'));
    expect(record, contains('COUNSEL'));
    expect(record, contains('THE COURT'));
    expect(record, contains('the CDR is broad-area only'));
  });

  test(
    'failed State reply is retryable before the judge responds',
    () async {
      final agent = StateOpeningFailureAgent();
      final session = SessionController(side: 'appellant', agent: agent);
      for (var round = 0; round < 3; round++) {
        await session.submit('Student submission ${round + 1}');
      }
      expect(session.roundIndex, 0);
      expect(session.error, 'state unavailable');
      expect(agent.stateCalls, 1);
      await session.submit('Premature second submission');
      expect(
        session.transcript.where((turn) => turn.speaker == 'student'),
        hasLength(1),
      );
      await session.retryFailure();
      expect(session.error, isNull);
      expect(agent.stateCalls, 2);
      expect(
        session.transcript.where((turn) => turn.speaker == 'state_counsel'),
        hasLength(1),
      );
    },
  );

  test(
    'retry after partial round-four failure does not duplicate State response',
    () async {
      final agent = PartialFailureAgent();
      final session = SessionController(side: 'appellant', agent: agent);
      for (var round = 0; round < 3; round++) {
        await session.submit('Student submission ${round + 1}');
      }
      await session.submit('Rebuttal');
      expect(session.error, 'judge unavailable');
      expect(agent.stateCalls, 4);
      await session.retry();
      expect(agent.stateCalls, 4);
      expect(
        session.transcript.where((turn) => turn.speaker == 'state_counsel'),
        hasLength(4),
      );
      expect(session.roundIndex, 4);
    },
  );

  testWidgets('readiness failure is visible and retryable', (tester) async {
    final agent = UnavailableAgent();
    await tester.pumpWidget(
      MaterialApp(
        home: SessionScreen(side: 'appellant', agent: agent),
      ),
    );
    await tester.pumpAndSettle();
    expect(
      find.textContaining('LIVE MODEL UNAVAILABLE - model missing'),
      findsOneWidget,
    );
    await tester.tap(find.widgetWithText(TextButton, 'Retry'));
    await tester.pumpAndSettle();
    expect(agent.readinessCalls, 2);
  });
}
