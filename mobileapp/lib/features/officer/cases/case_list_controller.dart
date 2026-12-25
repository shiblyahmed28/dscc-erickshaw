import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/api/api_error.dart';
import '../../../core/models/officer.dart';
import 'cases_repository.dart';

/// The server's `period` values; `all` sends none.
enum CasePeriod {
  today('today'),
  week('7d'),
  month('30d'),
  all('');

  const CasePeriod(this.value);

  final String value;
}

class CaseListState {
  const CaseListState({
    this.period = CasePeriod.week,
    this.rows = const [],
    this.page = 0,
    this.hasMore = false,
    this.loading = true,
    this.error,
  });

  final CasePeriod period;
  final List<CaseRow> rows;

  /// The last page that arrived; 0 before the first.
  final int page;
  final bool hasMore;
  final bool loading;
  final ApiError? error;
}

/// The cases the officer filed, page by page.
class CaseListController extends Notifier<CaseListState> {
  /// Only the newest request may change the list.
  int _request = 0;

  @override
  CaseListState build() {
    ref.watch(casesRepositoryProvider);
    Future.microtask(() {
      if (ref.mounted) reload();
    });
    return const CaseListState();
  }

  Future<void> setPeriod(CasePeriod period) => _load(period, 1, const []);

  Future<void> reload() => _load(state.period, 1, const []);

  Future<void> more() async {
    if (state.loading) return;
    await _load(state.period, state.page + 1, state.rows);
  }

  Future<void> _load(CasePeriod period, int page, List<CaseRow> before) async {
    final request = ++_request;
    state = CaseListState(period: period, rows: before, page: page - 1);
    CasePage? found;
    ApiError? error;
    try {
      found = await ref
          .read(casesRepositoryProvider)
          .mine(period: period.value, page: page);
    } on ApiError catch (e) {
      error = e;
    }
    if (!ref.mounted || request != _request) return;
    final known = {for (final r in before) r.id};
    state = CaseListState(
      period: period,
      // a case filed meanwhile moves the pages: show each case once
      rows: [...before, ...?found?.rows.where((r) => !known.contains(r.id))],
      page: found == null ? page - 1 : page,
      hasMore: found?.hasMore ?? false,
      loading: false,
      error: error,
    );
  }
}

final caseListProvider =
    NotifierProvider.autoDispose<CaseListController, CaseListState>(
      CaseListController.new,
    );
