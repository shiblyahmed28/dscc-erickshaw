import 'package:dscc_erickshaw/core/auth/auth_gateway.dart';
import 'package:dscc_erickshaw/core/config/preferences.dart';
import 'package:dscc_erickshaw/features/auth/auth_controller.dart';
import 'package:flutter_test/flutter_test.dart';

import '../../core/auth/fakes.dart';
import '../../helpers.dart';

void main() {
  testWidgets('the splash opens the role chooser, in Bangla', (tester) async {
    await pumpApp(tester);

    expect(find.text('আপনি কে?'), findsOneWidget);
  });

  testWidgets('a citizen sees sign-up; an officer does not', (tester) async {
    final container = await pumpApp(tester, location: '/role');
    expect(find.text('নতুন অ্যাকাউন্ট খুলুন'), findsNothing);

    await tester.tap(find.text('নাগরিক / আবেদনকারী'));
    await tester.pumpAndSettle();
    expect(container.read(roleProvider), AppRole.citizen);
    expect(find.text('নতুন অ্যাকাউন্ট খুলুন'), findsOneWidget);

    await tester.tap(find.text('কর্মকর্তা'));
    await tester.pumpAndSettle();
    expect(find.text('নতুন অ্যাকাউন্ট খুলুন'), findsNothing);
  });

  testWidgets('the login button signs in with the chosen role', (tester) async {
    final gateway = FakeGateway()..signInError = const SignInCancelled();
    await pumpApp(
      tester,
      location: '/splash',
      prefs: {'role': 'officer'},
      gateway: gateway,
    );

    await tester.tap(find.text('লগইন করুন'));
    await tester.pumpAndSettle();

    expect(gateway.signIns, ['officer-mobile']);
    expect(find.text('আপনি কে?'), findsOneWidget);
  });

  testWidgets('an ended session says why', (tester) async {
    await pumpApp(
      tester,
      location: '/role',
      auth: const AuthSignedOut(reason: SignedOutReason.sessionEnded),
    );

    expect(find.text('সেশন শেষ, আবার লগইন করুন।'), findsOneWidget);
  });

  testWidgets('the wrong role shows the friendly screen', (tester) async {
    await pumpApp(
      tester,
      location: '/wrong-role',
      auth: const AuthWrongRole(AppRole.citizen),
    );

    expect(find.textContaining('এই অ্যাকাউন্টটি কর্মকর্তার'), findsOneWidget);
    expect(find.text('কর্মকর্তা হিসেবে ঢুকুন'), findsOneWidget);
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
