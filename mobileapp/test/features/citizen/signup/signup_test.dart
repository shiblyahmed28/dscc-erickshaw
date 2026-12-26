import 'package:dio/dio.dart';
import 'package:dscc_erickshaw/core/util/open_url.dart';
import 'package:dscc_erickshaw/core/widgets/code_step.dart';
import 'package:dscc_erickshaw/features/citizen/signup/signup_controller.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import '../../../core/api/fake_server.dart';
import '../../../core/auth/fakes.dart';
import '../../../helpers.dart';
import '../../officer/scan/fakes.dart' show serverOverride;
import '../fakes.dart';

const _password = 'Aaaa-bbbb-1111';

Finder _field(String label) => find.widgetWithText(TextField, label);

Future<void> _tap(WidgetTester tester, String text) async {
  await tester.ensureVisible(find.text(text));
  await tester.pumpAndSettle();
  await tester.tap(find.text(text));
  await tester.pumpAndSettle();
}

Future<void> _type(WidgetTester tester, String label, String text) async {
  await tester.ensureVisible(_field(label));
  await tester.enterText(_field(label), text);
  await tester.pumpAndSettle();
}

Future<void> _toCode(WidgetTester tester) async {
  await _type(tester, 'মোবাইল নম্বর', '০১৭১২৩৪৫৬৭৮');
  await _tap(tester, 'কোড পাঠান');
}

Future<void> _toAccount(WidgetTester tester) async {
  await _toCode(tester);
  await _type(tester, '৬ সংখ্যার কোড', '৪৮২৯১৩');
  await _tap(tester, 'নিশ্চিত করুন');
}

Future<void> _fillAccount(WidgetTester tester) async {
  await _type(tester, 'নাম (বাংলায়)', 'আব্দুল করিম');
  await _type(tester, 'পাসওয়ার্ড', _password);
  await _type(tester, 'পাসওয়ার্ডটি আবার লিখুন', _password);
}

void main() {
  RequestOptions last(FakeServer server) => server.requests.last;

  testWidgets('mobile, code, name and password; then the normal sign-in', (
    tester,
  ) async {
    smallPhone(tester);
    final server = citizenServer({
      'mobile/me/': (_) => FakeReply(200, {'user_type': 'CITIZEN', 'id': 'c'}),
    });
    final gateway = FakeGateway();
    await pumpApp(
      tester,
      location: '/splash',
      prefs: {'role': 'citizen'},
      gateway: gateway,
      overrides: [serverOverride(server)],
    );
    await tester.scrollUntilVisible(find.text('নতুন অ্যাকাউন্ট খুলুন'), 100);
    await _tap(tester, 'নতুন অ্যাকাউন্ট খুলুন');
    expect(find.text('ধাপ ১ / ৩'), findsOneWidget);

    await _toCode(tester);
    expect(last(server).data, {
      'contact': '০১৭১২৩৪৫৬৭৮', // as typed: the server reads the digits
      'purpose': 'SIGNUP',
      'channel': 'SMS',
      'lang': 'bn',
    });
    expect(last(server).uri.query, isEmpty);
    expect(find.text('ধাপ ২ / ৩'), findsOneWidget);
    expect(find.textContaining('+৮৮০১৭১২৩৪৫৬৭৮'), findsOneWidget);
    expect(find.text('কোড ১০ মিনিট কাজ করবে'), findsOneWidget);

    await _type(tester, '৬ সংখ্যার কোড', '৪৮২৯১৩');
    await _tap(tester, 'নিশ্চিত করুন');
    expect(find.text('ধাপ ৩ / ৩'), findsOneWidget);
    expect(find.text('অন্তত ১২ অক্ষর'), findsOneWidget); // the server's rule

    await _fillAccount(tester);
    await _tap(tester, 'অ্যাকাউন্ট খুলুন');
    final sent = server.requests.singleWhere(
      (r) => r.path == 'public/citizen/signup/',
    );
    expect(sent.data, {
      'contact': '০১৭১২৩৪৫৬৭৮',
      'channel': 'SMS',
      'code': '482913',
      'password': _password,
      'full_name_bn': 'আব্দুল করিম',
      'full_name_en': '',
    });
    expect(gateway.signIns, ['citizen-mobile']);
    expect(find.text('আপনার করণীয় (১)'), findsOneWidget); // signed in: home
    expect(tester.takeException(), isNull);
  });

  testWidgets('an email code; without a sign-in the button stays', (
    tester,
  ) async {
    final server = citizenServer();
    await pumpApp(
      tester,
      location: '/signup',
      overrides: [serverOverride(server)],
    );
    await _tap(tester, 'ইমেইল');
    // a screen reader hears the field's own name, not the headings around it
    final semantics = tester.ensureSemantics();
    final node = tester.getSemantics(find.byType(EditableText));
    expect(node.label, startsWith('ইমেইল ঠিকানা'));
    expect(node.value, isNot(contains('৩')));
    semantics.dispose();
    await _type(tester, 'ইমেইল ঠিকানা', ' karim@example.com ');
    await _tap(tester, 'কোড পাঠান');
    expect(last(server).data, containsPair('channel', 'EMAIL'));
    expect(last(server).data, containsPair('contact', 'karim@example.com'));
    // an address keeps its digits, in Bangla too
    expect(find.textContaining('karim2@example.com'), findsOneWidget);

    await _type(tester, '৬ সংখ্যার কোড', '482913');
    await _tap(tester, 'নিশ্চিত করুন');
    await _fillAccount(tester);
    await _tap(tester, 'অ্যাকাউন্ট খুলুন');
    // no role is saved in this test, so the sign-in page does not open
    expect(find.text('আপনার অ্যাকাউন্ট তৈরি হয়েছে'), findsOneWidget);
    expect(find.text('লগইন করুন'), findsOneWidget);
  });

  testWidgets('"send again" waits for the server\'s seconds', (tester) async {
    final server = citizenServer();
    await pumpApp(
      tester,
      location: '/signup',
      overrides: [serverOverride(server)],
    );
    int codes() => server.requests.where((r) => r.method == 'POST').length;
    await _toCode(tester);
    await _type(tester, '৬ সংখ্যার কোড', '111111');
    expect(find.textContaining('আবার পাঠান ০:'), findsOneWidget);
    expect(find.text('আবার কোড পাঠান'), findsNothing);

    await tester.pump(const Duration(seconds: 20));
    await tester.tap(find.textContaining('আবার পাঠান ০:'));
    expect(codes(), 1);

    for (var i = 0; i < 25; i++) {
      await tester.pump(const Duration(seconds: 1));
    }
    await _tap(tester, 'আবার কোড পাঠান');
    expect(codes(), 2);
    expect(find.textContaining('আবার পাঠান ০:'), findsOneWidget);
    // the old code is dead, so it is not left in the boxes
    expect(
      tester.widget<CodeField>(find.byType(CodeField)).controller.text,
      isEmpty,
    );
  });

  testWidgets('refusals are shown in the server\'s words', (tester) async {
    var status = 0;
    final server = citizenServer({
      'public/citizen/code/': (o) => o.method == 'GET'
          ? FakeReply(200, rules)
          : status == 0
          ? refusal(422, 'OTP_TOO_SOON', '৩০ সেকেন্ড অপেক্ষা করুন।')
          : FakeReply(202, {'contact_hint': '+8801712345678'}),
      'public/citizen/signup/': (_) => status == 1
          ? refusal(422, 'PASSWORD_POLICY', 'পাসওয়ার্ড দুর্বল।')
          : status == 2
          ? refusal(409, 'ACCOUNT_EXISTS', 'আগেই অ্যাকাউন্ট আছে।')
          : refusal(422, 'OTP_INVALID', 'কোডটি সঠিক নয়।'),
    });
    final container = await pumpApp(
      tester,
      location: '/signup',
      overrides: [serverOverride(server)],
    );
    SignUpStep step() => container.read(signUpProvider).step;

    await _toCode(tester);
    expect(find.text('৩০ সেকেন্ড অপেক্ষা করুন।'), findsOneWidget);
    expect(step(), SignUpStep.contact);

    status = 1;
    await _toAccount(tester);
    expect(find.text('৩০ সেকেন্ড অপেক্ষা করুন।'), findsNothing);
    await _fillAccount(tester);
    await _tap(tester, 'অ্যাকাউন্ট খুলুন');
    expect(find.text('পাসওয়ার্ড দুর্বল।'), findsOneWidget);
    expect(step(), SignUpStep.account);

    status = 2;
    await _tap(tester, 'অ্যাকাউন্ট খুলুন');
    expect(find.text('আগেই অ্যাকাউন্ট আছে।'), findsOneWidget);

    status = 3; // a wrong code goes back to the code
    await _tap(tester, 'অ্যাকাউন্ট খুলুন');
    expect(find.text('কোডটি সঠিক নয়।'), findsOneWidget);
    expect(step(), SignUpStep.code);
  });

  testWidgets('a missing name or two different passwords send nothing', (
    tester,
  ) async {
    final server = citizenServer();
    await pumpApp(
      tester,
      location: '/signup',
      overrides: [serverOverride(server)],
    );
    await _toAccount(tester);
    final before = server.requests.length;
    await _type(tester, 'পাসওয়ার্ড', _password);
    await _tap(tester, 'অ্যাকাউন্ট খুলুন');
    expect(find.text('আপনার নাম লিখুন'), findsOneWidget);
    expect(find.text('দুটি পাসওয়ার্ড একই নয়'), findsOneWidget);
    expect(server.requests.length, before);
  });

  testWidgets('back goes one step back, then to the role screen', (
    tester,
  ) async {
    await pumpApp(
      tester,
      location: '/signup',
      prefs: {'role': 'citizen'},
      overrides: [serverOverride(citizenServer())],
    );
    await _toAccount(tester);
    for (final title in ['ধাপ ২ / ৩', 'ধাপ ১ / ৩', 'আপনি কে?']) {
      await tester.binding.handlePopRoute();
      await tester.pumpAndSettle();
      expect(find.text(title), findsOneWidget);
    }
  });

  testWidgets('a forgotten password opens the portal\'s page', (tester) async {
    final opened = <String>[];
    await pumpApp(
      tester,
      location: '/role',
      prefs: {'role': 'citizen'},
      overrides: [
        openUrlProvider.overrideWithValue((url) async {
          opened.add(url);
          return true;
        }),
      ],
    );
    await _tap(tester, 'পাসওয়ার্ড ভুলে গেছেন?');
    expect(opened, ['http://localhost:8080/citizen/forgot-password']);
  });
}
