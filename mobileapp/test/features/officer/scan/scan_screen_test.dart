import 'package:dscc_erickshaw/core/models/me.dart';
import 'package:dscc_erickshaw/features/auth/auth_controller.dart';
import 'package:dscc_erickshaw/features/officer/scan/camera_view.dart';
import 'package:dscc_erickshaw/features/officer/scan/recent_scans.dart';
import 'package:dscc_erickshaw/features/officer/scan/scan_controller.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import '../../../core/api/fake_server.dart';
import '../../../helpers.dart';
import 'fakes.dart';

const _scanner = AuthSignedIn(
  Me(userType: 'STAFF', id: 'o-1', flags: MeFlags(canScan: true)),
);

void main() {
  late FakeServer server;
  void Function(String)? camera;

  setUp(() {
    camera = null;
    server = FakeServer(
      (options) => options.path.startsWith('mobile/profile/')
          ? FakeReply(404, {'message_bn': 'নেই'})
          : FakeReply(200, plate()),
    );
  });

  Future<dynamic> open(WidgetTester tester, {AuthState auth = _scanner}) =>
      pumpApp(
        tester,
        location: '/o/scan',
        auth: auth,
        overrides: [
          serverOverride(server),
          cameraBuilderProvider.overrideWithValue((onCode) {
            camera = onCode;
            return const SizedBox.expand();
          }),
        ],
      );

  testWidgets('one detection, one call, then the profile header', (
    tester,
  ) async {
    final container = await open(tester);

    camera!('https://spectrumbd.net/erickshaw/officer/q/$token');
    camera!('https://spectrumbd.net/erickshaw/officer/q/$token');
    await tester.pumpAndSettle();

    final scans = server.requests.where((r) => r.path == 'mobile/scan/');
    expect(scans.single.data, {'qr': token});
    expect(find.text('ঢাকা দক্ষিণ-ক ১২-৩৪৫৬'), findsOneWidget);
    expect(find.text('সচল'), findsOneWidget);
    expect(container.read(recentScansProvider).single.id, 'v-1');

    await tester.tap(find.byType(BackButton));
    await tester.pumpAndSettle();
    expect(container.read(scanProvider), isA<ScanReady>());
  });

  testWidgets('a typed token opens the record', (tester) async {
    await open(tester);

    await tester.tap(find.text('টোকেন লিখুন'));
    await tester.pumpAndSettle();
    await tester.enterText(find.byType(TextField), token);
    await tester.tap(find.text('খুলুন'));
    await tester.pumpAndSettle();

    expect(find.text('ঢাকা দক্ষিণ-ক ১২-৩৪৫৬'), findsOneWidget);
  });

  testWidgets('a refusal shows the server words and scans again', (
    tester,
  ) async {
    server = FakeServer(
      (_) => FakeReply(410, {
        'code': 'REVOKED_QR',
        'message_bn': 'এই কিউআর কোডটি বাতিল করা হয়েছে।',
      }),
    );
    final container = await open(tester);

    camera!(token);
    await tester.pumpAndSettle();
    expect(find.text('এই কিউআর কোডটি বাতিল করা হয়েছে।'), findsOneWidget);

    await tester.tap(find.text('আবার স্ক্যান করুন'));
    await tester.pumpAndSettle();
    expect(container.read(scanProvider), isA<ScanReady>());
  });

  testWidgets('another kind of code is not sent to the server', (tester) async {
    await open(tester);

    camera!('https://example.com/menu');
    await tester.pumpAndSettle();

    expect(find.text('এটি এই সিস্টেমের কিউআর কোড নয়।'), findsOneWidget);
    expect(server.requests, isEmpty);
  });

  testWidgets('without the permission there is no camera', (tester) async {
    await open(
      tester,
      auth: const AuthSignedIn(Me(userType: 'STAFF', id: 'o-2')),
    );

    expect(camera, isNull);
    expect(find.text('এই কাজের অনুমতি আপনার নেই।'), findsOneWidget);
  });

  testWidgets('the camera is released on another tab', (tester) async {
    await open(tester);
    expect(camera, isNotNull);

    await tester.tap(find.text('হোম'));
    await tester.pumpAndSettle();
    camera = null;
    await tester.pump();

    expect(camera, isNull);
  });

  testWidgets('a refused camera explains and opens the settings', (
    tester,
  ) async {
    var opened = 0;
    var retried = 0;
    await tester.pumpWidget(
      localized(
        CameraProblem(
          denied: true,
          onRetry: () => retried++,
          openSettings: () async {
            opened++;
            return true;
          },
        ),
      ),
    );

    expect(
      find.text('কিউআর স্ক্যান করতে ক্যামেরার অনুমতি দিন।'),
      findsOneWidget,
    );
    await tester.tap(find.text('অ্যাপ সেটিংস খুলুন'));
    await tester.tap(find.text('আবার চেষ্টা করুন'));
    expect((opened, retried), (1, 1));
  });
}
