import 'dart:typed_data';

import 'package:dio/dio.dart';
import 'package:dscc_erickshaw/core/router/citizen_links.dart';
import 'package:dscc_erickshaw/core/files/pdf_download.dart';
import 'package:dscc_erickshaw/core/widgets/document_picker.dart';
import 'package:dscc_erickshaw/features/citizen/applications/booking_card.dart';
import 'package:flutter_riverpod/misc.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import '../../../core/api/fake_server.dart';
import '../../../helpers.dart';
import '../../officer/scan/fakes.dart';
import '../fakes.dart';
import 'answers.dart';

typedef Answers = Map<String, FakeReply Function(RequestOptions)>;

void main() {
  FakeReply ok(RequestOptions _) => FakeReply(200, <String, Object?>{});

  /// The application page over [body], which a test may change between calls.
  Future<FakeServer> open(
    WidgetTester tester,
    Map<String, Object?> Function() body, {
    Answers over = const {},
    List<Override> overrides = const [],
    String location = '/c/applications/app-1',
  }) async {
    smallPhone(tester);
    final server = citizenServer({
      app: (_) => FakeReply(200, body()),
      'citizen/my-applications/': (_) => FakeReply(200, [row()]),
      'citizen/files/': (_) => FakeReply(201, {'id': 'f-9'}),
      ...over,
    });
    await pumpApp(
      tester,
      location: location,
      overrides: [
        serverOverride(server),
        documentFileProvider.overrideWithValue(
          (_) async => PickedDocument('new.pdf', Uint8List(10)),
        ),
        ...overrides,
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
    await tester.pumpAndSettle();
  }

  Iterable<RequestOptions> sent(FakeServer server, String path) =>
      server.requests.where((r) => r.path == path && r.method == 'POST');
  int reads(FakeServer server, String path) =>
      server.requests.where((r) => r.path == path && r.method == 'GET').length;

  group('the list', () {
    testWidgets('a failed refresh keeps the list and says why', (tester) async {
      var online = true;
      await open(
        tester,
        detail,
        location: '/c/apps',
        over: {
          'citizen/my-applications/': (_) => online
              ? FakeReply(200, [row(), row()])
              : FakeReply(503, <String, Object?>{}),
        },
      );
      final cards = find.byType(Card, skipOffstage: false);
      expect(cards, findsNWidgets(2));
      expect(
        tester.getRect(cards.first).bottom,
        lessThan(tester.getRect(cards.last).top),
      );
      online = false;
      await tester.fling(find.byType(ListView), const Offset(0, 400), 1000);
      await tester.pumpAndSettle();
      expect(cards, findsNWidgets(2));
      expect(find.textContaining('সার্ভারে সমস্যা'), findsOneWidget);
    });

    testWidgets('shows what is under way, and the finished ones on request', (
      tester,
    ) async {
      await open(
        tester,
        detail,
        location: '/c/apps',
        over: {
          'citizen/my-applications/': (_) => FakeReply(200, [
            row(),
            row(id: 'app-2', finished: true, next: waiting),
          ]),
        },
      );
      expect(find.text('ফিটনেস ফি বাকি'), findsOneWidget);
      expect(find.text('ফিটনেস ফি পরিশোধ করুন।'), findsOneWidget);
      expect(find.text('সংগৃহীত'), findsNothing);
      await press(tester, 'সম্পন্ন');
      expect(find.text('সংগৃহীত'), findsOneWidget);
      expect(find.text('ফিটনেস ফি বাকি'), findsNothing);
      await press(tester, 'সব');
      expect(find.text('ফিটনেস ফি বাকি'), findsOneWidget);
    });

    testWidgets('opens the application, and back returns to the list', (
      tester,
    ) async {
      await open(tester, detail, location: '/c/apps');
      await tester.tap(find.text('ফিটনেস ফি বাকি'));
      await tester.pumpAndSettle();
      expect(find.text('এখন আপনার করণীয়'), findsOneWidget);
      await tester.tap(find.byType(BackButton));
      await tester.pumpAndSettle();
      expect(find.text('চলমান'), findsOneWidget);
    });

    testWidgets('says so when there is nothing, and offers another try when '
        'it cannot load', (tester) async {
      var works = false;
      await open(
        tester,
        detail,
        location: '/c/apps',
        over: {
          'citizen/my-applications/': (_) => works
              ? FakeReply(200, <Object>[])
              : FakeReply(500, <String, Object?>{}),
        },
      );
      expect(find.text('এখানে কোনো আবেদন নেই'), findsNothing);
      works = true;
      await press(tester, 'আবার চেষ্টা করুন');
      await tester.pumpAndSettle();
      expect(find.text('এখানে কোনো আবেদন নেই'), findsOneWidget);
    });
  });

  test('portal pages of an application open in the app', () {
    expect(citizenRoute('/applications'), '/c/apps');
    expect(citizenRoute('/applications/app-1'), '/c/applications/app-1');
    expect(citizenRoute('/applications/app-1/form'), isNull);
    expect(citizenRoute('/licence-applications/l-1'), '/c/applications/l-1');
  });

  group('the page', () {
    testWidgets('shows the next step, the steps, documents and events', (
      tester,
    ) async {
      final opened = <(String, String)>[];
      await open(
        tester,
        detail,
        overrides: [
          downloadProvider.overrideWithValue((path, name) async {
            opened.add((path, name));
            return true;
          }),
        ],
      );
      expect(find.text('এখনই পরিশোধ করুন'), findsOneWidget);
      expect(find.byIcon(Icons.cancel), findsOneWidget); // the failed step
      expect(find.textContaining('অপেক্ষা: পুলিশ'), findsOneWidget);
      expect(find.text('আবেদন শুরু হয়েছে'), findsOneWidget);
      await press(tester, 'এনআইডি কপি');
      expect(opened, [('citizen/my-files/f-1/', 'document-f-1')]);
    });

    testWidgets('offers only what the server allows', (tester) async {
      await open(tester, () => detail(next: waiting));
      expect(find.text('কার্যালয় যাচাই করছে'), findsOneWidget);
      for (final absent in [
        'এখন আপনার করণীয়',
        'আবেদন প্রত্যাহার করুন',
        'আবার জমা দিন',
        'কার্যালয়ের প্রশ্ন',
        'পরিদর্শনের সময়',
      ]) {
        expect(find.text(absent), findsNothing, reason: absent);
      }
    });

    testWidgets('another citizen’s application is not found', (tester) async {
      await open(
        tester,
        detail,
        over: {app: (_) => FakeReply(404, <String, Object?>{})},
      );
      expect(find.text('এখন আপনার করণীয়'), findsNothing);
      expect(find.byType(OutlinedButton), findsOneWidget); // try again
    });
  });

  testWidgets('a question is answered in words with a file', (tester) async {
    var open_ = true;
    final server = await open(
      tester,
      () => detail(questions: [if (open_) question]),
      over: {
        '${actions}clarifications/q-1/answer/': (_) {
          open_ = false;
          return FakeReply(200, <String, Object?>{});
        },
      },
    );
    await press(tester, 'উত্তর পাঠান');
    expect(find.text('উত্তর লিখুন'), findsOneWidget);
    await press(tester, 'ফাইল বেছে নিন');
    expect(find.text('১টি ফাইল যুক্ত হয়েছে'), findsOneWidget);
    await tester.enterText(find.byType(TextField), ' ১২ লালবাগ রোড ');
    await press(tester, 'উত্তর পাঠান');
    final answer = sent(server, '${actions}clarifications/q-1/answer/').single;
    expect(answer.data, {
      'answer': '১২ লালবাগ রোড',
      'file_ids': ['f-9'],
    });
    expect(find.text('কার্যালয়ের প্রশ্ন'), findsNothing);
    expect(find.text('উত্তর পাঠানো হয়েছে'), findsOneWidget);
  });

  testWidgets('a returned application gets a document and is sent again', (
    tester,
  ) async {
    var returned = true;
    final server = await open(
      tester,
      () => detail(resubmit: returned, reason: returned ? 'ছবি অস্পষ্ট' : ''),
      over: {
        '${actions}documents/': (_) => FakeReply(201, <String, Object?>{}),
        '${actions}resubmit/': (_) {
          returned = false;
          return FakeReply(200, <String, Object?>{});
        },
      },
    );
    expect(find.text('ছবি অস্পষ্ট'), findsOneWidget);
    await press(tester, 'ফাইল বেছে নিন');
    expect(sent(server, '${actions}documents/').single.data, {
      'doc_type': 'NID_COPY',
      'file_id': 'f-9',
    });
    expect(find.text('১টি নথি যুক্ত হয়েছে'), findsOneWidget);
    await tester.enterText(find.byType(TextField), 'নতুন ছবি');
    await press(tester, 'আবার জমা দিন');
    expect(sent(server, '${actions}resubmit/').single.data, {
      'note': 'নতুন ছবি',
    });
    expect(find.text('সংশোধনের জন্য ফেরত এসেছে'), findsNothing);
  });

  testWidgets('withdrawing needs a reason, and a refusal is shown', (
    tester,
  ) async {
    final server = await open(
      tester,
      () => detail(withdraw: true),
      over: {
        '${actions}withdraw/': (_) =>
            refusal(409, 'CANNOT_WITHDRAW', 'এখন প্রত্যাহার করা যাবে না।'),
      },
    );
    await press(tester, 'আবেদন প্রত্যাহার করুন');
    await press(tester, 'হ্যাঁ, প্রত্যাহার করুন');
    expect(find.text('কারণ লিখুন'), findsOneWidget);
    expect(sent(server, '${actions}withdraw/'), isEmpty);
    await tester.enterText(find.byType(TextField), 'গাড়ি বিক্রি করেছি');
    await press(tester, 'হ্যাঁ, প্রত্যাহার করুন');
    expect(sent(server, '${actions}withdraw/').single.data, {
      'reason': 'গাড়ি বিক্রি করেছি',
    });
    expect(find.text('এখন প্রত্যাহার করা যাবে না।'), findsOneWidget);
    expect(reads(server, app), 2); // the page is asked for again
  });

  group('the booking', () {
    const at = '${app}booking/';

    testWidgets('a free time of the chosen day is asked for after a yes', (
      tester,
    ) async {
      var made = false;
      final server = await open(
        tester,
        () => detail(booking: true),
        over: {
          at: (_) => FakeReply(
            200,
            made
                ? booking(cancel: true, made: requested)
                : booking(
                    pick: true,
                    slots: [
                      slot('s-1', '2026-12-29', '10:00'),
                      slot('s-2', '2026-12-30', '11:00'),
                    ],
                  ),
          ),
          '${actions}booking/': (_) {
            made = true;
            return FakeReply(201, <String, Object?>{});
          },
        },
      );
      expect(find.textContaining('১০:০০–১২:০০'), findsOneWidget);
      expect(find.textContaining('১১:০০–১২:০০'), findsNothing);
      await tester.ensureVisible(find.byType(ChoiceChip).last);
      await tester.tap(find.byType(ChoiceChip).last);
      await tester.pumpAndSettle();
      await tester.ensureVisible(find.textContaining('১১:০০–১২:০০'));
      await tester.tap(find.textContaining('১১:০০–১২:০০'));
      await tester.pumpAndSettle();
      expect(sent(server, '${actions}booking/'), isEmpty);
      await tester.tap(find.byType(TextButton).last);
      await tester.pumpAndSettle();
      expect(sent(server, '${actions}booking/').single.data, {'slot': 's-2'});
      expect(find.text('পুলিশের অপেক্ষায়'), findsOneWidget);
      expect(find.text('সময় বেছে নিন'), findsNothing);
    });

    testWidgets('days are proposed up to the server’s limit', (tester) async {
      var day = 28;
      final server = await open(
        tester,
        () => detail(booking: true),
        overrides: [
          datePickerProvider.overrideWithValue(
            (_) async => DateTime(2026, 12, day++),
          ),
        ],
        over: {
          at: (_) => FakeReply(200, booking(propose: true)),
          '${actions}booking/': ok,
        },
      );
      await press(tester, 'তারিখ যোগ করুন');
      await press(tester, 'তারিখ যোগ করুন');
      expect(find.text('তারিখ যোগ করুন'), findsNothing); // two is the limit
      await press(tester, 'তারিখ পাঠান');
      await tester.tap(find.byType(TextButton).last);
      await tester.pumpAndSettle();
      expect(sent(server, '${actions}booking/').single.data, {
        'dates': ['2026-12-28', '2026-12-29'],
        'note': '',
      });
    });

    testWidgets('a time asked for can be cancelled', (tester) async {
      final server = await open(
        tester,
        () => detail(booking: true),
        over: {
          at: (_) => FakeReply(200, booking(cancel: true, made: requested)),
          '${actions}booking/cancel/': ok,
        },
      );
      await press(tester, 'বুকিং বাতিল করুন');
      await tester.tap(find.byType(TextButton).first); // go back
      await tester.pumpAndSettle();
      expect(sent(server, '${actions}booking/cancel/'), isEmpty);
      await press(tester, 'বুকিং বাতিল করুন');
      await tester.tap(find.byType(TextButton).last);
      await tester.pumpAndSettle();
      expect(sent(server, '${actions}booking/cancel/'), hasLength(1));
    });

    testWidgets('a taken time is refused in the server’s words', (
      tester,
    ) async {
      await open(
        tester,
        () => detail(booking: true),
        over: {
          at: (_) => FakeReply(
            200,
            booking(pick: true, slots: [slot('s-1', '2026-12-29', '10:00')]),
          ),
          '${actions}booking/': (_) =>
              refusal(409, 'SLOT_FULL', 'এই সময়টি আর খালি নেই।'),
        },
      );
      await tester.ensureVisible(find.textContaining('১০:০০–১২:০০'));
      await tester.tap(find.textContaining('১০:০০–১২:০০'));
      await tester.pumpAndSettle();
      await tester.tap(find.byType(TextButton).last);
      await tester.pumpAndSettle();
      expect(find.text('এই সময়টি আর খালি নেই।'), findsOneWidget);
    });
  });
}
