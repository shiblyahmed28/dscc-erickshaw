import 'package:dio/dio.dart';
import 'package:dscc_erickshaw/core/location/location_helper.dart';
import 'package:dscc_erickshaw/core/models/licence_form.dart';
import 'package:dscc_erickshaw/core/router/citizen_links.dart';
import 'package:dscc_erickshaw/core/util/open_url.dart';
import 'package:dscc_erickshaw/core/widgets/buttons.dart';
import 'package:dscc_erickshaw/core/widgets/document_picker.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import '../../../core/api/fake_server.dart';
import '../../../helpers.dart';
import '../../officer/scan/fakes.dart';
import '../applications/answers.dart' as applications;
import '../fakes.dart';
import '../payments/answers.dart' as payments;
import 'licence_answers.dart';

class _FakeLocation extends LocationHelper {
  _FakeLocation(this.answers);

  final List<Object> answers;
  LocationProblem? opened;

  @override
  Future<PlacePoint> here() async => switch (answers.removeAt(0)) {
    final PlacePoint point => point,
    final LocationProblem problem => throw LocationException(problem),
    _ => throw StateError('location'),
  };

  @override
  Future<bool> openSettings(LocationProblem problem) async {
    opened = problem;
    return true;
  }
}

void main() {
  late LicenceDraft draft;
  late _FakeLocation phone;
  final opened = <String>[];

  setUp(() {
    draft = LicenceDraft();
    phone = _FakeLocation([const PlacePoint(23.705, 90.405)]);
    opened.clear();
  });

  Future<FakeServer> open(
    WidgetTester tester, {
    String location = '/c/licence-forms/$licenceId',
    Map<String, FakeReply Function(RequestOptions)> over = const {},
    Map<String, Object> prefs = const {},
  }) async {
    smallPhone(tester);
    final server = citizenServer({
      ...draft.answers(),
      'citizen/files/': (_) => FakeReply(201, {'id': 'f-9'}),
      ...over,
    });
    await pumpApp(
      tester,
      location: location,
      prefs: prefs,
      overrides: [
        serverOverride(server),
        locationHelperProvider.overrideWithValue(phone),
        openUrlProvider.overrideWithValue((url) async {
          opened.add(url);
          return true;
        }),
        documentCameraProvider.overrideWithValue(
          () async => PickedDocument('p.jpg', Uint8List(10)),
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
    final field = find.widgetWithText(TextField, label);
    await tester.ensureVisible(field);
    await tester.enterText(field, text);
    await tester.pumpAndSettle();
  }

  Iterable<RequestOptions> sent(FakeServer server, String path) =>
      server.requests.where((r) => r.path == path && r.method != 'GET');

  Object? sections(RequestOptions r) => (r.data as Map)['sections'];

  test('a licence application has the page of every application', () {
    expect(citizenRoute('/licence-applications/a-1'), '/c/applications/a-1');
  });

  group('starting', () {
    testWidgets('a driving licence: what will come, then the form', (
      tester,
    ) async {
      final server = await open(
        tester,
        location: '/c/apply',
        over: {
          'citizen/licence-applications/': (_) =>
              FakeReply(201, {'id': licenceId}),
        },
      );
      await press(tester, 'চালক লাইসেন্স');
      expect(find.textContaining('শিক্ষানবিশ অনুমতিপত্র'), findsOneWidget);
      await press(tester, 'আবেদন শুরু করুন');
      expect(sent(server, 'citizen/licence-applications/').single.data, {
        'type': 'DRIVING_LICENCE',
      });
      expect(find.text('কী চান তা টিক দিন।'), findsOneWidget);
    });

    testWidgets('the limit for one NID is refused in the server\'s words', (
      tester,
    ) async {
      await open(
        tester,
        location: '/c/licences/garage',
        over: {
          'citizen/licence-applications/': (_) => FakeReply(409, {
            'message_bn':
                'এই আবেদন এখন করা যাচ্ছে না। কার্যালয়ে যোগাযোগ করুন।',
          }),
        },
      );
      await press(tester, 'আবেদন শুরু করুন');
      expect(find.textContaining('এখন করা যাচ্ছে না'), findsOneWidget);
      expect(find.text('আবেদন শুরু করুন'), findsOneWidget);
    });
  });

  testWidgets('the application fee comes first', (tester) async {
    draft.billId = 'inv-1';
    await open(
      tester,
      over: {
        'citizen/my-payments/bills/inv-1/': (_) =>
            FakeReply(200, payments.billDetail()),
      },
    );
    expect(find.text('কী চান তা টিক দিন।'), findsNothing);
    await press(tester, 'ফি পরিশোধে যান');
    draft.billId = null;
    await tester.tap(find.byType(BackButton));
    await tester.pumpAndSettle();
    expect(find.text('কী চান তা টিক দিন।'), findsOneWidget);
  });

  testWidgets('someone who may not apply is told why, with no form', (
    tester,
  ) async {
    draft.problem = {
      'message_bn': 'বয়স কমপক্ষে ১৮ হতে হবে।',
      'message_en': '',
    };
    await open(tester);
    expect(find.text('বয়স কমপক্ষে ১৮ হতে হবে।'), findsOneWidget);
    expect(find.byType(PrimaryButton), findsNothing);
  });

  group('the parts', () {
    testWidgets('the ticks decide which parts follow', (tester) async {
      final server = await open(tester);
      expect(find.text('ধাপ ১ / ৩ · যা আবেদন করছেন'), findsOneWidget);
      await press(tester, 'চার্জিং চাই');
      await press(tester, 'মালিকানা');
      await press(tester, 'নিজের');
      await press(tester, 'পরবর্তী');
      expect(sections(sent(server, '${licencePath}form/').single), {
        'request': {
          'wants_garage': false,
          'wants_charging': true,
          'ownership': 'OWN',
        },
      });
      expect(find.text('ধাপ ২ / ৫ · প্রতিষ্ঠান'), findsOneWidget);
    });

    testWidgets('an empty field is named; what was typed is kept', (
      tester,
    ) async {
      draft.saved = {
        'request': {'wants_garage': true, 'ownership': 'OWN'},
      };
      final server = await open(tester);
      await type(tester, 'এলাকা (ঐচ্ছিক)', 'ধানমন্ডি');
      await press(tester, 'পরবর্তী');
      expect(find.text('এই ঘরটি পূরণ করুন।'), findsNWidgets(2));
      expect(sections(sent(server, '${licencePath}form/').single), {
        'premises': {'area': 'ধানমন্ডি'},
      });
      await type(tester, 'প্রতিষ্ঠানের নাম', 'রহিম গ্যারেজ');
      await press(tester, 'আমার অবস্থান নিন');
      expect(find.text('২৩.৭০৫০০, ৯০.৪০৫০০'), findsOneWidget);
      expect(find.text('এই ঘরটি পূরণ করুন।'), findsNothing);
      await press(tester, 'পরবর্তী');
      expect(sections(sent(server, '${licencePath}form/').last), {
        'premises': {
          'name_bn': 'রহিম গ্যারেজ',
          'lat': 23.705,
          'lon': 90.405,
          'area': 'ধানমন্ডি',
        },
      });
      expect(find.text('ধাপ ৩ / ৪ · নথি'), findsOneWidget);
    });

    testWidgets('a field that hangs on a tick is asked only with it', (
      tester,
    ) async {
      draft
        ..fill()
        ..saved['request'] = {'wants_charging': true, 'ownership': 'OWN'};
      final server = await open(tester);
      expect(find.text('মিটারের নম্বর'), findsNothing);
      await type(tester, 'কতটি চার্জার', '৪');
      await press(tester, 'বৈধ সংযোগ আছে');
      await type(tester, 'মিটারের নম্বর', 'MTR-1');
      await press(tester, 'পরবর্তী');
      expect(sections(sent(server, '${licencePath}form/').single), {
        'charging': {
          'charger_count': '4',
          'has_connection': true,
          'meter_no': 'MTR-1',
        },
      });
    });

    testWidgets('a refusal marks the fields the server names', (tester) async {
      draft
        ..fill()
        ..saved['premises'] = {'name_bn': 'রহিম গ্যারেজ'};
      await open(
        tester,
        over: {
          '${licencePath}form/': (_) => FakeReply(422, {
            'message_bn': 'ফরমের কিছু তথ্য ঠিক নয়।',
            'data': {
              'fields': ['premises.lat', 'premises.lon'],
            },
          }),
        },
      );
      await press(tester, 'আমার অবস্থান নিন');
      await press(tester, 'পরবর্তী');
      expect(find.text('ফরমের কিছু তথ্য ঠিক নয়।'), findsOneWidget);
      expect(find.text('এই ঘরটি ঠিক করুন।'), findsOneWidget);
      expect(find.text('ধাপ ২ / ৪ · প্রতিষ্ঠান'), findsOneWidget);
    });

    testWidgets('no position: why, and the way to the phone\'s settings', (
      tester,
    ) async {
      draft.saved = {
        'request': {'wants_garage': true, 'ownership': 'OWN'},
      };
      phone = _FakeLocation([
        LocationProblem.notFound,
        LocationProblem.blocked,
        LocationProblem.off,
      ]);
      await open(tester);
      await press(tester, 'আমার অবস্থান নিন');
      expect(find.textContaining('খোলা জায়গায়'), findsOneWidget);
      expect(find.text('ফোনের সেটিংস খুলুন'), findsNothing);
      await press(tester, 'আমার অবস্থান নিন');
      expect(find.textContaining('অনুমতি দিন'), findsOneWidget);
      await press(tester, 'ফোনের সেটিংস খুলুন');
      expect(phone.opened, LocationProblem.blocked);
      await press(tester, 'আমার অবস্থান নিন');
      expect(find.textContaining('লোকেশন বন্ধ'), findsOneWidget);
    });
  });

  testWidgets('the papers, then everything once more and "submit"', (
    tester,
  ) async {
    draft
      ..fill()
      ..files = []
      ..remarks = 'ঝাপসা';
    final server = await open(
      tester,
      over: {
        'citizen/my-applications/$licenceId/': (_) =>
            FakeReply(200, applications.detail()),
      },
    );
    expect(find.text('ধাপ ৩ / ৪ · নথি'), findsOneWidget);
    expect(find.text('আবশ্যক · ঝাপসা'), findsOneWidget);
    await press(tester, 'দলিল');
    await press(tester, 'ছবি তুলুন');
    expect(sent(server, '${licencePath}documents/').single.data, {
      'documents': {
        'premises_deed': ['f-9'],
      },
    });
    await press(tester, 'পরবর্তী');
    expect(find.text('মালিকানা: নিজের'), findsOneWidget);
    expect(find.text('অবস্থান: ওয়ার্ড ০৯'), findsOneWidget);
    await press(tester, 'আবেদন জমা দিন');
    expect(sent(server, '${licencePath}submit/'), hasLength(1));
    expect(find.text('আপনার আবেদন নম্বর'), findsOneWidget);
  });

  testWidgets('fits a small phone in English too', (tester) async {
    draft.fill();
    await open(tester, prefs: {'locale': 'en'});
    expect(find.text('Submit the application'), findsOneWidget);
    expect(tester.takeException(), isNull);
  });

  group('on the page of the application', () {
    Map<String, FakeReply Function(RequestOptions)> page(
      String form, {
      String reason = '',
    }) => {
      'citizen/my-applications/$licenceId/': (_) => FakeReply(200, {
        ...applications.detail(),
        'id': licenceId,
        'target': '/licence-applications/$licenceId',
        'next_step': {
          ...applications.detail()['next_step']! as Map<String, Object?>,
          'button': {
            'label_bn': 'ফরম পূরণ করুন',
            'label_en': 'Fill in the form',
            'target': '/licence-applications/$licenceId',
          },
        },
        'licence': true,
        'form': form,
        'can_withdraw': true,
        'return_reason': reason,
      }),
    };

    testWidgets('the form opens in the app, with why it came back', (
      tester,
    ) async {
      await open(
        tester,
        location: '/c/applications/$licenceId',
        over: page('APP', reason: 'দলিলটি ঝাপসা।'),
      );
      expect(find.text('দলিলটি ঝাপসা।'), findsOneWidget);
      await press(tester, 'ফরম পূরণ করুন');
      expect(find.text('কী চান তা টিক দিন।'), findsOneWidget);
    });

    testWidgets('a manufacturer\'s form opens in the portal', (tester) async {
      await open(
        tester,
        location: '/c/applications/$licenceId',
        over: page('PORTAL'),
      );
      await press(tester, 'ফরম পূরণ করুন');
      expect(
        opened.single,
        endsWith('/citizen/licence-applications/$licenceId'),
      );
    });

    testWidgets('withdrawing uses the licence call', (tester) async {
      final server = await open(
        tester,
        location: '/c/applications/$licenceId',
        over: {
          ...page(''),
          '${licencePath}withdraw/': (_) => FakeReply(200, <String, Object?>{}),
        },
      );
      await press(tester, 'আবেদন প্রত্যাহার করুন');
      await tester.enterText(find.byType(TextField).last, 'আর দরকার নেই');
      await tester.pumpAndSettle();
      await press(tester, 'হ্যাঁ, প্রত্যাহার করুন');
      expect(sent(server, '${licencePath}withdraw/').single.data, {
        'reason': 'আর দরকার নেই',
      });
    });
  });
}
