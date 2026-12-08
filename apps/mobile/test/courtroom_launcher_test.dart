import 'package:flutter_test/flutter_test.dart';
import 'package:nizam_app/data/courtroom_launcher.dart';

void main() {
  final messenger = TestWidgetsFlutterBinding.ensureInitialized().defaultBinaryMessenger;

  test('reports whether the courtroom app opened', () async {
    messenger.setMockMethodCallHandler(courtroomChannel, (_) async => true);
    expect(await openCourtroom(), isTrue);
    messenger.setMockMethodCallHandler(courtroomChannel, (_) async => false);
    expect(await openCourtroom(), isFalse);
  });

  test('is false where nothing can open it', () async {
    messenger.setMockMethodCallHandler(courtroomChannel, null);
    expect(await openCourtroom(), isFalse);
  });
}
