import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:nizam_app/contracts/library_models.g.dart' as law;
import 'package:nizam_app/presentation/statute_text.dart';

String spansText(List<InlineSpan> spans) => spans.map((s) => (s as TextSpan).text).join();

void main() {
  test('the source dash glyph read as two underscores is shown as a dash', () {
    expect(printedDashes('apply also to any offence committed by__'), 'apply also to any offence committed by—');
    expect(printedDashes('Whoever,__ (a) by words'), 'Whoever,— (a) by words');
    expect(printedDashes('Explanation.__ It does not amount'), 'Explanation.— It does not amount');
  });

  test('a blank to fill in and a single underscore are left as printed', () {
    expect(printedDashes('Name of the accused ________ son of ______'), 'Name of the accused ________ son of ______');
    expect(printedDashes('file_name'), 'file_name');
  });

  test('amendment and omission markers stay raised after the dash is shown', () {
    const style = TextStyle(fontSize: 16);
    final spans = markedSpans('committed by__ 4* * * throughout 5[Pakistan]', style);
    expect(spansText(spans), 'committed by— 4* * * throughout 5[Pakistan]');
    final raised = spans.where((s) => (s as TextSpan).style?.fontFeatures?.isNotEmpty == true).map((s) => (s as TextSpan).text);
    expect(raised, ['4', '5']);
  });

  // D-357 (A6): an answer's quoted words are marked where they stand; the text itself is unchanged
  test('a quote is found across differing whitespace and marked, the text unchanged', () {
    const style = TextStyle(fontSize: 16);
    const text = 'Nothing in this Chapter shall be deemed to prevent a Court from acquitting an accused at any stage';
    final at = text.indexOf('prevent');
    expect(quoteRanges(text, ['prevent  a Court\nfrom acquitting']), [(at, at + 'prevent a Court from acquitting'.length)]);
    final spans = markedSpans(text, style, quotes: ['from acquitting an accused'], mark: Colors.yellow);
    expect(spansText(spans), text);
    final marked = spans.where((s) => (s as TextSpan).style?.backgroundColor == Colors.yellow).map((s) => (s as TextSpan).text);
    expect(marked, ['from acquitting an accused']);
  });

  test('a line inside a longer quote is marked whole; a quote not in the line marks nothing', () {
    expect(quoteRanges('(a) the accused', ['Court may acquit (a) the accused at any stage']), [(0, 15)]);
    expect(quoteRanges('(b) the complainant', ['the accused at any stage']), isEmpty);
    expect(quoteRanges('anything', ['an']), isEmpty);              // shorter than three characters: never a quote
  });

  test('a quote is matched after the dash glyph is shown, beside a raised amendment marker', () {
    const style = TextStyle(fontSize: 16);
    final spans = markedSpans('committed by__ 4* * * throughout 5[Pakistan]', style, quotes: ['throughout'], mark: Colors.yellow);
    expect(spansText(spans), 'committed by— 4* * * throughout 5[Pakistan]');
    expect(spans.where((s) => (s as TextSpan).style?.backgroundColor == Colors.yellow).map((s) => (s as TextSpan).text),
        ['throughout']);
  });

  // D-416: 295 of 934 illustrations open their text with their label as segmented; the label is not printed twice
  testWidgets('an illustration whose text opens with its label shows the label once, the text as held', (tester) async {
    law.UnitNode node(String id, int depth, String kind, String? label, String text, {String? slip}) => law.UnitNode(
        id: id, parent_id: null, kind: kind, label: label, heading: null, marginal_note: null, depth: depth, first_page: 37,
        text_en: text, text_ur: null, text_language: 'en', operation: 'original', survives_repeal: false, print_note: slip);
    const held = 'Illustration A intentionally causes Z\u2019s death, partly by illegally omitting to give Z food.';
    await tester.pumpWidget(MaterialApp(home: Scaffold(body: CustomScrollView(slivers: [StatuteText(size: 16, nodes: [
      node('s', 0, 'section', '36', 'Wherever the causing of a certain effect is an offence.'),
      node('i', 1, 'illustration', 'Illustration', held),
      node('e', 1, 'explanation', 'Explanation', 'It does not matter how the effect is caused.'),
    ])]))));
    expect(find.text('\u2068Illustration\u2069'), findsNothing);
    expect(find.textContaining(held, findRichText: true), findsOneWidget);
    expect(find.text('\u2068Explanation\u2069'), findsOneWidget);   // a label its text does not repeat is printed
    // D-487: a slip of the press is told under the words, which stay as the copy prints them
    const said = 'This copy prints “death for imprisonment for life”; the official text of Punjab Prisons Rules, 1978, s. 175(b) '
        'prints “death or imprisonment for life”.';
    await tester.pumpWidget(MaterialApp(home: Scaffold(body: CustomScrollView(slivers: [StatuteText(size: 16, nodes: [
      node('b', 1, 'clause', 'b', 'punished with death for imprisonment for life as ta\'zir', slip: said),
      node('c', 1, 'clause', 'c', 'punished with imprisonment of either description'),
    ])]))));
    expect(find.textContaining('punished with death for imprisonment for life', findRichText: true), findsOneWidget);
    expect(find.textContaining('Printing slip. This copy prints', findRichText: true), findsOneWidget);
  });

  // D-496: a section one area has dropped says which area, and the Act that did it, which opens
  testWidgets('a unit taken out of the law in one area names the area and the Act', (tester) async {
    var opened = 0;
    Widget note(String effect) => MaterialApp(home: Scaffold(body: AreaNote(
        territory: 'kp', byLaw: 'The KP Code of Civil Procedure (Amendment) Act, 2020', effect: effect, onOpen: () => opened++)));
    await tester.pumpWidget(note('removed'));
    expect(find.textContaining('Not law in Khyber Pakhtunkhwa. It was taken out there by', findRichText: true), findsOneWidget);
    await tester.tap(find.byType(AreaNote));
    expect(opened, 1);
    // D-497: changed there, or more sections there: the words above stay the federation's and the note says so
    await tester.pumpWidget(note('changed'));
    expect(find.textContaining('Changed in Khyber Pakhtunkhwa. These are the federal words;', findRichText: true), findsOneWidget);
    await tester.pumpWidget(note('added_after'));
    expect(find.textContaining('Khyber Pakhtunkhwa adds more here.', findRichText: true), findsOneWidget);
  });
}
