import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/api/api_client.dart';
import '../../../core/api/api_error.dart';
import '../../../core/api/signed_in_client.dart';
import '../../../core/models/officer.dart';
import 'recent_searches.dart';

class SearchRepository {
  const SearchRepository(this._client);

  final ApiClient _client;

  /// Always a POST: an NID or a mobile number never sits in an address. The
  /// text goes as typed; the server reads Bangla digits.
  Future<SearchAnswer> find(String text) async {
    final body = await _client.post('mobile/search/', body: {'q': text});
    return SearchAnswer.fromJson((body as Map).cast<String, dynamic>());
  }
}

final searchRepositoryProvider = Provider<SearchRepository>(
  (ref) => SearchRepository(ref.watch(apiClientProvider)),
);

/// Loading, an error, or an answer; `null` data before the first search.
class OfficerSearch extends Notifier<AsyncValue<SearchAnswer?>> {
  /// Only the newest search may show its answer.
  int _request = 0;

  @override
  AsyncValue<SearchAnswer?> build() {
    ref.watch(searchRepositoryProvider);
    return const AsyncData(null);
  }

  Future<void> find(String typed) async {
    final text = typed.trim();
    if (text.isEmpty) return clear();
    final request = ++_request;
    state = const AsyncLoading();
    AsyncValue<SearchAnswer?> outcome;
    try {
      final answer = await ref.read(searchRepositoryProvider).find(text);
      outcome = AsyncData(answer);
      if (ref.mounted) {
        await ref
            .read(recentSearchesProvider.notifier)
            .add(text, kind: answer.kind);
      }
    } on ApiError catch (e, stack) {
      outcome = AsyncError(e, stack);
    }
    if (ref.mounted && request == _request) state = outcome;
  }

  void clear() {
    _request++;
    state = const AsyncData(null);
  }
}

final officerSearchProvider =
    NotifierProvider.autoDispose<OfficerSearch, AsyncValue<SearchAnswer?>>(
      OfficerSearch.new,
    );
