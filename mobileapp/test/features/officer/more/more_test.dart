import 'package:dscc_erickshaw/core/models/me.dart';
import 'package:dscc_erickshaw/core/util/open_url.dart';
import 'package:dscc_erickshaw/features/auth/auth_controller.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';

import '../../../core/api/fake_server.dart';
import '../../../helpers.dart';
import '../scan/fakes.dart';

const _tasker = Me(
  userType: 'STAFF',
  id: 'o-1',
  nameBn: 'রফিক',
  flags: MeFlags(canViewTasks: true),
);

const _url = 'http://localhost:8090/officer/approvals/t-1';

void main() {
  final server = FakeServer(
    (_) => FakeReply(200, {
      'results': [
        {
          'id': 't-1',
          'title_bn': 'তথ্য যাচাই',
          'title_en': 'Check the data',
          'application_no': 'APP-2026-000123',
          'due_on': '2026-12-20',
          'overdue': true,
          'mine': false,
          'web_url': _url,
        },
      ],
    }),
  );

  testWidgets('a task opens its page of the officer portal', (tester) async {
    smallPhone(tester);
    final opened = <String>[];
    var works = true;
    await pumpApp(
      tester,
      location: '/o/more',
      auth: const AuthSignedIn(_tasker),
      overrides: [
        serverOverride(server),
        openUrlProvider.overrideWithValue((url) async {
          opened.add(url);
          return works;
        }),
      ],
    );
    await tester.tap(find.text('আমার কাজ'));
    await tester.pumpAndSettle();
    await tester.scrollUntilVisible(find.text('APP-2026-000123'), 100);
    expect(find.text('শেষ তারিখ: ২০ ডিসেম্বর ২০২৬'), findsOneWidget);
    await tester.ensureVisible(find.text('APP-2026-000123'));
    await tester.pumpAndSettle();

    await tester.tap(find.text('APP-2026-000123'));
    await tester.pumpAndSettle();
    expect(opened, [_url]);
    expect(find.text('পাতাটি খোলা গেল না'), findsNothing);

    works = false;
    await tester.tap(find.text('APP-2026-000123'));
    await tester.pumpAndSettle();
    expect(find.text('পাতাটি খোলা গেল না'), findsOneWidget);
    expect(tester.takeException(), isNull);
  });

  testWidgets('no tasks entry without the right; language changes here', (
    tester,
  ) async {
    await pumpApp(tester, location: '/o/more');
    expect(find.text('আমার কাজ'), findsNothing);

    await tester.tap(find.text('English'));
    await tester.pumpAndSettle();
    expect(find.text('Sign out'), findsOneWidget);
    expect(find.text('About'), findsOneWidget);
  });

  test('only web addresses are opened', () async {
    final container = ProviderContainer();
    addTearDown(container.dispose);
    final open = container.read(openUrlProvider);
    for (final bad in ['', 'javascript:alert(1)', 'file:///etc/hosts']) {
      expect(await open(bad), isFalse, reason: bad);
    }
  });
}
