import 'package:dio/dio.dart';
import 'package:dscc_erickshaw/features/officer/cases/cases_repository.dart';
import 'package:dscc_erickshaw/features/officer/cases/file_case_controller.dart';
import 'package:dscc_erickshaw/core/models/scan_result.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_riverpod/misc.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import '../../../core/api/fake_server.dart';
import '../../../helpers.dart';
import '../scan/fakes.dart';

const _options = {
  'offences': [
    {
      'offence_code': 'R19-OVERSPEED',
      'title_bn': 'অতিরিক্ত গতি',
      'title_en': 'Speeding',
      'fine_amount': '500.00',
      'repeat_amount': '1000.00',
    },
  ],
  'divisions': [
    {'id': 'd-1', 'name_bn': 'ওয়ারী', 'name_en': 'Wari'},
  ],
};

const _preview = {
  'payer': {'name_bn': 'আব্দুল করিম', 'name_en': 'Abdul Karim'},
  'payer_role': 'OWNER',
  'informed_owner': null,
  'lines': [
    {
      'offence_code': 'R19-OVERSPEED',
      'title_bn': 'অতিরিক্ত গতি',
      'title_en': 'Speeding',
      'amount': '500.00',
      'payable': '575.00',
      'is_repeat': true,
    },
  ],
  'total': '575.00',
};

const _filed = {
  'case_id': 'c-1',
  'case_number': 'CASE-2026-000007',
  'cases': [
    {
      'case_id': 'c-1',
      'case_number': 'CASE-2026-000007',
      'title_bn': 'অতিরিক্ত গতি',
      'title_en': 'Speeding',
      'amount': '575.00',
    },
  ],
  'total': '575.00',
  'payer': {'name_bn': 'আব্দুল করিম', 'name_en': 'Abdul Karim'},
};

FakeServer _server({FakeReply? filing}) => FakeServer(
  (o) => switch (o.path) {
    'mobile/offences/' => FakeReply(200, _options),
    'mobile/cases/preview/' => FakeReply(200, _preview),
    'mobile/cases/' => filing ?? FakeReply(201, _filed),
    _ => FakeReply(404, {'code': 'not_found'}),
  },
);

Override _camera() => photoTakerProvider.overrideWithValue(
  () async => CasePhoto('a.jpg', Uint8List.fromList([1, 2, 3])),
);

Future<void> _tap(WidgetTester tester, Finder finder) async {
  await tester.ensureVisible(finder);
  await tester.pumpAndSettle();
  await tester.tap(finder);
  await tester.pumpAndSettle();
}

Future<FakeServer> _open(WidgetTester tester, {FakeReply? filing}) async {
  final server = _server(filing: filing);
  await pumpApp(
    tester,
    location: '/o/profile/vehicle/v-1/case',
    overrides: [serverOverride(server), _camera()],
  );
  return server;
}

Future<void> _fill(WidgetTester tester) async {
  await _tap(tester, find.text('অতিরিক্ত গতি'));
  await tester.enterText(find.byType(TextFormField).first, 'গুলিস্তান');
  await _tap(tester, find.text('ছবি তুলুন'));
  await _tap(tester, find.text('পরবর্তী'));
}

Iterable<RequestOptions> _filings(FakeServer server) =>
    server.requests.where((r) => r.path == 'mobile/cases/');

void main() {
  testWidgets('offence and place are asked for before anything is sent', (
    tester,
  ) async {
    final server = await _open(tester);

    await _tap(tester, find.text('পরবর্তী'));

    expect(find.text('অন্তত একটি অপরাধ বাছাই করুন'), findsOneWidget);
    expect(find.text('ঘটনার স্থান লিখুন'), findsOneWidget);
    expect(
      server.requests.map((r) => r.path),
      isNot(contains('mobile/cases/preview/')),
    );
  });

  testWidgets('the sheet names who pays; confirming files once', (
    tester,
  ) async {
    final server = await _open(tester);

    await _fill(tester);
    expect(find.text('যিনি দেবেন: মালিক আব্দুল করিম'), findsOneWidget);
    expect(find.text('মোট: ৳ ৫৭৫'), findsOneWidget);
    expect(find.text('অতিরিক্ত গতি (পুনরাবৃত্তি)'), findsOneWidget);
    expect(_filings(server), isEmpty);

    await _tap(tester, find.widgetWithText(FilledButton, 'নিশ্চিত করুন'));

    expect(find.text('CASE-2026-000007'), findsOneWidget);
    final sent = _filings(server).single;
    expect(sent.headers['Idempotency-Key'], hasLength(32));
    final form = sent.data as FormData;
    expect(Map.fromEntries(form.fields), {
      'profile_type': 'vehicle',
      'profile_id': 'v-1',
      'offence_codes': 'R19-OVERSPEED',
      'police_division_id': 'd-1',
      'place': 'গুলিস্তান',
      'note': '',
    });
    expect(form.files.single.key, 'photos');
  });

  testWidgets('cancelling the sheet files nothing', (tester) async {
    final server = await _open(tester);

    await _fill(tester);
    await _tap(tester, find.text('ফিরে যান'));

    expect(_filings(server), isEmpty);
    expect(find.text('পরবর্তী'), findsOneWidget);
  });

  testWidgets('a refusal is shown and the form stays', (tester) async {
    await _open(
      tester,
      filing: FakeReply(400, {
        'code': 'OUTSIDE_YOUR_AREA',
        'message_bn': 'আপনার এলাকার বাইরে',
        'message_en': 'Outside your area',
      }),
    );

    await _fill(tester);
    await _tap(tester, find.widgetWithText(FilledButton, 'নিশ্চিত করুন'));

    expect(find.text('আপনার এলাকার বাইরে'), findsOneWidget);
    expect(find.text('পরবর্তী'), findsOneWidget);
  });

  testWidgets('a refused camera is explained and the form stays', (
    tester,
  ) async {
    await pumpApp(
      tester,
      location: '/o/profile/vehicle/v-1/case',
      overrides: [
        serverOverride(_server()),
        photoTakerProvider.overrideWithValue(
          () async => throw PlatformException(code: 'camera_access_denied'),
        ),
      ],
    );

    await _tap(tester, find.text('ছবি তুলুন'));

    expect(tester.takeException(), isNull);
    expect(find.text('ছবি তুলতে ক্যামেরার অনুমতি দিন।'), findsOneWidget);
    expect(find.text('পরবর্তী'), findsOneWidget);
  });

  testWidgets('the form and the sheet fit a small phone', (tester) async {
    smallPhone(tester);
    await _open(tester);

    await _fill(tester);

    expect(tester.takeException(), isNull);
  });

  testWidgets('at most three photos; the counters use Bangla digits', (
    tester,
  ) async {
    await _open(tester);
    expect(find.text('০/২০০'), findsOneWidget);

    for (var i = 0; i < maxCasePhotos; i++) {
      await _tap(tester, find.text('ছবি তুলুন'));
    }

    expect(find.byTooltip('ছবি বাদ দিন'), findsNWidgets(3));
    expect(find.text('ছবি তুলুন'), findsNothing);
  });

  test('a second send while the first is on its way does nothing', () async {
    final server = _server();
    final container = ProviderContainer(overrides: [serverOverride(server)]);
    addTearDown(container.dispose);
    final target = fileCaseProvider((ProfileType.vehicle, 'v-1'));
    container.listen(target, (_, _) {});
    final form = container.read(target.notifier)
      ..toggle('R19-OVERSPEED')
      ..setDivision('d-1')
      ..place = 'গুলিস্তান';

    final first = form.submit();
    expect(container.read(target).busy, isTrue);
    expect(await form.submit(), isNull);

    expect((await first)?.cases.single.caseNumber, 'CASE-2026-000007');
    expect(_filings(server), hasLength(1));
  });

  testWidgets('back on the profile the new warning is in view', (tester) async {
    var filed = false;
    final server = FakeServer((o) {
      if (o.path == 'mobile/cases/') filed = true;
      if (o.path != 'mobile/profile/vehicle/v-1/') return _server().answer(o);
      return FakeReply(200, {
        'type': 'vehicle',
        'id': 'v-1',
        'title_bn': 'গাড়ি',
        'title_en': 'Vehicle',
        'alerts': [
          if (filed)
            {
              'level': 'red',
              'text_bn': 'অপরিশোধিত জরিমানা ১টি',
              'text_en': 'x',
            },
        ],
        'sections': [
          {
            'key': 'vehicle',
            'title_bn': 'যানবাহন',
            'title_en': 'Vehicle',
            'rows': [
              for (var i = 0; i < 60; i++)
                {
                  'label_bn': 'সারি $i',
                  'label_en': 'Row $i',
                  'value_bn': '$i',
                  'value_en': '$i',
                },
            ],
          },
        ],
        'actions': {'file_case': true},
      });
    });
    await pumpApp(
      tester,
      location: '/o/profile/vehicle/v-1',
      overrides: [serverOverride(server), _camera()],
    );
    await tester.drag(find.byType(ListView), const Offset(0, -900));
    await tester.pumpAndSettle();

    await _tap(tester, find.text('মামলা দিন'));
    await _fill(tester);
    await _tap(tester, find.widgetWithText(FilledButton, 'নিশ্চিত করুন'));
    await _tap(tester, find.text('প্রোফাইলে ফিরুন'));

    expect(find.text('অপরিশোধিত জরিমানা ১টি').hitTestable(), findsOneWidget);
  });
}
