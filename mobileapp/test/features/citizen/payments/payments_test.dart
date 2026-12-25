import 'package:dio/dio.dart';
import 'package:dscc_erickshaw/core/files/pdf_download.dart';
import 'package:dscc_erickshaw/core/models/payments.dart';
import 'package:dscc_erickshaw/core/util/open_url.dart';
import 'package:dscc_erickshaw/features/citizen/home/citizen_home_screen.dart';
import 'package:dscc_erickshaw/features/citizen/payments/pay_controller.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import '../../../core/api/fake_server.dart';
import '../../../helpers.dart';
import '../../officer/scan/fakes.dart';
import '../fakes.dart';
import 'answers.dart';

const _pay = 'citizen/invoices/inv-1/pay/';
const _started = {
  'payment_no': 'PAY-1',
  'redirect_url': 'http://localhost:8080/checkout/PAY-1',
};

void main() {
  final opened = <String>[];
  final downloads = <String>[];
  var pageOpens = true;

  setUp(() {
    opened.clear();
    downloads.clear();
    pageOpens = true;
  });

  Future<FakeServer> open(
    WidgetTester tester,
    String location,
    Map<String, FakeReply Function(RequestOptions)> answers,
  ) async {
    smallPhone(tester);
    final server = citizenServer({
      'citizen/my-payments/': (_) => FakeReply(200, payments()),
      'citizen/my-payments/bills/inv-1/': (_) => FakeReply(200, billDetail()),
      ...answers,
    });
    await pumpApp(
      tester,
      location: location,
      overrides: [
        serverOverride(server),
        openUrlProvider.overrideWithValue((url) async {
          opened.add(url);
          return pageOpens;
        }),
        downloadProvider.overrideWithValue((path, name) async {
          downloads.add(path);
          return true;
        }),
      ],
    );
    await tester.pumpAndSettle();
    return server;
  }

  Future<void> press(WidgetTester tester, String label) async {
    final button = find.text(label).last;
    await tester.ensureVisible(button);
    await tester.pumpAndSettle();
    await tester.tap(button);
    await tester.pump();
    await tester.pump();
  }

  /// Chooses bKash and presses pay.
  Future<void> payOnline(WidgetTester tester) async {
    await press(tester, 'বিকাশ');
    await press(tester, '৳ ১,১৫০ পরিশোধ করুন');
    // the spinner of the waiting page never settles
    for (var i = 0; i < 5; i++) {
      await tester.pump(const Duration(milliseconds: 50));
    }
  }

  Iterable<RequestOptions> sent(FakeServer server) =>
      server.requests.where((r) => r.path == _pay);

  test('the models read the server answer', () {
    final all = MyPayments.fromJson(
      payments(
        due: [bill()],
        paid: [payment('পরিশোধিত', paid: true)],
        fines: [
          fine(invoice: bill()),
          fine(),
        ],
      ),
    );
    expect(all.due.single.title.of('en'), 'Fitness inspection fee');
    expect(all.paid.single.hasReceipt, isTrue);
    expect(all.fines.first.bill?.id, 'inv-1');
    expect(all.fines.last.bill, isNull);
    final detail = BillDetail.fromJson(billDetail());
    expect(detail.lines.last.amount, '150.00');
    expect(detail.ways.map((w) => w.online), [true, false]);
  });

  testWidgets('three lists: due with the server’s total, paid, fines', (
    tester,
  ) async {
    await open(tester, '/c/pay', {
      'citizen/my-payments/': (_) => FakeReply(
        200,
        payments(
          due: [
            bill(),
            bill(canPay: false, note: 'স্লিপ যাচাই চলছে।'),
          ],
          paid: [payment('পরিশোধিত', paid: true)],
          fines: [
            fine(invoice: bill(overdue: true)),
            fine(note: 'জরিমানা দেবেন করিম।'),
          ],
        ),
      ),
    });
    expect(find.text('মোট বকেয়া: ৳ ২,২২২'), findsOneWidget);
    expect(find.text('পরিশোধ করুন'), findsOneWidget); // not for the slip
    await press(tester, 'পরিশোধিত');
    await tester.pumpAndSettle();
    await press(tester, 'রসিদ');
    expect(downloads, ['citizen/my-payments/PAY-1/receipt/']);
    await press(tester, 'জরিমানা');
    await tester.pumpAndSettle();
    expect(find.text('অতিরিক্ত গতি'), findsWidgets);
    expect(find.text('শেষ তারিখ ছিল: ৩০ ডিসেম্বর ২০২৬'), findsOneWidget);
    await tester.scrollUntilVisible(
      find.text('জরিমানা দেবেন করিম।'),
      200,
      scrollable: find.byType(Scrollable).last,
    );
    expect(tester.takeException(), isNull);
  });

  testWidgets('empty lists say so', (tester) async {
    await open(tester, '/c/pay', {});
    expect(find.text('কোনো বকেয়া নেই'), findsOneWidget);
  });

  testWidgets('paying: the page opens, the app waits, then shows the result', (
    tester,
  ) async {
    var status = payment('অপেক্ষমাণ', open: true);
    final server = await open(tester, '/c/bills/inv-1', {
      _pay: (_) => FakeReply(201, _started),
      'citizen/my-payments/PAY-1/': (_) => FakeReply(200, status),
    });
    expect(find.text('৳ ১৫০'), findsOneWidget); // the parts, as sent
    await payOnline(tester);
    expect(sent(server).single.data, {'channel': 'BKASH', 'from_app': true});
    expect(sent(server).single.headers['Idempotency-Key'], hasLength(32));
    expect(opened, ['http://localhost:8080/checkout/PAY-1']);
    expect(find.text('পরিশোধের ফলের অপেক্ষা'), findsOneWidget);
    await tester.pump(askEvery);
    await tester.pump();
    expect(find.text('পরিশোধের ফলের অপেক্ষা'), findsOneWidget);
    status = payment('পরিশোধ পাওয়া গেছে', paid: true);
    await tester.pump(askEvery);
    await tester.pumpAndSettle();
    expect(find.text('পরিশোধ পাওয়া গেছে'), findsOneWidget);
    expect(find.text('রসিদ'), findsOneWidget);
    await press(tester, 'এরপর কী করতে হবে দেখুন');
    await tester.pumpAndSettle();
    expect(find.byType(CitizenHomeScreen), findsOneWidget);
  });

  testWidgets('a failed or cancelled payment can be tried again', (
    tester,
  ) async {
    await open(tester, '/c/bills/inv-1', {
      _pay: (_) => FakeReply(201, _started),
      'citizen/my-payments/PAY-1/': (_) =>
          FakeReply(200, payment('পরিশোধ বাতিল')),
    });
    await payOnline(tester);
    await tester.pump(askEvery);
    await tester.pumpAndSettle();
    expect(find.text('পরিশোধ বাতিল'), findsOneWidget);
    expect(find.text('রসিদ'), findsNothing);
    await press(tester, 'আবার চেষ্টা করুন');
    await tester.pumpAndSettle();
    expect(find.text('কীভাবে দেবেন'), findsOneWidget);
  });

  testWidgets('a refusal is shown; a lost answer is asked with the same key', (
    tester,
  ) async {
    var reply = refusal(409, 'PAYMENT_IN_PROGRESS', 'আরেকটি পরিশোধ চলছে।');
    final server = await open(tester, '/c/bills/inv-1', {
      _pay: (options) => reply.status == 0
          ? throw DioException.connectionError(
              requestOptions: options,
              reason: 'lost',
            )
          : reply,
    });
    await payOnline(tester);
    await tester.pumpAndSettle();
    expect(find.text('আরেকটি পরিশোধ চলছে।'), findsOneWidget);
    expect(opened, isEmpty);
    reply = FakeReply(0, null);
    await press(tester, '৳ ১,১৫০ পরিশোধ করুন');
    await tester.pumpAndSettle();
    await press(tester, '৳ ১,১৫০ পরিশোধ করুন');
    await tester.pumpAndSettle();
    final keys = [for (final r in sent(server)) r.headers['Idempotency-Key']];
    expect(keys, hasLength(3));
    expect(keys[1], isNot(keys[0])); // an answered attempt is over
    expect(keys[2], keys[1]);
  });

  testWidgets('a page that does not open is said so', (tester) async {
    pageOpens = false;
    await open(tester, '/c/bills/inv-1', {
      _pay: (_) => FakeReply(201, _started),
    });
    await payOnline(tester);
    await tester.pumpAndSettle();
    expect(find.textContaining('খোলা গেল না'), findsOneWidget);
  });

  testWidgets('the counter is explained, and has no pay button', (
    tester,
  ) async {
    await open(tester, '/c/bills/inv-1', {});
    await press(tester, 'কাউন্টারে');
    expect(find.text('কাউন্টারে চালান নম্বর জানান।'), findsOneWidget);
    expect(find.text('৳ ১,১৫০ পরিশোধ করুন'), findsNothing);
  });

  testWidgets('a bill that cannot be paid offers no way to pay', (
    tester,
  ) async {
    await open(tester, '/c/bills/inv-1', {
      'citizen/my-payments/bills/inv-1/': (_) =>
          FakeReply(200, billDetail(canPay: false, note: 'স্লিপ যাচাই চলছে।')),
    });
    expect(find.text('স্লিপ যাচাই চলছে।'), findsOneWidget);
    expect(find.text('কীভাবে দেবেন'), findsNothing);
    await press(tester, 'চালান দেখুন');
    expect(downloads, ['citizen/my-payments/bills/inv-1/pdf/']);
  });
}
