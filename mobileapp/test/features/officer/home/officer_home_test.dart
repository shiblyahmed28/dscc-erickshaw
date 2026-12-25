import 'dart:convert';

import 'package:dscc_erickshaw/core/models/me.dart';
import 'package:dscc_erickshaw/core/theme/app_colors.dart';
import 'package:dscc_erickshaw/features/auth/auth_controller.dart';
import 'package:dscc_erickshaw/features/officer/home/dashboard_repository.dart';
import 'package:dscc_erickshaw/features/officer/scan/recent_scans.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import '../../../core/api/fake_server.dart';
import '../../../helpers.dart';
import '../fakes.dart';
import '../scan/fakes.dart';

const _scanner = Me(
  userType: 'STAFF',
  id: 'o-1',
  nameBn: 'রফিক',
  organisationKind: 'DSCC',
  organisationBn: 'ডিএসসিসি',
  flags: MeFlags(canScan: true),
);

final _scans = jsonEncode([
  for (var n = 1; n <= 4; n++)
    {
      'type': 'vehicle',
      'id': 'v-$n',
      'title_bn': 'প্লেট $n',
      'title_en': 'Plate $n',
      'at': '2026-12-25T10:00:00',
    },
]);

void main() {
  testWidgets('shows the server\'s numbers, the last scans and cases', (
    tester,
  ) async {
    smallPhone(tester);
    final server = FakeServer((_) => FakeReply(200, day()));
    await pumpApp(
      tester,
      location: '/o/home',
      auth: const AuthSignedIn(_scanner),
      prefs: {'${recentScansPrefix}o-1': _scans},
      overrides: [serverOverride(server)],
    );

    expect(server.requests.single.path, 'mobile/dashboard/');
    await tester.scrollUntilVisible(find.text('৳ ১,৫০০'), 100);
    expect(find.text('১২'), findsOneWidget);
    expect(find.text('৩'), findsOneWidget);
    await tester.scrollUntilVisible(find.text('প্লেট 3'), 100);
    expect(find.text('প্লেট 4'), findsNothing);
    expect(tester.takeException(), isNull);
  });

  testWidgets('DSCC is green, police blue; the big button scans', (
    tester,
  ) async {
    final server = FakeServer((_) => FakeReply(200, day()));
    await pumpApp(
      tester,
      location: '/o/home',
      auth: const AuthSignedIn(_scanner),
      overrides: [serverOverride(server)],
    );
    Color? bar() => tester.widget<AppBar>(find.byType(AppBar)).backgroundColor;
    expect(bar(), AppColors.green);

    await tester.tap(find.text('QR স্ক্যান করুন'));
    await tester.pumpAndSettle();
    expect(find.text('স্ক্যান'), findsWidgets);

    await pumpApp(
      tester,
      location: '/o/home',
      overrides: [serverOverride(server)],
    );
    expect(bar(), AppColors.blue);
    // no scan permission: no big button
    expect(find.text('QR স্ক্যান করুন'), findsNothing);
  });

  testWidgets('a failure offers a retry; a refresh asks again', (tester) async {
    var status = 500;
    var cases = 3;
    final server = FakeServer(
      (_) => FakeReply(status, status == 200 ? day(cases: cases) : {}),
    );
    final container = await pumpApp(
      tester,
      location: '/o/home',
      overrides: [serverOverride(server)],
    );
    expect(find.text('আবার চেষ্টা করুন'), findsOneWidget);

    status = 200;
    await tester.tap(find.text('আবার চেষ্টা করুন'));
    await tester.pumpAndSettle();
    expect(find.text('৩'), findsOneWidget);

    cases = 4;
    container.invalidate(dashboardProvider);
    await tester.pumpAndSettle();
    expect(find.text('৪'), findsOneWidget);
  });
}
