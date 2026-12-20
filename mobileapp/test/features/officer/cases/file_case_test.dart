import 'package:dio/dio.dart';
import 'package:dscc_erickshaw/features/officer/cases/cases_repository.dart';
import 'package:dscc_erickshaw/features/officer/cases/file_case_controller.dart';
import 'package:flutter/services.dart';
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
}
