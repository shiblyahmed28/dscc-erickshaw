import 'package:dscc_erickshaw/app.dart';
import 'package:dscc_erickshaw/core/config/app_config.dart';
import 'package:dscc_erickshaw/core/router/app_router.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_riverpod/misc.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:shared_preferences/shared_preferences.dart';

/// The whole app at a route, with fresh preferences.
Future<ProviderContainer> pumpApp(
  WidgetTester tester, {
  String location = '/splash',
  String flavor = 'local',
  Map<String, Object> prefs = const {},
  List<Override> overrides = const [],
}) async {
  SharedPreferences.setMockInitialValues(prefs);
  final container = ProviderContainer(
    retry: (_, _) => null,
    overrides: [
      sharedPreferencesProvider.overrideWithValue(
        await SharedPreferences.getInstance(),
      ),
      flavorProvider.overrideWithValue(flavor),
      routerProvider.overrideWith(
        (ref) => buildRouter(initialLocation: location),
      ),
      ...overrides,
    ],
  );
  addTearDown(container.dispose);
  await tester.pumpWidget(
    UncontrolledProviderScope(container: container, child: const DsccApp()),
  );
  await tester.pumpAndSettle();
  return container;
}

/// The smallest phone we support, with a large system font.
void smallPhone(WidgetTester tester) {
  tester.view.physicalSize = const Size(360, 640);
  tester.view.devicePixelRatio = 1;
  tester.platformDispatcher.textScaleFactorTestValue = 2;
  addTearDown(tester.view.reset);
  addTearDown(tester.platformDispatcher.clearTextScaleFactorTestValue);
}
