import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/api/api_client.dart';
import '../../../core/api/signed_in_client.dart';
import '../../../core/models/next_action.dart';

class CitizenHomeRepository {
  const CitizenHomeRepository(this._client);

  final ApiClient _client;

  Future<CitizenHome> load() async =>
      CitizenHome.fromJson((await _client.get('citizen/home/') as Map).cast());
}

final citizenHomeRepositoryProvider = Provider<CitizenHomeRepository>(
  (ref) => CitizenHomeRepository(ref.watch(apiClientProvider)),
);

/// Asked again after a message is read and on the way back from the browser.
final citizenHomeProvider = FutureProvider.autoDispose<CitizenHome>(
  (ref) => ref.watch(citizenHomeRepositoryProvider).load(),
);
