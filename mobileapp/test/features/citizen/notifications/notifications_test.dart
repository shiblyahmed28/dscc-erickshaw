import 'package:dscc_erickshaw/core/util/open_url.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import '../../../core/api/fake_server.dart';
import '../../../helpers.dart';
import '../../officer/scan/fakes.dart' show serverOverride;
import '../fakes.dart';

const _link = 'https://spectrumbd.net/erickshaw/citizen/privacy';

void main() {
  testWidgets('a tap reads the message, opens its page and lowers the bell', (
    tester,
  ) async {
    smallPhone(tester);
    var unread = 2;
    var works = true;
    final opened = <String>[];
    FakeReply read(int left) {
      if (!works) return FakeReply(500, <String, Object?>{});
      unread = left;
      return FakeReply(200, {'unread': left});
    }

    final server = citizenServer({
      'citizen/home/': (_) => FakeReply(200, home(unread: unread)),
      'citizen/notifications/': (_) => FakeReply(200, {
        'unread': unread,
        'results': [
          message(1, link: _link),
          message(2),
          message(3, read: true),
        ],
      }),
      'citizen/notifications/m-1/read/': (_) => read(1),
      'citizen/notifications/all/read/': (_) => read(0),
    });
    await pumpApp(
      tester,
      location: '/c/home',
      overrides: [
        serverOverride(server),
        openUrlProvider.overrideWithValue((url) async {
          opened.add(url);
          return true;
        }),
      ],
    );
    expect(find.text('২'), findsOneWidget);
    await tester.tap(find.byIcon(Icons.notifications_outlined));
    await tester.pumpAndSettle();
    expect(find.text('বার্তার কথা 1'), findsOneWidget);
    expect(find.text('২৫ ডিসেম্বর ২০২৬, ১০:০২'), findsWidgets);

    await tester.tap(find.text('বিষয় 1'));
    await tester.pumpAndSettle();
    // the page of the server the app is set to, not the address in the message
    expect(opened, ['http://localhost:8080/citizen/privacy']);
    expect(unread, 1);

    works = false; // the server refuses: said so, nothing marked
    await tester.tap(find.byTooltip('সব পড়া হয়েছে'));
    await tester.pumpAndSettle();
    expect(find.byType(SnackBar), findsOneWidget);
    expect(find.byTooltip('সব পড়া হয়েছে'), findsOneWidget);

    works = true;
    await tester.tap(find.byTooltip('সব পড়া হয়েছে'));
    await tester.pumpAndSettle();
    expect(find.byTooltip('সব পড়া হয়েছে'), findsNothing);
    expect(find.byIcon(Icons.mark_email_unread_outlined), findsNothing);

    await tester.binding.handlePopRoute();
    await tester.pumpAndSettle();
    expect(find.byTooltip('বার্তা'), findsOneWidget); // no number any more
    expect(tester.takeException(), isNull);
  });

  testWidgets('an empty inbox says so', (tester) async {
    await pumpApp(
      tester,
      location: '/c/notifications',
      overrides: [serverOverride(citizenServer())],
    );
    expect(find.text('কোনো বার্তা নেই'), findsOneWidget);
  });
}
