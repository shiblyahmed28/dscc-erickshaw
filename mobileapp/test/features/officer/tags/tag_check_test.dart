import 'dart:async';

import 'package:dscc_erickshaw/core/nfc/tag_reader.dart';
import 'package:flutter_riverpod/misc.dart';
import 'package:flutter_test/flutter_test.dart';

import '../../../core/api/fake_server.dart';
import '../../../helpers.dart';
import '../profile/profile_test.dart' show vehicle;
import '../scan/fakes.dart';

const _url = 'https://x.test/t/plate?k=T1&p=AB&s=CC&m=01';

class FakeReader extends TagReader {
  FakeReader({this.now = NfcState.ready});

  NfcState now;
  int opened = 0;
  Completer<String?>? wait;

  @override
  Future<NfcState> state() async => now;

  @override
  Future<String?> next() => (wait = Completer<String?>()).future;

  @override
  Future<void> stop() async {
    if (wait case final w? when !w.isCompleted) w.complete(null);
  }

  @override
  Future<void> openSettings() async => opened++;
}

Map<String, Object?> _status(String code, String bn, String colour) => {
  'code': code,
  'label_bn': bn,
  'label_en': code,
  'colour': colour,
};

Map<String, Object?> _answer({
  String level = 'শুধু QR',
  String levelColour = 'grey',
  String plate = 'WAITING',
  String plateText = '',
  bool chip = true,
  bool simulator = true,
}) => {
  'title_bn': 'ঢাকা দক্ষিণ-ক-০১-০০০১২',
  'title_en': 'Dhaka South-KA-01-00012',
  'level': _status('L', level, levelColour),
  'steps': [
    {
      'key': 'plate',
      'title_bn': 'প্লেট',
      'title_en': 'Plate',
      'status': _status(plate, 'প্লেট $plate', 'grey'),
      'can_tap': true,
      'text_bn': plateText,
      'text_en': plateText,
    },
    {
      'key': 'chassis',
      'title_bn': 'চেসিস চিপ',
      'title_en': 'Chassis chip',
      'status': _status('NONE', 'চিপ নেই', 'grey'),
      'can_tap': chip,
      'text_bn': '',
      'text_en': '',
    },
  ],
  'simulator': simulator,
  'can_file_case': true,
};

void main() {
  const page = '/o/profile/vehicle/v-1/tags';
  Override reader(FakeReader fake) => tagReaderProvider.overrideWithValue(fake);

  FakeServer serve({Map<String, Object?>? after, bool simulator = true}) =>
      FakeServer((options) {
        if (options.path.endsWith('/simulate/')) {
          return FakeReply(200, {'url': _url});
        }
        return FakeReply(
          200,
          options.method == 'POST' ? after : _answer(simulator: simulator),
        );
      });

  testWidgets('a tap goes to the server in the body; its words are shown', (
    tester,
  ) async {
    smallPhone(tester);
    final fake = FakeReader();
    final server = serve(
      after: _answer(
        level: 'প্লেট আসল',
        levelColour: 'green',
        plate: 'PASS',
        chip: false,
      ),
    );
    await pumpApp(
      tester,
      location: page,
      overrides: [serverOverride(server), reader(fake)],
    );
    expect(find.text('শুধু QR'), findsOneWidget);

    final button = find.text('ফোন ছুঁইয়ে যাচাই করুন').first;
    await tester.ensureVisible(button);
    await tester.tap(button);
    await tester.pump();
    await tester.pump();
    expect(
      find.text('ফোনের পেছন দিক ট্যাগে ছুঁইয়ে ধরে রাখুন।'),
      findsOneWidget,
    );

    fake.wait!.complete(_url);
    await tester.pumpAndSettle();

    final sent = server.requests.last;
    expect(sent.path, 'mobile/vehicles/v-1/tags/');
    expect(sent.data, {'step': 'plate', 'url': _url});
    expect(sent.uri.toString(), isNot(contains('m=01')));
    await tester.scrollUntilVisible(find.text('প্লেট আসল'), -100);
    expect(find.text('প্লেট আসল'), findsOneWidget);
    expect(tester.takeException(), isNull);
  });

  testWidgets('a refused tap shows the reason of the server', (tester) async {
    final fake = FakeReader();
    await pumpApp(
      tester,
      location: page,
      overrides: [
        serverOverride(
          serve(
            after: _answer(
              plate: 'RETRY',
              plateText: 'আগের ট্যাপ আবার পাঠানো হয়েছে',
            ),
          ),
        ),
        reader(fake),
      ],
    );
    await tester.tap(find.text('ফোন ছুঁইয়ে যাচাই করুন').first);
    await tester.pump();
    await tester.pump();
    fake.wait!.complete(_url);
    await tester.pumpAndSettle();

    expect(find.text('আগের ট্যাপ আবার পাঠানো হয়েছে'), findsOneWidget);
    expect(find.text('মামলা দিন'), findsOneWidget);
  });

  testWidgets('a tag without an address is not sent', (tester) async {
    final fake = FakeReader();
    final server = serve();
    await pumpApp(
      tester,
      location: page,
      overrides: [serverOverride(server), reader(fake)],
    );
    await tester.tap(find.text('ফোন ছুঁইয়ে যাচাই করুন').first);
    await tester.pump();
    await tester.pump();
    fake.wait!.complete('');
    await tester.pumpAndSettle();

    expect(find.textContaining('এই ট্যাগে কোনো ঠিকানা নেই'), findsOneWidget);
    expect(server.requests.where((r) => r.method == 'POST'), isEmpty);
  });

  testWidgets('cancel ends the wait', (tester) async {
    final fake = FakeReader();
    await pumpApp(
      tester,
      location: page,
      overrides: [serverOverride(serve()), reader(fake)],
    );
    await tester.tap(find.text('ফোন ছুঁইয়ে যাচাই করুন').first);
    await tester.pump();
    await tester.pump();
    await tester.tap(find.text('বাতিল'));
    await tester.pumpAndSettle();

    expect(find.text('বাতিল'), findsNothing);
    expect(find.text('ফোন ছুঁইয়ে যাচাই করুন'), findsNWidgets(2));
  });

  testWidgets('NFC switched off: a message and the settings button', (
    tester,
  ) async {
    final fake = FakeReader(now: NfcState.off);
    await pumpApp(
      tester,
      location: page,
      overrides: [serverOverride(serve()), reader(fake)],
    );
    await tester.tap(find.text('ফোন ছুঁইয়ে যাচাই করুন').first);
    await tester.pumpAndSettle();
    expect(find.textContaining('এনএফসি বন্ধ আছে'), findsOneWidget);

    await tester.tap(find.text('এনএফসি সেটিংস খুলুন'));
    expect(fake.opened, 1);
  });

  testWidgets('a phone without NFC says so and offers no settings', (
    tester,
  ) async {
    await pumpApp(
      tester,
      location: page,
      overrides: [
        serverOverride(serve()),
        reader(FakeReader(now: NfcState.none)),
      ],
    );
    await tester.tap(find.text('ফোন ছুঁইয়ে যাচাই করুন').first);
    await tester.pumpAndSettle();

    expect(find.textContaining('এই ফোনে এনএফসি নেই'), findsOneWidget);
    expect(find.text('এনএফসি সেটিংস খুলুন'), findsNothing);
  });

  testWidgets('the simulator asks the server for a test tap', (tester) async {
    final server = serve(
      after: _answer(level: 'প্লেট আসল', levelColour: 'green'),
    );
    await pumpApp(
      tester,
      location: page,
      overrides: [
        serverOverride(server),
        reader(FakeReader(now: NfcState.none)),
      ],
    );
    await tester.tap(find.text('সিমুলেটর (পরীক্ষা)').first);
    await tester.pumpAndSettle();
    await tester.tap(find.text('আসল ট্যাপ'));
    await tester.pumpAndSettle();

    final posts = server.requests.where((r) => r.method == 'POST').toList();
    expect(posts.map((r) => r.path), [
      'mobile/vehicles/v-1/tags/simulate/',
      'mobile/vehicles/v-1/tags/',
    ]);
    expect(posts.first.data, {'step': 'plate', 'tap': 'good'});
    expect(find.text('প্লেট আসল'), findsOneWidget);
  });

  testWidgets('no simulator in the live app, nor when the server has none', (
    tester,
  ) async {
    await pumpApp(
      tester,
      location: page,
      flavor: 'live',
      overrides: [serverOverride(serve()), reader(FakeReader())],
    );
    expect(find.text('ফোন ছুঁইয়ে যাচাই করুন'), findsNWidgets(2));
    expect(find.text('সিমুলেটর (পরীক্ষা)'), findsNothing);

    await pumpApp(
      tester,
      location: page,
      overrides: [
        serverOverride(serve(simulator: false)),
        reader(FakeReader()),
      ],
    );
    expect(find.text('সিমুলেটর (পরীক্ষা)'), findsNothing);
  });

  testWidgets('the profile offers the check only when the server says so', (
    tester,
  ) async {
    for (final allowed in [true, false]) {
      final profile = {
        ...vehicle(),
        'photo_file_id': null,
        'actions': {'file_case': true, 'check_tags': allowed},
      };
      await pumpApp(
        tester,
        location: '/o/profile/vehicle/v-1',
        overrides: [
          serverOverride(
            FakeServer(
              (o) => FakeReply(
                200,
                o.path.endsWith('/tags/') ? _answer() : profile,
              ),
            ),
          ),
          reader(FakeReader()),
        ],
      );
      final button = find.text('প্লেট ও চিপ যাচাই');
      expect(button, allowed ? findsOneWidget : findsNothing);
      if (allowed) {
        await tester.tap(button);
        await tester.pumpAndSettle();
        expect(find.text('শুধু QR'), findsOneWidget);
      }
    }
  });
}
