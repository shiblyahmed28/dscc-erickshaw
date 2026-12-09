import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import '../helpers.dart';

Finder _title(String text) =>
    find.descendant(of: find.byType(AppBar), matching: find.text(text));

void main() {
  testWidgets('the citizen bar switches between five tabs', (tester) async {
    await pumpApp(tester, location: '/c/home');
    for (final label in ['আবেদন', 'পেমেন্ট', 'গাড়ি', 'প্রোফাইল', 'হোম']) {
      await tester.tap(
        find.descendant(
          of: find.byType(NavigationBar),
          matching: find.text(label),
        ),
      );
      await tester.pumpAndSettle();
      expect(_title(label), findsOneWidget);
    }
  });

  testWidgets('the officer bar switches tabs; the gold button scans', (
    tester,
  ) async {
    await pumpApp(tester, location: '/o/home');
    for (final label in ['খুঁজুন', 'মামলা', 'আরও', 'হোম']) {
      await tester.tap(
        find.descendant(
          of: find.byType(BottomAppBar),
          matching: find.text(label),
        ),
      );
      await tester.pumpAndSettle();
      expect(_title(label), findsOneWidget);
    }
    await tester.tap(find.byType(FloatingActionButton));
    await tester.pumpAndSettle();
    expect(_title('স্ক্যান'), findsOneWidget);
  });

  testWidgets('settings are reached from the profile tab', (tester) async {
    await pumpApp(tester, location: '/c/profile');

    await tester.tap(find.text('সেটিংস'));
    await tester.pumpAndSettle();

    expect(find.text('সার্ভার সেটিংস'), findsOneWidget);
  });
}
