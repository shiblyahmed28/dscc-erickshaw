import 'package:dscc_erickshaw/app.dart';
import 'package:dscc_erickshaw/core/auth/auth_gateway.dart';
import 'package:dscc_erickshaw/core/auth/token_store.dart';
import 'package:dscc_erickshaw/core/config/app_config.dart';
import 'package:dscc_erickshaw/core/models/me.dart';
import 'package:dscc_erickshaw/core/router/app_router.dart';
import 'package:dscc_erickshaw/core/theme/app_theme.dart';
import 'package:dscc_erickshaw/features/auth/auth_controller.dart';
import 'package:dscc_erickshaw/l10n/app_localizations.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_riverpod/misc.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'core/auth/fakes.dart';

const citizenMe = Me(userType: 'CITIZEN', id: 'c-1', nameBn: 'করিম');
const officerMe = Me(
  userType: 'STAFF',
  id: 'o-1',
  nameBn: 'মোঃ রফিকুল ইসলাম',
  designationBn: 'সার্জেন্ট',
  organisationKind: 'POLICE',
  organisationBn: 'বাংলাদেশ পুলিশ',
);

class _FixedAuth extends AuthController {
  _FixedAuth(this.fixed);

  final AuthState fixed;

  @override
  AuthState build() => fixed;
}

/// Who a test is by default, from the page it opens.
AuthState? _authFor(String location) {
  if (location.startsWith('/c/')) return const AuthSignedIn(citizenMe);
  if (location.startsWith('/o/')) return const AuthSignedIn(officerMe);
  if (location == '/splash') return null; // the real start-up
  return const AuthSignedOut();
}

/// The whole app at a route, with fresh preferences.
Future<ProviderContainer> pumpApp(
  WidgetTester tester, {
  String location = '/splash',
  String flavor = 'local',
  Map<String, Object> prefs = const {},
  AuthState? auth,
  FakeGateway? gateway,
  List<Override> overrides = const [],
}) async {
  final state = auth ?? _authFor(location);
  SharedPreferences.setMockInitialValues(prefs);
  final container = ProviderContainer(
    retry: (_, _) => null,
    overrides: [
      sharedPreferencesProvider.overrideWithValue(
        await SharedPreferences.getInstance(),
      ),
      flavorProvider.overrideWithValue(flavor),
      initialLocationProvider.overrideWithValue(location),
      authGatewayProvider.overrideWithValue(gateway ?? FakeGateway()),
      tokenStoreProvider.overrideWithValue(MemoryTokenStore()),
      if (state != null) authProvider.overrideWith(() => _FixedAuth(state)),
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

/// One widget with the app's theme and Bangla texts, without the app.
Widget localized(Widget child) => MaterialApp(
  theme: buildAppTheme(),
  locale: const Locale('bn'),
  supportedLocales: AppLocalizations.supportedLocales,
  localizationsDelegates: const [
    AppLocalizations.delegate,
    ...GlobalMaterialLocalizations.delegates,
  ],
  home: Scaffold(body: child),
);
