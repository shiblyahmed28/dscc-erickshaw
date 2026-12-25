import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import '../helpers.dart';

Finder _title(String text) =>
    find.descendant(of: find.byType(AppBar), matching: find.text(text));

void main() {
  testWidgets('the citizen bar switches between five tabs', (tester) async {
    await pumpApp(tester, location: '/c/home');
    expect(_title('আসসালামু আলাইকুম, করিম'), findsOneWidget);
    for (final (label, title) in [
      ('আবেদন', 'আবেদন'),
      ('পেমেন্ট', 'পেমেন্ট'),
      ('গাড়ি', 'আমার গাড়ি ও লাইসেন্স'),
      ('প্রোফাইল', 'প্রোফাইল'),
    ]) {
      await tester.tap(
        find.descendant(
          of: find.byType(NavigationBar),
          matching: find.text(label),
        ),
      );
      await tester.pumpAndSettle();
      expect(_title(title), findsOneWidget);
    }
  });

  testWidgets('the officer home shows who signed in', (tester) async {
    await pumpApp(tester, location: '/o/home');

    expect(find.text('মোঃ রফিকুল ইসলাম'), findsOneWidget);
    expect(find.text('সার্জেন্ট'), findsOneWidget);
    expect(find.text('বাংলাদেশ পুলিশ'), findsOneWidget);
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

  testWidgets('server settings, language and sign-out are on the profile tab', (
    tester,
  ) async {
    await pumpApp(tester, location: '/c/profile');

    // M3.1: directly on the tab, without a page between (ADR-M38)
    expect(find.text('সার্ভার সেটিংস'), findsOneWidget);
    expect(find.text('English'), findsOneWidget);
    expect(find.text('লগ আউট'), findsOneWidget);
  });
}
