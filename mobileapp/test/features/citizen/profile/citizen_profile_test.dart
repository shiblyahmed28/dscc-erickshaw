import 'package:dscc_erickshaw/core/util/open_url.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import '../../../core/api/fake_server.dart';
import '../../../helpers.dart';
import '../../officer/scan/fakes.dart' show serverOverride;
import '../fakes.dart';

void main() {
  Future<void> tap(WidgetTester tester, String text) async {
    await tester.ensureVisible(find.text(text));
    await tester.pumpAndSettle();
    await tester.tap(find.text(text));
    await tester.pumpAndSettle();
  }

  testWidgets('shows the citizen\'s own data; changes are made in the portal', (
    tester,
  ) async {
    smallPhone(tester);
    final opened = <String>[];
    await pumpApp(
      tester,
      location: '/c/profile',
      overrides: [
        serverOverride(citizenServer()),
        openUrlProvider.overrideWithValue((url) async {
          opened.add(url);
          return true;
        }),
      ],
    );
    for (final text in [
      'মোঃ আব্দুল করিম',
      '১৪ মার্চ ১৯৮৫',
      'পুরুষ',
      '৪৬৯২৮৮১০৩৫',
      '০১৭১২৩৪৫৬৭৮',
      'যাচাইকৃত',
    ]) {
      expect(find.text(text), findsOneWidget, reason: text);
    }
    expect(
      find.text('স্থায়ী ঠিকানা'),
      findsNothing,
    ); // an empty row is left out
    expect(find.textContaining('আঞ্চলিক কার্যালয়ে'), findsOneWidget);
    await tap(tester, 'তথ্য পরিবর্তন করুন');
    expect(opened, ['http://localhost:8080/citizen/profile']);
    expect(tester.takeException(), isNull);
  });

  testWidgets('the missing email is added with a code', (tester) async {
    smallPhone(tester);
    var added = false;
    var right = false;
    final server = citizenServer({
      'iam/me/': (_) => FakeReply(200, {
        'contacts': {'email': added, 'mobile': true},
      }),
      'iam/me/contact/confirm/': (_) {
        if (!right) return refusal(422, 'OTP_INVALID', 'কোডটি সঠিক নয়।');
        added = true;
        return FakeReply(200, <String, Object?>{});
      },
    });
    await pumpApp(
      tester,
      location: '/c/profile',
      overrides: [serverOverride(server)],
    );
    Future<void> type(String label, String text) async {
      final field = find.widgetWithText(TextField, label);
      await tester.ensureVisible(field);
      await tester.enterText(field, text);
      await tester.pumpAndSettle();
    }

    await type('ইমেইল ঠিকানা', ' karim@example.com ');
    await tap(tester, 'কোড পাঠান');
    expect(server.requests.last.path, 'iam/me/contact/code/');
    expect(server.requests.last.data, {
      'contact': 'karim@example.com',
      'lang': 'bn',
    });

    await type('৬ সংখ্যার কোড', '১১১১১১');
    await tap(tester, 'নিশ্চিত করুন');
    expect(find.text('কোডটি সঠিক নয়।'), findsOneWidget);

    right = true;
    await type('৬ সংখ্যার কোড', '৪৮২৯১৩');
    await tap(tester, 'নিশ্চিত করুন');
    final sent = server.requests.lastWhere(
      (r) => r.path == 'iam/me/contact/confirm/',
    );
    expect(sent.data, {'contact': 'karim@example.com', 'code': '482913'});
    expect(find.text('যোগ হয়েছে'), findsOneWidget);
    expect(find.text('আপনার ইমেইল ঠিকানা যোগ করুন'), findsNothing);
    expect(tester.takeException(), isNull);
  });

  testWidgets('without a profile the portal\'s form is offered', (
    tester,
  ) async {
    await pumpApp(
      tester,
      location: '/c/profile',
      overrides: [
        serverOverride(
          citizenServer({
            'citizen/me/': (_) =>
                FakeReply(200, citizenMeBody(complete: false)),
          }),
        ),
      ],
    );
    expect(find.text('প্রোফাইল সম্পূর্ণ করুন'), findsNWidgets(2));
    expect(find.text('আমার তথ্য'), findsNothing);
  });
}
