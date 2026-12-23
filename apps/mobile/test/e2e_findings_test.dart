import 'package:flutter_test/flutter_test.dart';
import 'package:nizam_app/presentation/answer_view.dart';
import 'package:nizam_app/presentation/nomosphere.dart';

/// D-417: the app findings of the end-to-end check of 23 Dec 2026 (docs/E2E-CHECK-2026-12-23.md, findings 8, 11, 12).
void main() {
  test('finding 11: the area already asked for is not offered again', () {
    expect(otherAreas('punjab').map((e) => e.key), isNot(contains('punjab')));
    expect(otherAreas('punjab').length, answerTerritories.length - 1);
    expect(otherAreas(null).length, answerTerritories.length);
  });

  test('finding 8: two places\' copies of one section each say whose text they are', () {
    final fed = {'citation': 'PAKISTAN PENAL CODE, 1860, s. 302', 'heading': 'Punishment of qatl-i-amd', 'jurisdiction': 'fed'};
    final pb = {'citation': 'Pakistan Penal Code, s. 302', 'heading': 'Punishment of qatl-i-amd', 'jurisdiction': 'punjab'};
    final other = {'citation': 'PAKISTAN PENAL CODE, 1860, s. 300', 'heading': 'Qatl-e-amd', 'jurisdiction': 'fed'};
    expect(copyPlace(fed, [fed, pb, other]), 'Federal text');
    expect(copyPlace(pb, [fed, pb, other]), "Punjab's own text");
    expect(copyPlace(other, [fed, pb, other]), isNull);           // no copy listed beside it: nothing added
    expect(copyPlace(fed, [fed, other]), isNull);
  });

  test('finding 12: a cited authority is shown by its title, never its key', () {
    const text = 'Naveed Ahmed v. The State\n302. Punishment: "Whoever ..."\nQuoted from the corpus. Check the official source.';
    expect(citedTitle(text), 'Naveed Ahmed v. The State');
    expect(citedBody(text), startsWith('302. Punishment'));
    expect(citedTitle(text), isNot(contains('SC-NAVEED')));
  });
}
