import 'dart:async';

import 'package:dscc_erickshaw/core/api/api_client.dart';
import 'package:dscc_erickshaw/core/models/officer.dart';
import 'package:dscc_erickshaw/features/officer/cases/case_list_controller.dart';
import 'package:dscc_erickshaw/features/officer/cases/cases_repository.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:mocktail/mocktail.dart';

import '../../../core/api/fake_server.dart';
import '../../../helpers.dart';
import '../fakes.dart';
import '../scan/fakes.dart';

class _Cases extends Mock implements CasesRepository {}

void main() {
  testWidgets('pages through the cases and filters by period', (tester) async {
    smallPhone(tester);
    final server = FakeServer((options) {
      final query = options.queryParameters;
      if (query['period'] == 'today') return FakeReply(200, page([]));
      return query['page'] == '2'
          // case 2 slid to this page because a new one was filed
          ? FakeReply(200, page([2, 3]))
          : FakeReply(200, page([1, 2], more: true));
    });
    await pumpApp(
      tester,
      location: '/o/cases',
      overrides: [serverOverride(server)],
    );
    expect(server.requests.single.queryParameters, {
      'mine': '1',
      'period': '7d',
      'page': '1',
    });

    await tester.scrollUntilVisible(find.text('আরও দেখুন'), 200);
    await tester.ensureVisible(find.text('আরও দেখুন'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('আরও দেখুন'));
    await tester.pumpAndSettle();
    expect(server.requests.last.queryParameters['page'], '2');
    await tester.scrollUntilVisible(
      find.textContaining('CASE-2026-000003'),
      200,
    );
    expect(find.text('আরও দেখুন'), findsNothing);

    await tester.scrollUntilVisible(find.text('আজ'), -200);
    await tester.tap(find.text('আজ'));
    await tester.pumpAndSettle();
    expect(find.text('এই সময়ে আপনার কোনো মামলা নেই'), findsOneWidget);
    expect(tester.takeException(), isNull);
  });

  test('a case that moved to the next page is shown once', () async {
    final server = FakeServer(
      (o) => FakeReply(
        200,
        o.queryParameters['page'] == '2' ? page([2, 3]) : page([1, 2]),
      ),
    );
    final container = ProviderContainer(
      overrides: [
        casesRepositoryProvider.overrideWithValue(
          CasesRepository(
            ApiClient(
              baseUrl: 'http://x.test/api/v1',
              language: () => 'bn',
              dio: server.dio,
            ),
          ),
        ),
      ],
    );
    addTearDown(container.dispose);
    container.listen(caseListProvider, (_, _) {});
    final controller = container.read(caseListProvider.notifier);
    // the list loads its first page by itself
    while (container.read(caseListProvider).loading) {
      await Future<void>.delayed(const Duration(milliseconds: 5));
    }
    await controller.more();

    expect(container.read(caseListProvider).rows.map((r) => r.id), [
      'case-1',
      'case-2',
      'case-3',
    ]);
  });

  test('a slow answer for the old period is dropped', () async {
    final cases = _Cases();
    final slow = Completer<CasePage>();
    when(() => cases.mine(period: '7d', page: 1))
        .thenAnswer((_) => slow.future);
    when(() => cases.mine(period: '30d', page: 1)).thenAnswer(
      (_) async =>
          CasePage(rows: [CaseRow.fromJson(caseRow(5))], hasMore: false),
    );
    final container = ProviderContainer(
      overrides: [casesRepositoryProvider.overrideWithValue(cases)],
    );
    addTearDown(container.dispose);
    container.listen(caseListProvider, (_, _) {});
    await Future<void>.delayed(Duration.zero);
    await container.read(caseListProvider.notifier).setPeriod(CasePeriod.month);
    slow.complete(
      CasePage(rows: [CaseRow.fromJson(caseRow(1))], hasMore: true),
    );
    await Future<void>.delayed(Duration.zero);

    final list = container.read(caseListProvider);
    expect(list.period, CasePeriod.month);
    expect(list.rows.single.id, 'case-5');
    expect(list.hasMore, isFalse);
  });

  testWidgets('a case shows its payment, facts and photos', (tester) async {
    smallPhone(tester);
    final server = FakeServer((options) {
      if (options.path.startsWith('mobile/files/')) return FakeReply(404, {});
      return FakeReply(200, {
        ...caseRow(1, payment: 'PAID'),
        'status_bn': 'নিষ্পন্ন',
        'status_en': 'Settled',
        'place': 'গুলিস্তান',
        'note': '',
        'is_repeat': true,
        'payer_bn': 'আব্দুল করিম',
        'payer_en': 'Abdul Karim',
        'due_date': '2027-01-08',
        'photo_ids': ['f-1', 'f-2'],
      });
    });
    await pumpApp(
      tester,
      location: '/o/cases/case-1',
      overrides: [serverOverride(server)],
    );

    expect(find.text('পরিশোধিত'), findsOneWidget);
    for (final text in ['আব্দুল করিম', '৮ জানুয়ারি ২০২৭', 'গুলিস্তান']) {
      await tester.scrollUntilVisible(find.text(text), 100);
    }
    expect(find.text('মন্তব্য'), findsNothing); // empty: no row
    await tester.scrollUntilVisible(find.text('ছবি'), 100);
    await tester.drag(find.byType(ListView).first, const Offset(0, -400));
    await tester.pumpAndSettle();
    expect(
      server.requests.map((r) => r.path),
      containsAll([
        'mobile/cases/case-1/',
        'mobile/files/f-1/',
        'mobile/files/f-2/',
      ]),
    );
    expect(tester.takeException(), isNull);
  });
}
