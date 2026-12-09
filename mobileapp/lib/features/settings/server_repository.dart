import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/api/api_client.dart';
import '../../core/api/api_error.dart';

enum ServerCheck { ok, noMobileApi, notOurs }

/// "Test connection": asks an address for the app's health page.
class ServerRepository {
  const ServerRepository(this._clientFor);

  final ApiClient Function(String) _clientFor;

  /// Throws [ApiError] when the server cannot be reached.
  Future<ServerCheck> check(String apiBaseUrl) async {
    try {
      final body = await _clientFor(apiBaseUrl).get('mobile/health/');
      return body is Map && body['status'] == 'ok'
          ? ServerCheck.ok
          : ServerCheck.notOurs;
    } on ApiError catch (e) {
      if (e.status == 404) return ServerCheck.noMobileApi;
      rethrow;
    }
  }
}

final serverRepositoryProvider = Provider<ServerRepository>(
  (ref) => ServerRepository(ref.watch(apiClientFactoryProvider)),
);
