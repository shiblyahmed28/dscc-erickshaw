import 'package:dscc_erickshaw/core/config/app_config.dart';
import 'package:dscc_erickshaw/features/officer/search/recent_searches.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import '../../../core/api/fake_server.dart';
import '../../../helpers.dart';
import '../scan/fakes.dart';

Map<String, Object?> _found(String kind) => {
  'kind': kind,
  'results': [
    {
      'type': 'person',
      'id': 'p-1',
      'title_bn': 'আব্দুল করিম',
      'title_en': 'Abdul Karim',
      'subtitle': 'OWN-0001',
    },
  ],
};

void main() {
  Future<void> look(WidgetTester tester, String text) async {
    await tester.enterText(find.byType(TextField), text);
    await tester.testTextInput.receiveAction(TextInputAction.search);
    await tester.pumpAndSettle();
  }

  testWidgets('sends what was typed in the body and opens a find', (
    tester,
  ) async {
    smallPhone(tester);
    final server = FakeServer((_) => FakeReply(200, _found('mobile')));
    final container = await pumpApp(
      tester,
      location: '/o/search',
      overrides: [serverOverride(server)],
    );
    await look(tester, ' ০১৭১১০০০০০০ ');

    final request = server.requests.single;
    expect(request.method, 'POST');
    expect(request.uri.toString(), 'http://x.test/api/v1/mobile/search/');
    expect(request.data, {'q': '০১৭১১০০০০০০'});
    expect(find.text('মোবাইল নম্বর মনে হচ্ছে'), findsOneWidget);
    expect(container.read(recentSearchesProvider), ['০১৭১১০০০০০০']);

    // the text field scrolls too, so the list is dragged by name
    await tester.drag(find.byType(ListView), const Offset(0, -250));
    await tester.pumpAndSettle();
    await tester.ensureVisible(find.text('আব্দুল করিম'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('আব্দুল করিম'));
    await tester.pumpAndSettle();
    expect(server.requests.last.path, 'mobile/profile/person/p-1/');
    expect(tester.takeException(), isNull);
  });

  testWidgets('an NID is searched but never kept on the phone', (tester) async {
    final server = FakeServer((_) => FakeReply(200, _found('nid')));
    final container = await pumpApp(
      tester,
      location: '/o/search',
      overrides: [serverOverride(server)],
    );
    await look(tester, '1990123456789');

    expect(find.text('এনআইডি মনে হচ্ছে'), findsOneWidget);
    expect(container.read(recentSearchesProvider), isEmpty);
    final prefs = container.read(sharedPreferencesProvider);
    for (final key in prefs.getKeys()) {
      expect('${prefs.get(key)}', isNot(contains('1990123456789')));
    }
  });

  testWidgets('says when nothing is found, and shows a refusal', (
    tester,
  ) async {
    var reply = FakeReply(200, {'kind': 'text', 'results': <Object>[]});
    await pumpApp(
      tester,
      location: '/o/search',
      overrides: [serverOverride(FakeServer((_) => reply))],
    );
    await look(tester, 'xyz');
    expect(find.text('কিছু পাওয়া যায়নি'), findsOneWidget);

    reply = FakeReply(422, {'message_bn': 'আরও অক্ষর লিখুন'});
    await look(tester, 'x');
    expect(find.text('আরও অক্ষর লিখুন'), findsOneWidget);
  });

  testWidgets('a recent search runs again with a tap; five are kept', (
    tester,
  ) async {
    final server = FakeServer((_) => FakeReply(200, _found('text')));
    final container = await pumpApp(
      tester,
      location: '/o/search',
      prefs: {
        '${recentSearchesPrefix}o-1': ['a1', 'b2', 'c3', 'd4', 'e5'],
      },
      overrides: [serverOverride(server)],
    );
    await tester.tap(find.text('c3'));
    await tester.pumpAndSettle();
    expect(server.requests.single.data, {'q': 'c3'});
    await look(tester, 'f6');
    expect(container.read(recentSearchesProvider), [
      'f6',
      'c3',
      'a1',
      'b2',
      'd4',
    ]);
  });
}
