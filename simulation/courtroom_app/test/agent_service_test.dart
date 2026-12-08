import 'dart:convert';
import 'dart:io';

import 'package:courtroom_app/models.dart';
import 'package:courtroom_app/services/agent_service.dart';
import 'package:flutter_test/flutter_test.dart';

Future<T> withJsonServer<T>(
  Future<void> Function(HttpRequest request) handler,
  Future<T> Function(String baseUrl) operation,
) async {
  final server = await HttpServer.bind(InternetAddress.loopbackIPv4, 0);
  server.listen(handler);
  try {
    return await operation('http://${server.address.address}:${server.port}');
  } finally {
    await server.close(force: true);
  }
}

void jsonResponse(HttpRequest request, int status, Object body) {
  request.response
    ..statusCode = status
    ..headers.contentType = ContentType.json
    ..write(jsonEncode(body))
    ..close();
}

void main() {
  test('measured-hardware response timeout remains bounded and sufficient', () {
    expect(responseTimeoutSeconds, 700);
  });

  test(
    'respond sends the typed transcript contract and maps live output',
    () async {
      late Map<String, dynamic> received;
      final result = await withJsonServer(
        (request) async {
          received = jsonDecode(await utf8.decoder.bind(request).join());
          jsonResponse(request, 200, {
            'speaker': 'judge',
            'text': 'Counsel, address the missing link?',
            'banner': null,
          });
        },
        (baseUrl) => AgentService(baseUrl: baseUrl).respond(
          'appellant',
          'grounds',
          'judge_v1',
          const [Turn('student', 'The CDR is broad-area only.')],
        ),
      );
      expect(result.speaker, 'judge');
      expect(result.text, 'Counsel, address the missing link?');
      expect(received, {
        'case_id': 'ahmed_appeal',
        'user_side': 'appellant',
        'round': 'grounds',
        'prompt_version': 'judge_v1',
        'transcript': [
          {'speaker': 'student', 'text': 'The CDR is broad-area only.'},
        ],
      });
    },
  );

  test(
    'non-success response exposes backend detail without fallback',
    () async {
      await expectLater(
        withJsonServer(
          (request) async =>
              jsonResponse(request, 503, {'detail': 'model missing'}),
          (baseUrl) => AgentService(baseUrl: baseUrl).respond(
            'appellant',
            'opening',
            'judge_v1',
            const [Turn('student', 'May it please the Court.')],
          ),
        ),
        throwsA(
          isA<AgentException>().having(
            (error) => error.message,
            'message',
            'model missing',
          ),
        ),
      );
    },
  );

  test(
    'invalid live schema is reported as invalid rather than substituted',
    () async {
      await expectLater(
        withJsonServer(
          (request) async => jsonResponse(request, 200, {'speaker': 'judge'}),
          (baseUrl) => AgentService(baseUrl: baseUrl).respond(
            'appellant',
            'opening',
            'judge_v1',
            const [Turn('student', 'May it please the Court.')],
          ),
        ),
        throwsA(
          isA<AgentException>().having(
            (error) => error.message,
            'message',
            contains('invalid response'),
          ),
        ),
      );
    },
  );

  test('scorecard maps all required transcript-grounded fields', () async {
    final items = await withJsonServer(
      (request) async => jsonResponse(request, 200, {
        'items': [
          {
            'transcript_quote': 'The CDR is broad-area only.',
            'issue': 'chain',
            'explanation': 'The record does not place Ahmed inside the office.',
            'reference_id': 'record.cdr',
            'improvement': 'Connect that limitation to the missing-link test.',
          },
        ],
        'rubric': [
          for (final criterion in ['clarity', 'authorities', 'rebuttal', 'courtroom_manner', 'structure'])
            {'criterion': criterion, 'score': 3, 'explanation': 'Developing.', 'next_step': 'Practise.'},
        ],
      }),
      (baseUrl) => AgentService(baseUrl: baseUrl).scorecard('appellant', const [
        Turn('student', 'The CDR is broad-area only.'),
      ]),
    );
    expect(items.items, hasLength(1));
    expect(items.items.single.quote, 'The CDR is broad-area only.');
    expect(items.items.single.reference, 'record.cdr');
    expect(items.rubric, hasLength(5));
    expect(
      items.items.single.improvement,
      'Connect that limitation to the missing-link test.',
    );
  });
}
