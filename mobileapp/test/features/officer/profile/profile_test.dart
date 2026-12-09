import 'dart:convert';

import 'package:dscc_erickshaw/core/models/profile.dart';
import 'package:dscc_erickshaw/core/models/scan_result.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import '../../../core/api/fake_server.dart';
import '../../../helpers.dart';
import '../scan/fakes.dart';

const _png =
    'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==';

Map<String, Object?> vehicle({bool fileCase = true}) => {
  'type': 'vehicle',
  'id': 'v-1',
  'title_bn': 'ঢাকা দক্ষিণ-খ-০১-০০০৬৪',
  'title_en': 'Dhaka South-KHA-01-00064',
  'subtitle_bn': 'DSCC-ER-2026-000064',
  'subtitle_en': 'DSCC-ER-2026-000064',
  'photo_file_id': 'f-1',
  'status': {
    'code': 'SUSPENDED',
    'label_bn': 'স্থগিত',
    'label_en': 'Suspended',
    'colour': 'amber',
  },
  'alerts': [
    {
      'level': 'red',
      'text_bn': 'ফিটনেস মেয়াদোত্তীর্ণ',
      'text_en': 'No fitness',
    },
  ],
  'sections': [
    {
      'key': 'owner',
      'title_bn': 'মালিক',
      'title_en': 'Owner',
      'rows': [
        {
          'label_bn': 'নাম',
          'label_en': 'Name',
          'value_bn': 'আব্দুল করিম',
          'value_en': 'Abdul Karim',
          'link': {'type': 'person', 'id': 'p-1'},
        },
        {
          'label_bn': 'মোবাইল',
          'label_en': 'Mobile',
          'value_bn': '01711000000',
          'value_en': '01711000000',
        },
      ],
    },
  ],
  'actions': {'file_case': fileCase},
};

const _person = {
  'type': 'person',
  'id': 'p-1',
  'title_bn': 'আব্দুল করিম',
  'title_en': 'Abdul Karim',
  'sections': <Object>[],
  'actions': {'file_case': false},
};

void main() {
  test('reads the server answer', () {
    final profile = Profile.fromJson(vehicle());

    expect(profile.type, ProfileType.vehicle);
    expect(profile.status?.colour, 'amber');
    expect(profile.alerts.single.text('en'), 'No fitness');
    final rows = profile.sections.single.rows;
    expect(rows.first.link?.route, '/o/profile/person/p-1');
    expect(rows.last.link, isNull);
    expect(profile.canFileCase, isTrue);
  });

  FakeServer serve({bool fileCase = true}) => FakeServer((options) {
    if (options.path.startsWith('mobile/files/')) {
      return FakeReply(200, String.fromCharCodes(base64Decode(_png)));
    }
    if (options.path.contains('/person/')) return FakeReply(200, _person);
    return FakeReply(200, vehicle(fileCase: fileCase));
  });

  testWidgets('draws warnings and sections, and follows a link', (
    tester,
  ) async {
    smallPhone(tester);
    final server = serve();
    await pumpApp(
      tester,
      location: '/o/profile/vehicle/v-1',
      overrides: [serverOverride(server)],
    );

    expect(find.text('ফিটনেস মেয়াদোত্তীর্ণ'), findsOneWidget);
    expect(find.text('স্থগিত'), findsOneWidget);
    expect(find.text('মামলা দিন'), findsOneWidget);
    expect(
      server.requests.map((r) => r.path),
      containsAll(['mobile/profile/vehicle/v-1/', 'mobile/files/f-1/']),
    );

    await tester.scrollUntilVisible(find.text('আব্দুল করিম'), 100);
    await tester.ensureVisible(find.text('আব্দুল করিম'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('আব্দুল করিম'));
    await tester.pumpAndSettle();

    expect(
      server.requests.map((r) => r.path),
      contains('mobile/profile/person/p-1/'),
    );
    expect(find.text('ব্যক্তি'), findsOneWidget);
    expect(find.text('মামলা দিন'), findsNothing);
    expect(tester.takeException(), isNull);
  });

  testWidgets('no case button without the right', (tester) async {
    await pumpApp(
      tester,
      location: '/o/profile/vehicle/v-1',
      overrides: [serverOverride(serve(fileCase: false))],
    );

    expect(find.text('ঢাকা দক্ষিণ-খ-০১-০০০৬৪'), findsOneWidget);
    expect(find.text('মামলা দিন'), findsNothing);
  });

  testWidgets('a refusal offers a retry', (tester) async {
    var fail = true;
    await pumpApp(
      tester,
      location: '/o/profile/vehicle/v-1',
      overrides: [
        serverOverride(
          FakeServer(
            (_) => fail
                ? FakeReply(404, {'message_bn': 'পাওয়া যায়নি'})
                : FakeReply(200, _person),
          ),
        ),
      ],
    );
    expect(find.text('পাওয়া যায়নি'), findsOneWidget);

    fail = false;
    await tester.tap(find.text('আবার চেষ্টা করুন'));
    await tester.pumpAndSettle();

    expect(find.byType(RefreshIndicator), findsOneWidget);
    expect(find.text('আব্দুল করিম'), findsOneWidget);
  });
}
