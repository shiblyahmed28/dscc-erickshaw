import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/config/app_config.dart';
import '../../auth/auth_controller.dart';

const recentSearchesPrefix = 'recent_searches.';

/// What the signed-in officer looked for last, kept on the phone until
/// sign-out. An NID is never kept.
class RecentSearches extends Notifier<List<String>> {
  static const limit = 5;

  String? get _key {
    final id = ref.read(meProvider)?.id;
    return id == null ? null : '$recentSearchesPrefix$id';
  }

  @override
  List<String> build() {
    ref.watch(meProvider);
    final key = _key;
    if (key == null) return const [];
    return ref.read(sharedPreferencesProvider).getStringList(key) ?? const [];
  }

  Future<void> add(String text, {required String kind}) async {
    if (kind == 'nid') return;
    state = [text, ...state.where((s) => s != text)].take(limit).toList();
    final key = _key;
    if (key == null) return;
    await ref.read(sharedPreferencesProvider).setStringList(key, state);
  }
}

final recentSearchesProvider = NotifierProvider<RecentSearches, List<String>>(
  RecentSearches.new,
);
