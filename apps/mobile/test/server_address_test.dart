import 'package:flutter_test/flutter_test.dart';
import 'package:nizam_app/domain/server_address.dart';
import 'package:nizam_app/main.dart';

void main() {
  test('https anywhere; plain http only to this phone or the same private network (D-467)', () {
    for (final ok in ['https://api.example.pk', 'http://10.0.2.2:8080', 'http://172.22.238.56:8080', 'http://192.168.1.4:8080', 'http://localhost:8080', 'http://127.0.0.1']) {
      expect(serverAddressAllowed(ok), isTrue, reason: ok);
    }
    for (final no in ['http://api.example.pk', 'http://8.8.8.8:8080', 'http://172.32.0.1', 'http://10.evil.pk', 'http://192.168.1.4.evil.pk', 'http://10.1.2.999', 'ftp://10.0.0.1', '', 'nonsense']) {
      expect(serverAddressAllowed(no), isFalse, reason: no);
    }
  });

  testWidgets('a build pointed at an unprotected public server says so and opens nothing', (tester) async {
    await tester.pumpWidget(const UnprotectedServer(address: 'http://api.example.pk'));
    expect(find.textContaining('not protected'), findsOneWidget);
  });
}
