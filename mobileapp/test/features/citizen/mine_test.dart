import 'dart:convert';

import 'package:dio/dio.dart';
import 'package:dscc_erickshaw/core/config/saved_answers.dart';
import 'package:dscc_erickshaw/core/files/pdf_download.dart';
import 'package:dscc_erickshaw/core/router/citizen_links.dart';
import 'package:dscc_erickshaw/core/util/open_url.dart';
import 'package:dscc_erickshaw/features/auth/auth_repository.dart';
import 'package:dscc_erickshaw/features/citizen/mine/qr_screen.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../../core/api/fake_server.dart';
import '../../helpers.dart';
import '../officer/scan/fakes.dart';
import 'applications/answers.dart' as applications;
import 'fakes.dart';

/// A 1x1 PNG.
const _png =
    'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==';

Map<String, Object?> _words(String key, String bn) => {
  '${key}_bn': bn,
  '${key}_en': bn.isEmpty ? '' : 'en $key',
};

Map<String, Object?> _card({
  String kind = 'VEHICLE',
  Object? renewal,
  String warning = '',
  String qr = _png,
}) => {
  'id': kind == 'VEHICLE' ? 'v-1' : 'l-1',
  'kind': kind,
  ..._words('title', kind == 'VEHICLE' ? 'ঢাকা দক্ষিণ-গ-০১' : 'চালক লাইসেন্স'),
  ..._words('number', kind == 'VEHICLE' ? '' : 'DSCC-DL-1'),
  ..._words('subtitle', 'মডেল ক'),
  ..._words('status', 'বৈধ'),
  'colour': 'green',
  'lines': [
    {..._words('label', 'চালক'), ..._words('text', 'চালক নেই')},
  ],
  ..._words('note', ''),
  ..._words('warning', warning),
  'documents': [
    if (kind == 'VEHICLE')
      {'code': 'card', ..._words('name', 'কার্ড')}
    else
      {'code': 'pdf', ..._words('name', 'পিডিএফ')},
  ],
  'renewal': renewal,
  'qr': qr,
};

Map<String, Object?> _mine(List<Object?> cards) => {
  'cards': cards,
  'services': [
    {..._words('name', 'মালিকানা হস্তান্তর'), 'target': '/vehicles'},
  ],
};

Map<String, Object?> _renewal(String target) => {
  ..._words('label', 'নবায়ন করুন'),
  'target': target,
};

const _keptKey = '${savedAnswersPrefix}c-1.mine';

void main() {
  final opened = <String>[];
  final downloads = <String>[];
  final names = <String>[];

  setUp(() {
    opened.clear();
    downloads.clear();
    names.clear();
  });

  Future<FakeServer> open(
    WidgetTester tester,
    FakeReply Function(RequestOptions) answer, {
    Map<String, FakeReply Function(RequestOptions)> over = const {},
    Map<String, Object> prefs = const {},
  }) async {
    smallPhone(tester);
    final server = citizenServer({
      'citizen/mine/': answer,
      'citizen/my-applications/app-1/': (_) =>
          FakeReply(200, applications.detail()),
      ...over,
    });
    await pumpApp(
      tester,
      location: '/c/mine',
      prefs: prefs,
      overrides: [
        serverOverride(server),
        openUrlProvider.overrideWithValue((url) async {
          opened.add(url);
          return true;
        }),
        downloadProvider.overrideWithValue((path, name) async {
          downloads.add(path);
          names.add(name);
          return true;
        }),
      ],
    );
    await tester.pumpAndSettle();
    return server;
  }

  Future<void> press(WidgetTester tester, String label) async {
    await tester.scrollUntilVisible(
      find.text(label),
      200,
      scrollable: find.byType(Scrollable).last,
    );
    await tester.pumpAndSettle();
    await tester.tap(find.text(label));
    await tester.pumpAndSettle();
  }

  FakeReply unreached(RequestOptions o) => throw DioException.connectionError(
    requestOptions: o,
    reason: 'no internet',
  );

  test('the portal pages of vehicles and licences are the app\'s tab', () {
    expect(citizenRoute('/vehicles'), '/c/mine');
    expect(citizenRoute('/licences'), '/c/mine');
  });

  testWidgets('a vehicle and a licence with their papers', (tester) async {
    await open(
      tester,
      (_) => FakeReply(200, _mine([_card(), _card(kind: 'LICENCE')])),
    );
    expect(find.text('ঢাকা দক্ষিণ-গ-০১'), findsOneWidget);
    expect(find.textContaining('চালক নেই'), findsWidgets);
    await press(tester, 'কার্ড');
    await press(tester, 'পিডিএফ');
    expect(downloads, [
      'citizen/mine/vehicles/v-1/card/',
      'citizen/mine/licences/l-1/pdf/',
    ]);
    expect(names, ['card-en-title', 'pdf-en-number']); // not an internal id
  });

  testWidgets('the QR fills the screen; without one there is no button', (
    tester,
  ) async {
    await open(
      tester,
      (_) => FakeReply(200, _mine([_card(kind: 'LICENCE', qr: ''), _card()])),
    );
    expect(find.text('QR দেখান', skipOffstage: false), findsOneWidget);
    await press(tester, 'QR দেখান');
    expect(find.byType(QrScreen), findsOneWidget);
    expect(find.bySemanticsLabel('যাচাইয়ের QR কোড'), findsOneWidget);
    expect(find.textContaining('উজ্জ্বলতা'), findsOneWidget);
    await tester.tap(find.byType(CloseButton));
    await tester.pumpAndSettle();
  });

  group('renewal', () {
    testWidgets('only when the server offers one', (tester) async {
      await open(tester, (_) => FakeReply(200, _mine([_card()])));
      expect(find.text('নবায়ন করুন', skipOffstage: false), findsNothing);
    });

    testWidgets(
      'of a vehicle\'s fitness: started, then its page with the fee',
      (tester) async {
        final server = await open(
          tester,
          (_) => FakeReply(
            200,
            _mine([
              _card(renewal: _renewal(''), warning: 'চলাচল করতে পারবে না'),
            ]),
          ),
          over: {
            'citizen/vehicles/v-1/fitness-renewal/': (_) =>
                FakeReply(201, {'id': 'app-1'}),
          },
        );
        expect(find.text('চলাচল করতে পারবে না'), findsOneWidget);
        await press(tester, 'নবায়ন করুন');
        expect(
          server.requests.where((r) => r.path.contains('fitness-renewal')),
          hasLength(1),
        );
        expect(find.text('APP-2026-000123'), findsWidgets);
      },
    );

    testWidgets('of a licence; a refusal is the server\'s words', (
      tester,
    ) async {
      final server = await open(
        tester,
        (_) => FakeReply(
          200,
          _mine([_card(kind: 'LICENCE', renewal: _renewal(''))]),
        ),
        over: {
          'citizen/licence-applications/': (_) =>
              FakeReply(422, {'message_bn': 'আগে জরিমানা দিন।'}),
        },
      );
      await press(tester, 'নবায়ন করুন');
      final [sent] = server.requests
          .where((r) => r.path == 'citizen/licence-applications/')
          .toList();
      expect(sent.data, {'type': 'LICENCE_RENEWAL', 'renews': 'l-1'});
      expect(find.text('আগে জরিমানা দিন।'), findsOneWidget);
    });

    testWidgets('one under way opens its page', (tester) async {
      await open(
        tester,
        (_) => FakeReply(
          200,
          _mine([_card(renewal: _renewal('/applications/app-1'))]),
        ),
      );
      await press(tester, 'নবায়ন করুন');
      expect(find.text('APP-2026-000123'), findsWidgets);
    });
  });

  testWidgets('another service opens its page in the portal', (tester) async {
    await open(tester, (_) => FakeReply(200, _mine([])));
    expect(find.textContaining('এখনও কোনো নিবন্ধিত'), findsOneWidget);
    await press(tester, 'মালিকানা হস্তান্তর');
    expect(opened.single, endsWith('/citizen/vehicles'));
  });

  group('without internet', () {
    final kept = jsonEncode({
      'at': '2026-12-26T04:00:00.000Z',
      'answer': _mine([_card(renewal: _renewal(''))]),
    });

    testWidgets('the last answer is shown to look at, with a banner', (
      tester,
    ) async {
      await open(tester, unreached, prefs: {_keptKey: kept});
      expect(find.textContaining('২৬ ডিসেম্বর ২০২৬, ১০:০০'), findsOneWidget);
      expect(find.text('ঢাকা দক্ষিণ-গ-০১'), findsOneWidget);
      expect(find.text('QR দেখান', skipOffstage: false), findsOneWidget);
      for (final action in ['নবায়ন করুন', 'কার্ড', 'অন্যান্য সেবা']) {
        expect(find.text(action, skipOffstage: false), findsNothing);
      }
    });

    testWidgets('nothing kept, or another person\'s: the error', (
      tester,
    ) async {
      await open(
        tester,
        unreached,
        prefs: {'${savedAnswersPrefix}c-2.mine': kept},
      );
      expect(find.text('ঢাকা দক্ষিণ-গ-০১'), findsNothing);
      expect(find.textContaining('ইন্টারনেট'), findsOneWidget);
    });

    testWidgets('a refusal is not hidden behind the kept answer', (
      tester,
    ) async {
      await open(
        tester,
        (_) => FakeReply(403, <String, Object?>{}),
        prefs: {_keptKey: kept},
      );
      expect(find.text('ঢাকা দক্ষিণ-গ-০১'), findsNothing);
    });

    testWidgets('an answer is kept, and sign-out removes it', (tester) async {
      smallPhone(tester);
      final container = await pumpApp(
        tester,
        location: '/c/mine',
        overrides: [
          serverOverride(
            citizenServer({
              'citizen/mine/': (_) => FakeReply(200, _mine([_card()])),
            }),
          ),
        ],
      );
      await tester.pumpAndSettle();
      final prefs = await SharedPreferences.getInstance();
      expect(prefs.getString(_keptKey), contains('ঢাকা দক্ষিণ'));
      await container.read(authRepositoryProvider).forgetScans();
      expect(prefs.getString(_keptKey), isNull);
    });
  });
}
