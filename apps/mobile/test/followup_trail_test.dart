import 'dart:convert';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:nizam_app/data/library_repository.dart';
import 'package:nizam_app/presentation/answer_view.dart';
import 'package:nizam_app/presentation/chat.dart';
import 'package:nizam_app/presentation/trail_sheet.dart';

/// D-361 (C1) and D-362 (C3): a follow-up sends only what the reader asked and said; an "It depends on" question is
/// answerable from its chip; the trail sheet says how the reply was found, line by line from the server's trail.
void main() {
  test('a follow-up exchange sends the question it follows and the facts, and a fresh one sends nothing', () async {
    final sent = <Map<String, dynamic>>[];
    final client = MockClient.streaming((req, body) async {
      sent.add(jsonDecode(utf8.decode(await body.toBytes())) as Map<String, dynamic>);
      return http.StreamedResponse(Stream.value(utf8.encode('event: answer\ndata: {"outcome": "abstained"}\n\n')), 200);
    });
    final repo = LibraryRepository(client, 'http://x');
    final ex = ChatExchange('What if he is an officer?', 'punjab', previous: 'Punishment for bribery?',
        facts: const [{'question': 'Who received it?', 'answer': 'a clerk'}]);
    await repo.answerStream(ex.question, '2026-12-14', territory: ex.territory, followUp: ex.followUp).toList();
    await repo.answerStream('Punishment for theft?', '2026-12-14',
        followUp: ChatExchange('Punishment for theft?', '').followUp).toList();
    expect(sent[0]['follow_up'], {
      'previous': 'Punishment for bribery?',
      'facts': [{'question': 'Who received it?', 'answer': 'a clerk'}],
    });
    expect(sent[1].containsKey('follow_up'), isFalse);
  });

  testWidgets('an "It depends on" question is a chip the reader can answer', (t) async {
    String? asked;
    await t.pumpWidget(MaterialApp(
        home: Scaffold(
            body: SingleChildScrollView(
                child: AnswerBody(const {
      'outcome': 'answer', 'scope': {'as_of': '2026-12-14'}, 'mode': {}, 'blocks': [], 'citations': {},
      'missing_facts': [{'id': 'F1', 'question': 'Who received the payment?'}], 'conflicts': [], 'disclaimer': 'x',
    }, onAnswerFact: (q) => asked = q)))));
    await t.tap(find.text('Who received the payment?'));
    expect(asked, 'Who received the payment?');
  });

  test('the trail sheet reads the trail line by line', () {
    final lines = trailLines({
      'scope': {'as_of': '2026-12-14', 'territory': 'punjab', 'all_areas': false},
      'trail': {
        'route': 'precedent', 'route_why': 'judgments_on', 'follow_up': true,
        'law': {'decision': 'pass', 'p': 0.91, 'threshold': 0.62, 'exact_citation': false},
        'used': [{'citation': 'PPC, s. 161', 'role': 'governing'}],
        'left_out': [{'why': 'too long to fit with the rest', 'count': 2}],
        'precedent': {'outcome': 'joined', 'judgments': 2, 'coverage': ['LHC, 2010-2026']},
        'request_id': 'answer:abc',
      },
    }).map((l) => l.text).toList();
    expect(lines, containsAll([
      'The law as it stood on 2026-12-14, for punjab.',
      'Answered from judgments first, because the question asks for judgments.',
      'Passed: the sections found scored 91% against a bar of 62%.',
      'PPC, s. 161 (governing)',
      '2: too long to fit with the rest',
      '2 passed the check and are shown with the answer.',
      'Searched: LHC, 2010-2026',
      'Record: answer:abc',
    ]));
    expect(lines.any((l) => l.startsWith('Asked as a follow-up')), isTrue);
  });

  test('an abstention\'s trail says nothing was written', () {
    final lines = trailLines({
      'scope': {'as_of': '2026-12-14', 'all_areas': true},
      'trail': {'route': 'law', 'law': {'decision': 'abstain', 'code': 'INSUFFICIENT_EVIDENCE', 'stage': 'threshold',
          'p': 0.2, 'threshold': 0.62}},
    }).map((l) => l.text).toList();
    expect(lines, contains('The law as it stood on 2026-12-14, for every area (none chosen).'));
    expect(lines.any((l) => l.startsWith('Not passed (INSUFFICIENT_EVIDENCE, at threshold)') && l.endsWith('Nothing was written from them.')),
        isTrue);
  });

  test('D-366: the time each step took is shown, from the server\'s clock', () {
    final lines = trailLines({
      'scope': {'as_of': '2026-12-15'},
      'trail': {
        'route': 'law',
        'law': {'decision': 'pass', 'mode': 'gpu-nf4', 'p': 0.9, 'threshold': 0.66},
        'timing_ms': {'retrieve': 14210, 'precedent': 31050, 'write_and_check': 48120, 'total': 93380},
      }
    }).map((l) => l.text).toList();
    expect(lines, contains('searching the law 14.2 s; the judgments 31.1 s; writing and checking 48.1 s'));
    expect(lines, contains('In all 93.4 s.'));
  });
}
