import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../auth/session.dart';
import '../config/app_config.dart';
import '../config/preferences.dart';
import 'api_client.dart';

/// The client of the signed-in user.
final apiClientProvider = Provider<ApiClient>((ref) {
  final base = ref.watch(configProvider.select((c) => c.apiBaseUrl));
  return ApiClient(
    baseUrl: base,
    language: () => ref.read(localeProvider).languageCode,
    tokens: ref.watch(sessionProvider),
  );
});
