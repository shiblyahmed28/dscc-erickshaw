import 'package:dscc_erickshaw/core/util/open_url.dart';
import 'package:dscc_erickshaw/features/citizen/applications/application_detail_screen.dart';
import 'package:dscc_erickshaw/features/citizen/payments/pay_screen.dart';
import 'package:dscc_erickshaw/core/widgets/progress_dashes.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import '../../../core/api/fake_server.dart';
import '../../../helpers.dart';
import '../../officer/scan/fakes.dart' show serverOverride;
import '../fakes.dart';

void main() {
  final opened = <String>[];
  setUp(opened.clear);

  Future<void> pump(WidgetTester tester, FakeServer server) => pumpApp(
    tester,
    location: '/c/home',
    overrides: [
      serverOverride(server),
      openUrlProvider.overrideWithValue((url) async {
        opened.add(url);
        return true;
      }),
      dialProvider.overrideWithValue((number) async {
        opened.add('tel:$number');
        return true;
      }),
    ],
  );

  Future<void> tap(WidgetTester tester, String text) async {
    await tester.scrollUntilVisible(
      find.text(text),
      100,
      scrollable: find.byType(Scrollable).first,
    );
    await tester.pumpAndSettle();
    await tester.tap(find.text(text));
    await tester.pumpAndSettle();
  }

  testWidgets('shows the to-do list, the application and the hotline', (
    tester,
  ) async {
    smallPhone(tester);
    await pump(tester, citizenServer());

    expect(find.text('আপনার করণীয় (১)'), findsOneWidget);
    final details = find.textContaining('ফিটনেস ফি পরিশোধ করুন।');
    final text = tester.widget<Text>(details).data!;
    expect(text, contains('APP-2026-000123 · নতুন নিবন্ধন'));
    expect(text, contains('৳ ১,১৫০'));
    expect(text, contains('শেষ তারিখ: ৩০ ডিসেম্বর ২০২৬'));

    await tap(tester, '১৬১০০');
    expect(opened, ['tel:16100']);
    await tap(tester, 'নতুন আবেদন');
    expect(find.text('কী করতে চান?'), findsOneWidget); // the app's own screen
    expect(tester.takeException(), isNull);
  });

  testWidgets('a bill opens the pay screen of the app', (tester) async {
    await pump(tester, citizenServer());
    await tap(tester, 'এখনই পরিশোধ করুন');
    expect(find.byType(PayScreen), findsOneWidget);
    expect(opened, isEmpty);
  });

  testWidgets('an application shows how far it is and opens', (tester) async {
    await pump(tester, citizenServer());
    final dashes = tester.widget<ProgressDashes>(find.byType(ProgressDashes));
    expect((dashes.current, dashes.total), (4, 8));
    await tap(tester, 'নতুন নিবন্ধন');
    expect(find.byType(ApplicationDetailScreen), findsOneWidget);
    expect(opened, isEmpty);
  });

  testWidgets('a booked visit says when and where', (tester) async {
    final item = todo(
      code: 'ATTEND_APPOINTMENT',
      appointment: {
        'date': '2026-12-28',
        'start_time': '10:30:00',
        'place_bn': 'লালবাগ ট্রাফিক অফিস',
        'place_en': 'Lalbagh traffic office',
      },
    );
    await pump(
      tester,
      citizenServer({
        'citizen/home/': (_) => FakeReply(200, home(items: [item])),
      }),
    );
    expect(
      find.textContaining(
        'সময়: ২৮ ডিসেম্বর ২০২৬, ১০:৩০ · লালবাগ ট্রাফিক অফিস',
      ),
      findsOneWidget,
    );
  });

  testWidgets('nothing to do; then a profile that is not complete', (
    tester,
  ) async {
    var complete = true;
    final server = citizenServer({
      'citizen/home/': (_) =>
          FakeReply(200, home(complete: complete, unread: 0, items: [])),
    });
    await pump(tester, server);
    expect(find.text('এখন আপনার কিছু করার নেই'), findsOneWidget);
    expect(find.text('প্রোফাইল সম্পূর্ণ করুন'), findsNothing);

    // back from the browser tab: asked again
    complete = false;
    for (final state in [
      AppLifecycleState.inactive,
      AppLifecycleState.hidden,
      AppLifecycleState.paused,
      AppLifecycleState.hidden,
      AppLifecycleState.inactive,
      AppLifecycleState.resumed,
    ]) {
      tester.binding.handleAppLifecycleStateChanged(state);
    }
    await tester.pumpAndSettle();
    expect(find.text('এখন আপনার কিছু করার নেই'), findsNothing);
    await tester.tap(
      find.widgetWithText(FilledButton, 'প্রোফাইল সম্পূর্ণ করুন'),
    );
    await tester.pumpAndSettle();
    expect(opened, ['http://localhost:8080/citizen/profile']);
  });

  testWidgets('a failure offers a retry', (tester) async {
    var status = 500;
    final server = citizenServer({
      'citizen/home/': (_) =>
          FakeReply(status, status == 200 ? home() : <String, Object?>{}),
    });
    await pump(tester, server);
    status = 200;
    await tap(tester, 'আবার চেষ্টা করুন');
    expect(find.text('আপনার করণীয় (১)'), findsOneWidget);
  });
}
