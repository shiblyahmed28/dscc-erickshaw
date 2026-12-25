import 'package:dscc_erickshaw/core/config/preferences.dart';
import 'package:dscc_erickshaw/features/auth/auth_controller.dart';
import 'package:flutter_test/flutter_test.dart';

import '../helpers.dart';

const _routes = [
  '/role',
  '/wrong-role',
  '/o/profile/vehicle/v-1',
  '/signup',
  '/settings',
  '/settings/server',
  '/c/home',
  '/c/apps',
  '/c/pay',
  '/c/mine',
  '/c/profile',
  '/c/notifications',
  '/c/applications/app-1',
  '/c/bills/inv-1',
  '/c/apply',
  '/c/apply/new',
  '/c/apply/app-1',
  '/c/licences/driving',
  '/c/licences/garage',
  '/c/licence-forms/app-1',
  '/c/apply/app-1/done',
  '/o/home',
  '/o/search',
  '/o/scan',
  '/o/cases',
  '/o/more',
  '/o/tasks',
  '/o/cases/case-1',
];

void main() {
  for (final lang in ['bn', 'en']) {
    for (final route in _routes) {
      testWidgets('$route fits 360x640 with a large font ($lang)', (
        tester,
      ) async {
        smallPhone(tester);
        await pumpApp(
          tester,
          location: route,
          prefs: {'locale': lang, 'role': 'citizen'},
          auth: route == '/wrong-role'
              ? const AuthWrongRole(AppRole.citizen)
              : null,
        );

        expect(tester.takeException(), isNull);
      });
    }
  }
}
