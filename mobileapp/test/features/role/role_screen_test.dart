import 'package:dscc_erickshaw/core/config/preferences.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import '../../helpers.dart';

void main() {
  testWidgets('the splash opens the role chooser, in Bangla', (tester) async {
    await pumpApp(tester);

    expect(find.text('আপনি কে?'), findsOneWidget);
  });

  testWidgets('a citizen sees sign-up and reaches the citizen tabs', (
    tester,
  ) async {
    final container = await pumpApp(tester, location: '/role');
    expect(find.text('নতুন অ্যাকাউন্ট খুলুন'), findsNothing);

    await tester.tap(find.text('নাগরিক / আবেদনকারী'));
    await tester.pumpAndSettle();
    expect(container.read(roleProvider), AppRole.citizen);
    expect(find.text('নতুন অ্যাকাউন্ট খুলুন'), findsOneWidget);

    await tester.tap(find.text('লগইন করুন'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('অ্যাপ ঘুরে দেখুন'));
    await tester.pumpAndSettle();
    expect(find.byType(NavigationBar), findsOneWidget);
  });

  testWidgets('an officer has no sign-up and reaches the officer tabs', (
    tester,
  ) async {
    await pumpApp(tester, location: '/role', prefs: {'role': 'officer'});
    expect(find.text('নতুন অ্যাকাউন্ট খুলুন'), findsNothing);

    await tester.tap(find.text('লগইন করুন'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('অ্যাপ ঘুরে দেখুন'));
    await tester.pumpAndSettle();
    expect(find.byType(FloatingActionButton), findsOneWidget);
  });

  testWidgets('the language switch changes the labels and is remembered', (
    tester,
  ) async {
    final container = await pumpApp(tester, location: '/role');

    await tester.tap(find.text('English'));
    await tester.pumpAndSettle();

    expect(find.text('Who are you?'), findsOneWidget);
    expect(container.read(localeProvider).languageCode, 'en');
  });

  testWidgets('the saved language is used at the next start', (tester) async {
    await pumpApp(tester, location: '/role', prefs: {'locale': 'en'});

    expect(find.text('Who are you?'), findsOneWidget);
  });
}
