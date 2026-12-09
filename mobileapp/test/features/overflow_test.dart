import 'package:flutter_test/flutter_test.dart';

import '../helpers.dart';

const _routes = [
  '/role',
  '/login',
  '/signup',
  '/settings',
  '/settings/server',
  '/c/home',
  '/c/apps',
  '/c/pay',
  '/c/mine',
  '/c/profile',
  '/o/home',
  '/o/search',
  '/o/scan',
  '/o/cases',
  '/o/more',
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
        );

        expect(tester.takeException(), isNull);
      });
    }
  }
}
