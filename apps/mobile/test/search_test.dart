import 'dart:async';
import 'dart:convert';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:nizam_app/data/library_repository.dart';
import 'package:nizam_app/main.dart';
import 'package:nizam_app/state/library_state.dart';

/// The header's search (D-468): each side is shown as it comes back, a side that is down says so without hiding the other, and the
/// way to an answer in words is Ask Nizam.
void main() {
  Future<ProviderContainer> open(WidgetTester t, MockClientHandler answer) async {
    t.view.physicalSize = const Size(412, 1400);
    t.view.devicePixelRatio = 1;
    addTearDown(t.view.reset);
    final c = ProviderContainer(
        overrides: [repositoryProvider.overrideWithValue(LibraryRepository(MockClient(answer), 'http://fixture.invalid'))]);
    await t.pumpWidget(UncontrolledProviderScope(container: c, child: const NizamApp()));
    c.read(routerProvider).go('/search');
    await t.pump();
    await t.pump(const Duration(milliseconds: 400));
    return c;
  }

  testWidgets('one side down is said at once while the other is still looked for', (t) async {
    final laws = Completer<http.Response>();
    final asked = <String>[];
    await open(t, (r) {
      asked.add('${r.method} ${r.url.path}');
      if (r.url.path.endsWith('/v1/search')) return laws.future;
      return Future.value(http.Response(
          jsonEncode({'detail': {'code': 'MODELS_UNAVAILABLE', 'message': 'The models are down, so no answer can be given now.'}}), 503));
    });
    expect(find.textContaining('BM25'), findsNothing);
    await t.enterText(find.byType(TextField), 'khula');
    await t.testTextInput.receiveAction(TextInputAction.search);
    await t.pump();
    await t.pump(const Duration(milliseconds: 100));
    expect(asked.where((a) => a.contains('search')).length, 2);
    expect(find.textContaining('The models are down'), findsOneWidget); // judgments, before the laws have answered
    expect(find.text('Ask Nizam this'), findsOneWidget);
    laws.complete(http.Response('{"detail":"fixture"}', 500));
    await t.pump();
    await t.pump(const Duration(milliseconds: 100));
    expect(t.takeException(), isNull);
    await t.tap(find.byTooltip('Clear the search'));
    await t.pump();
    expect(find.text('Ask Nizam this'), findsNothing); // cleared: nothing of the last search is left on the page
    await t.pump(const Duration(seconds: 30));
  });
}
