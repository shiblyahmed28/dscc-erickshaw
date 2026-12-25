import 'package:dio/dio.dart';
import 'package:dscc_erickshaw/core/router/citizen_links.dart';
import 'package:dscc_erickshaw/core/util/open_url.dart';
import 'package:dscc_erickshaw/core/widgets/buttons.dart';
import 'package:dscc_erickshaw/core/widgets/document_picker.dart';
import 'package:dscc_erickshaw/features/citizen/apply/erickshaw/drivers_step.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import '../../../core/api/fake_server.dart';
import '../../../helpers.dart';
import '../../officer/scan/fakes.dart';
import '../applications/answers.dart' as applications;
import '../fakes.dart';
import '../payments/answers.dart' as payments;
import 'answers.dart';

void main() {
  late Draft draft;
  final opened = <String>[];

  setUp(() {
    draft = Draft();
    opened.clear();
  });

  Future<FakeServer> open(
    WidgetTester tester, {
    String location = '/c/apply/$formId',
    Map<String, FakeReply Function(RequestOptions)> over = const {},
    PickedDocument? photo,
  }) async {
    smallPhone(tester);
    final server = citizenServer({
      ...draft.answers(),
      'citizen/chassis/': (_) => FakeReply(200, match),
      'citizen/garages/approved/': (_) => FakeReply(200, garages),
      'citizen/zones/': (_) => FakeReply(200, zones),
      'citizen/files/': (_) => FakeReply(201, {'id': 'f-9'}),
      ...over,
    });
    await pumpApp(
      tester,
      location: location,
      overrides: [
        serverOverride(server),
        openUrlProvider.overrideWithValue((url) async {
          opened.add(url);
          return true;
        }),
        documentCameraProvider.overrideWithValue(
          () async => photo ?? PickedDocument('p.jpg', Uint8List(10)),
        ),
        birthDatePickerProvider.overrideWithValue(
          (_, _) async => DateTime(1990, 5, 4),
        ),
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

  Future<void> type(WidgetTester tester, String label, String text) async {
    final field = find.widgetWithText(TextField, label).last;
    await tester.ensureVisible(field);
    await tester.enterText(field, text);
    await tester.pumpAndSettle();
  }

  bool nextWorks(WidgetTester tester, [String label = 'পরবর্তী']) =>
      tester
          .widget<PrimaryButton>(find.widgetWithText(PrimaryButton, label))
          .onPressed !=
      null;

  Iterable<RequestOptions> sent(FakeServer server, String path) =>
      server.requests.where((r) => r.path == path && r.method != 'GET');

  test('the portal pages of applying open in the app', () {
    expect(citizenRoute('/apply'), '/c/apply');
    expect(citizenRoute('/apply/erickshaw'), '/c/apply/new');
    expect(citizenRoute('/apply/$formId'), '/c/apply/$formId');
  });

  group('the chooser', () {
    testWidgets('offers the four services and those after registration', (
      tester,
    ) async {
      await open(tester, location: '/c/apply');
      expect(find.text('কী করতে চান?'), findsOneWidget);
      expect(find.text('ই-রিকশা নিবন্ধন'), findsOneWidget);
      expect(find.text('গ্যারেজ ও চার্জিং'), findsOneWidget);
      await press(tester, 'প্রস্তুতকারক লাইসেন্স');
      expect(opened.single, endsWith('/citizen/apply'));
      await press(tester, 'ই-রিকশা নিবন্ধন');
      expect(find.text('মোঃ আব্দুল করিম'), findsOneWidget);
      await tester.tap(find.byType(BackButton));
      await tester.pumpAndSettle();
      await press(tester, 'নিবন্ধনের পরের সেবা');
      expect(find.text('আমার গাড়ি ও লাইসেন্স'), findsOneWidget);
    });
  });

  group('starting', () {
    testWidgets('makes a draft of the chosen kind and opens it', (
      tester,
    ) async {
      draft.billId = 'inv-1';
      final server = await open(
        tester,
        location: '/c/apply/new',
        over: {
          'citizen/applications/': (_) => FakeReply(201, {'id': formId}),
        },
      );
      expect(find.text('৪৬৯২৮৮১০৩৫'), findsOneWidget);
      await press(tester, 'চলমান ই-রিকশা নিয়মিতকরণ');
      await press(tester, 'আবেদন শুরু করুন');
      expect(sent(server, 'citizen/applications/').single.data, {
        'type': 'REGULARISE',
      });
      expect(find.text('আগে ফরমের ফি দিন'), findsOneWidget);
    });

    testWidgets('shows why the server refuses and can be tried again', (
      tester,
    ) async {
      await open(
        tester,
        location: '/c/apply/new',
        over: {
          'citizen/applications/': (_) =>
              FakeReply(429, {'message_bn': 'আজ আর নতুন আবেদন করা যাবে না।'}),
        },
      );
      await press(tester, 'আবেদন শুরু করুন');
      expect(find.text('আজ আর নতুন আবেদন করা যাবে না।'), findsOneWidget);
      expect(nextWorks(tester, 'আবেদন শুরু করুন'), isTrue);
    });

    testWidgets('asks for the profile first', (tester) async {
      await open(
        tester,
        location: '/c/apply/new',
        over: {
          'citizen/me/': (_) => FakeReply(200, citizenMeBody(complete: false)),
        },
      );
      expect(find.text('আবেদন শুরু করুন'), findsNothing);
      await press(tester, 'প্রোফাইল সম্পূর্ণ করুন');
      expect(opened.single, endsWith('/citizen/profile'));
    });
  });

  testWidgets('a draft whose fee is due leads to the payment, and reads the '
      'form again on the way back', (tester) async {
    draft.billId = 'inv-1';
    final server = await open(
      tester,
      over: {
        'citizen/my-payments/bills/inv-1/': (_) =>
            FakeReply(200, payments.billDetail()),
      },
    );
    expect(find.text('চেসিস নম্বর'), findsNothing);
    await press(tester, 'ফি পরিশোধে যান');
    expect(find.text('কীভাবে দেবেন'), findsOneWidget);
    draft.billId = null;
    await tester.tap(find.byType(BackButton));
    await tester.pumpAndSettle();
    expect(find.widgetWithText(TextField, 'চেসিস নম্বর'), findsOneWidget);
    expect(server.requests.where((r) => r.path == formPath).length, 2);
  });

  testWidgets('opens at the first step still to do', (tester) async {
    draft.fill();
    draft.done.remove('documents');
    await open(tester);
    expect(find.text('ধাপ ৪ / ৫ · কাগজপত্র'), findsOneWidget);
  });

  testWidgets('a form that was submitted elsewhere shows the application', (
    tester,
  ) async {
    draft.submitted = true;
    await open(
      tester,
      over: {
        'citizen/my-applications/$formId/': (_) =>
            FakeReply(200, applications.detail()),
        'citizen/my-applications/$formId/booking/': (_) =>
            FakeReply(404, <String, Object?>{}),
      },
    );
    expect(find.text('এখন আপনার করণীয়'), findsOneWidget);
  });

  group('the vehicle', () {
    testWidgets('a match shows only the maker and the model, and is saved', (
      tester,
    ) async {
      final server = await open(tester);
      expect(nextWorks(tester), isFalse);
      await type(tester, 'চেসিস নম্বর', 'DSE-২৪-00871');
      await type(tester, 'বিক্রয় কোড (বিক্রয় রসিদে লেখা)', 'K7M-42Q');
      await press(tester, 'যাচাই করুন');
      expect(sent(server, 'citizen/chassis/').single.data, {
        'chassis_no': 'DSE-24-00871',
        'sale_code': 'K7M-42Q',
      });
      expect(find.text('মডেল: X2'), findsOneWidget);
      expect(find.text('প্রস্তুতকারক: নমুনা মোটরস'), findsOneWidget);
      await press(tester, 'এই গাড়িটি নিন');
      final body = sent(server, stepPath('vehicle')).single.data as Map;
      expect(body['chassis_master_id'], 'ch-1');
      expect(body['claim_token'], 'proof');
      expect(nextWorks(tester), isTrue);
      await press(tester, 'পরবর্তী');
      expect(find.text('ধাপ ২ / ৫ · অঞ্চল ও গ্যারেজ'), findsOneWidget);
    });

    testWidgets(
      'every chassisRefusal is the one neutral message; typing clears it',
      (tester) async {
        final server = await open(
          tester,
          over: {'citizen/chassis/': (_) => FakeReply(200, chassisRefusal)},
        );
        await type(tester, 'চেসিস নম্বর', 'XX-1');
        await press(tester, 'যাচাই করুন');
        expect(
          find.text(chassisRefusal['message_bn']! as String),
          findsOneWidget,
        );
        expect(find.text('এই গাড়িটি নিন'), findsNothing);
        expect(find.text('চেসিস সিস্টেমে নেই? নিজে লিখুন।'), findsNothing);
        await type(tester, 'চেসিস নম্বর', 'XX-12');
        expect(
          find.text(chassisRefusal['message_bn']! as String),
          findsNothing,
        );
        expect(sent(server, stepPath('vehicle')), isEmpty);
      },
    );

    testWidgets('too many tries: the server says to wait', (tester) async {
      await open(
        tester,
        over: {'citizen/chassis/': (_) => FakeReply(429, <String, Object?>{})},
      );
      await type(tester, 'চেসিস নম্বর', 'XX-1');
      await press(tester, 'যাচাই করুন');
      expect(
        find.text('অনেকবার চেষ্টা হয়েছে। কিছুক্ষণ পরে আবার চেষ্টা করুন।'),
        findsOneWidget,
      );
    });

    testWidgets('the sale code is asked only when the server wants it; an '
        'unknown chassis may be typed when it allows that', (tester) async {
      draft
        ..saleCode = false
        ..manual = true;
      final server = await open(
        tester,
        over: {'citizen/chassis/': (_) => FakeReply(200, chassisRefusal)},
      );
      expect(find.text('বিক্রয় কোড (বিক্রয় রসিদে লেখা)'), findsNothing);
      await type(tester, 'চেসিস নম্বর', 'OLD-77');
      await press(tester, 'যাচাই করুন');
      await press(tester, 'চেসিস সিস্টেমে নেই? নিজে লিখুন।');
      await type(tester, 'মোটর নম্বর', 'M-77');
      await type(tester, 'প্রস্তুতকারকের নাম', 'Dhaka Bahon');
      await type(tester, 'মডেলের নাম', 'D1');
      await type(tester, 'রং', 'সবুজ');
      await type(tester, 'তৈরির বছর', '২০২৪');
      await type(tester, 'যাত্রী আসন', '৪');
      await press(tester, 'এই গাড়িটি নিন');
      final body = sent(server, stepPath('vehicle')).single.data as Map;
      expect(body['manual'], {
        'chassis_no': 'OLD-77',
        'motor_no': 'M-77',
        'manufacturer_name_text': 'Dhaka Bahon',
        'model_name_text': 'D1',
        'body_colour': 'সবুজ',
        'manufacture_year': '2024',
        'passenger_capacity': '4',
      });
      expect(find.textContaining('আপনি লিখেছেন'), findsOneWidget);
    });

    testWidgets('the battery is saved with what was chosen; "change" starts '
        'over', (tester) async {
      draft.save('vehicle', {'mode': 'new', 'chassis_master_id': 'ch-1'});
      final server = await open(tester);
      // the server resumes at the garage; the citizen goes back
      await press(tester, 'আগের ধাপ');
      await type(tester, 'সিরিয়াল নম্বর', 'BAT-9');
      await type(tester, 'ধারণক্ষমতা (Ah)', '১২০');
      await press(tester, 'সংরক্ষণ করুন');
      expect(sent(server, stepPath('vehicle')).single.data, {
        'mode': 'new',
        'chassis_master_id': 'ch-1',
        'applicant_battery': {'serial_no': 'BAT-9', 'capacity_ah': '120'},
      });
      expect(find.text('সংরক্ষণ করুন'), findsNothing);
      await press(tester, 'বদলান');
      expect(sent(server, stepPath('vehicle')).last.data, isEmpty);
      expect(find.widgetWithText(TextField, 'চেসিস নম্বর'), findsOneWidget);
      expect(nextWorks(tester), isFalse);
    });
  });

  group('the garage', () {
    setUp(() => draft.save('vehicle', {'mode': 'new'}));

    testWidgets('is found by name, then the zone is chosen', (tester) async {
      final server = await open(tester);
      expect(find.text('GAR-1 · ওয়ার্ড ৩ · ৪টি জায়গা খালি'), findsOneWidget);
      await type(tester, 'গ্যারেজের নাম বা নম্বর', 'করিম');
      expect(find.text('রহিম গ্যারেজ'), findsNothing);
      await press(tester, 'করিম গ্যারেজ');
      expect(sent(server, stepPath('zone_garage')).single.data, {
        'garage': {'mode': 'existing', 'garage_id': 'g-2'},
      });
      expect(nextWorks(tester), isFalse);
      await press(tester, 'নীল অঞ্চল');
      expect(sent(server, stepPath('zone_garage')).last.data, {
        'op_zone_id': 'z-2',
        'garage': {'mode': 'existing', 'garage_id': 'g-2'},
      });
      expect(nextWorks(tester), isTrue);
    });

    testWidgets('a zone the server derived is shown, not asked', (
      tester,
    ) async {
      draft
        ..save('zone_garage', {
          'op_zone_id': 'z-1',
          'garage': {'mode': 'existing', 'garage_id': 'g-1'},
        })
        ..done.remove('zone_garage')
        ..zoneFixed = true
        ..errors['zone_garage'] = [
          problem('garage.garage_id', 'এই গ্যারেজটি নেওয়া যাচ্ছে না।'),
        ];
      final server = await open(tester);
      expect(find.text('সবুজ অঞ্চল'), findsOneWidget);
      expect(find.byType(ChoiceChip), findsNothing);
      expect(
        server.requests.map((r) => r.path),
        isNot(contains('citizen/zones/')),
      );
      expect(find.text('এই গ্যারেজটি নেওয়া যাচ্ছে না।'), findsOneWidget);
    });

    testWidgets('says so when there is none', (tester) async {
      await open(
        tester,
        over: {'citizen/garages/approved/': (_) => FakeReply(200, <Object>[])},
      );
      expect(
        find.textContaining('কোনো লাইসেন্সপ্রাপ্ত গ্যারেজ নেই'),
        findsOneWidget,
      );
    });
  });

  group('the drivers', () {
    setUp(() {
      draft.fill();
      draft
        ..done.remove('drivers')
        ..done.remove('documents')
        ..files = {};
    });

    testWidgets('may be left empty', (tester) async {
      final server = await open(tester);
      expect(find.text('এখন চালক নেই'), findsOneWidget);
      await press(tester, 'পরবর্তী');
      expect(sent(server, stepPath('drivers')).single.data, {
        'drivers': <Object>[],
      });
      expect(find.text('ধাপ ৪ / ৫ · কাগজপত্র'), findsOneWidget);
    });

    testWidgets('the citizen and one more: the message stands at its field', (
      tester,
    ) async {
      final server = await open(tester);
      await press(tester, 'আমি নিজেই চালাব');
      await press(tester, 'চালক যোগ করুন');
      expect(find.text('চালক যোগ করুন'), findsNothing); // two at most
      await type(tester, 'নাম (বাংলায়)', 'জসিম উদ্দিন');
      await press(tester, 'জন্ম তারিখ: তারিখ বেছে নিন');
      expect(find.text('জন্ম তারিখ: ৪ মে ১৯৯০'), findsOneWidget);
      await press(tester, 'পরবর্তী');
      expect(find.text('এনআইডি দিন।'), findsOneWidget);
      await type(tester, 'এনআইডি', '৪৬৯২৮৮১০৩৫');
      expect(find.text('এনআইডি দিন।'), findsNothing);
      await press(tester, 'পরবর্তী');
      expect((sent(server, stepPath('drivers')).last.data as Map)['drivers'], [
        {'shift': 'DAY', 'who': 'owner'},
        {
          'shift': 'NIGHT',
          'who': 'new',
          'person': {
            'name_bn': 'জসিম উদ্দিন',
            'date_of_birth': '1990-05-04',
            'nid': '4692881035',
          },
        },
      ]);
      expect(find.text('ধাপ ৪ / ৫ · কাগজপত্র'), findsOneWidget);
    });

    testWidgets('a driver can be removed again', (tester) async {
      await open(tester);
      await press(tester, 'চালক যোগ করুন');
      expect(find.text('চালক ১'), findsOneWidget);
      await press(tester, 'এই চালক বাদ দিন');
      expect(find.text('এখন চালক নেই'), findsOneWidget);
    });
  });

  group('the documents', () {
    setUp(() {
      draft.fill();
      draft
        ..done.remove('documents')
        ..files = {
          'nid_copy': ['f-1'],
          'photo': ['f-2'],
        };
    });

    testWidgets('"next" waits for the required ones', (tester) async {
      final server = await open(tester);
      expect(nextWorks(tester), isFalse);
      expect(find.text('আবশ্যক · ১ / ২টি দেওয়া হয়েছে'), findsOneWidget);
      await press(tester, 'ছবি (২টি)');
      await press(tester, 'ছবি তুলুন');
      expect(sent(server, 'citizen/files/').length, 1);
      expect(sent(server, stepPath('documents')).single.data, {
        'receipt_no': '',
        'items': [
          {'key': 'nid_copy', 'file_id': 'f-1'},
          {'key': 'photo', 'file_id': 'f-2'},
          {'key': 'photo', 'file_id': 'f-9'},
        ],
      });
      expect(nextWorks(tester), isTrue);
    });

    testWidgets('a new file takes the place of the old one; one can be '
        'removed', (tester) async {
      final server = await open(tester);
      await press(tester, 'এনআইডি কপি');
      await press(tester, 'ছবি তুলুন');
      List<Object?> items() =>
          (sent(server, stepPath('documents')).last.data as Map)['items']
              as List;
      expect(items(), [
        {'key': 'photo', 'file_id': 'f-2'},
        {'key': 'nid_copy', 'file_id': 'f-9'},
      ]);
      await press(tester, 'বাদ দিন ১');
      expect(items(), [
        {'key': 'nid_copy', 'file_id': 'f-9'},
      ]);
    });

    testWidgets('a refused file says why and the box stays', (tester) async {
      await open(
        tester,
        over: {
          'citizen/files/': (_) =>
              FakeReply(422, {'message_bn': 'ফাইলটি পড়া যাচ্ছে না।'}),
        },
      );
      await press(tester, 'ছবি (২টি)');
      await press(tester, 'ছবি তুলুন');
      expect(find.text('ফাইলটি পড়া যাচ্ছে না।'), findsOneWidget);
      expect(find.text('আবশ্যক · ১ / ২টি দেওয়া হয়েছে'), findsOneWidget);
    });

    testWidgets('a file over the limit is not sent', (tester) async {
      final server = await open(
        tester,
        photo: PickedDocument('big.jpg', Uint8List(6 * 1024 * 1024)),
      );
      await press(tester, 'ছবি (২টি)');
      await press(tester, 'ছবি তুলুন');
      expect(find.textContaining('৫ এমবির বড়'), findsOneWidget);
      expect(sent(server, 'citizen/files/'), isEmpty);
    });
  });

  testWidgets('photos are made smaller by the phone before they are sent', (
    tester,
  ) async {
    const channel = MethodChannel('plugins.flutter.io/image_picker');
    final asked = <Map<Object?, Object?>>[];
    tester.binding.defaultBinaryMessenger.setMockMethodCallHandler(channel, (
      call,
    ) async {
      asked.add(call.arguments as Map);
      return null;
    });
    addTearDown(
      () => tester.binding.defaultBinaryMessenger.setMockMethodCallHandler(
        channel,
        null,
      ),
    );
    final reader = ProviderContainer();
    addTearDown(reader.dispose);
    await reader.read(documentCameraProvider)();
    await reader.read(documentGalleryProvider)();
    expect(asked, hasLength(2));
    for (final arguments in asked) {
      expect(arguments['maxWidth'], 2500);
      expect(arguments['maxHeight'], 2500);
      expect(arguments['imageQuality'], 85);
    }
  });

  group('the review', () {
    testWidgets('submits after the declaration and shows the number and what '
        'comes next', (tester) async {
      draft.fill();
      final server = await open(
        tester,
        over: {
          'citizen/applications/$formId/submit/': (_) {
            draft.submitted = true;
            return FakeReply(200, <String, Object?>{});
          },
          'citizen/my-applications/$formId/': (_) =>
              FakeReply(200, applications.detail()),
        },
      );
      expect(find.text('আমি ঘোষণা করছি যে সব সঠিক।'), findsOneWidget);
      expect(find.text('গ্যারেজ: রহিম গ্যারেজ'), findsOneWidget);
      expect(nextWorks(tester, 'আবেদন জমা দিন'), isFalse);
      await press(tester, 'আমি ঘোষণা করছি যে তথ্য ও নথি সঠিক।');
      await press(tester, 'আবেদন জমা দিন');
      expect(sent(server, stepPath('declaration')).single.data, {
        'signed': true,
      });
      expect(sent(server, 'citizen/applications/$formId/submit/').length, 1);
      expect(find.text('আপনার আবেদন নম্বর'), findsOneWidget);
      expect(find.text('APP-2026-000123'), findsOneWidget);
      expect(find.text('এরপর কী?'), findsOneWidget);
      expect(find.text('ফিটনেস ফি পরিশোধ করুন।'), findsOneWidget);
    });

    testWidgets('a chassisRefusal at the end keeps the form', (tester) async {
      draft.fill();
      await open(
        tester,
        over: {
          'citizen/applications/$formId/submit/': (_) =>
              FakeReply(422, {'message_bn': 'এখন জমা নেওয়া যাচ্ছে না।'}),
        },
      );
      await press(tester, 'আমি ঘোষণা করছি যে তথ্য ও নথি সঠিক।');
      await press(tester, 'আবেদন জমা দিন');
      expect(find.text('এখন জমা নেওয়া যাচ্ছে না।'), findsOneWidget);
      expect(nextWorks(tester, 'আবেদন জমা দিন'), isTrue);
    });

    testWidgets('names the steps that are open again and leads to them', (
      tester,
    ) async {
      draft
        ..fill()
        ..save('declaration', {'signed': true})
        ..ownerErrors = [problem('person_id', 'বয়স কম।')];
      await open(tester);
      expect(find.text('বয়স কম।'), findsOneWidget);
      expect(nextWorks(tester, 'আবেদন জমা দিন'), isFalse);
      await press(tester, 'বদলান'); // the last one: the documents
      expect(find.text('ধাপ ৪ / ৫ · কাগজপত্র'), findsOneWidget);
    });
  });
}
