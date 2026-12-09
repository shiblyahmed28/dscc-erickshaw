import 'package:dscc_erickshaw/core/api/api_error.dart';
import 'package:dscc_erickshaw/core/config/app_config.dart';
import 'package:dscc_erickshaw/features/settings/server_repository.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:mocktail/mocktail.dart';

import '../../helpers.dart';

class _Repository extends Mock implements ServerRepository {}

Future<void> _tap(WidgetTester tester, String text) async {
  await tester.ensureVisible(find.text(text));
  await tester.tap(find.text(text));
  await tester.pumpAndSettle();
}

void main() {
  late _Repository repository;

  setUp(() => repository = _Repository());

  Future<dynamic> pump(WidgetTester tester, {String flavor = 'local'}) =>
      pumpApp(
        tester,
        location: '/settings/server',
        flavor: flavor,
        overrides: [serverRepositoryProvider.overrideWithValue(repository)],
      );

  testWidgets('a Wi-Fi preset is saved from the typed IP', (tester) async {
    final container = await pump(tester);

    await _tap(tester, 'Wi-Fi');
    await tester.enterText(find.byType(TextField).last, '192.168.1.5');
    await _tap(tester, 'ঠিক আছে');
    await _tap(tester, 'সংরক্ষণ করুন');

    expect(container.read(configProvider), AppConfig.wifi('192.168.1.5'));
  });

  testWidgets('a wrong IP is refused', (tester) async {
    await pump(tester);

    await _tap(tester, 'Wi-Fi');
    await tester.enterText(find.byType(TextField).last, '300.1.1.1');
    await _tap(tester, 'ঠিক আছে');

    expect(find.textContaining('সঠিক IP'), findsOneWidget);
  });

  testWidgets('Test connection says the server is fine', (tester) async {
    when(() => repository.check(any())).thenAnswer((_) async => ServerCheck.ok);
    await pump(tester);

    await _tap(tester, 'সংযোগ পরীক্ষা করুন');

    expect(find.text('সার্ভার ঠিক আছে।'), findsOneWidget);
  });

  testWidgets('Test connection explains an unreachable server', (tester) async {
    when(() => repository.check(any()))
        .thenThrow(const ApiError(kind: ApiErrorKind.offline));
    await pump(tester);

    await _tap(tester, 'সংযোগ পরীক্ষা করুন');

    expect(find.textContaining('সার্ভারে পৌঁছানো যাচ্ছে না'), findsOneWidget);
  });

  testWidgets('the live app offers only the live server and https', (
    tester,
  ) async {
    final container = await pump(tester, flavor: 'live');
    expect(find.text('USB (adb reverse)'), findsNothing);
    expect(find.text('Wi-Fi'), findsNothing);
    expect(container.read(configProvider), AppConfig.live);

    await tester.enterText(find.byType(TextField).first, 'http://example.test');
    await _tap(tester, 'সংরক্ষণ করুন');

    expect(find.text('এই অ্যাপে শুধু https:// ঠিকানা চলবে'), findsOneWidget);
    expect(container.read(configProvider), AppConfig.live);
  });
}
