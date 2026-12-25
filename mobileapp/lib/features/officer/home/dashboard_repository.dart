import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/api/api_client.dart';
import '../../../core/api/signed_in_client.dart';
import '../../../core/models/officer.dart';

class DashboardRepository {
  const DashboardRepository(this._client);

  final ApiClient _client;

  Future<OfficerDay> today() async {
    final body = await _client.get('mobile/dashboard/');
    return OfficerDay.fromJson((body as Map).cast<String, dynamic>());
  }
}

final dashboardRepositoryProvider = Provider<DashboardRepository>(
  (ref) => DashboardRepository(ref.watch(apiClientProvider)),
);

/// Asked again after a scan and after a case is filed.
final dashboardProvider = FutureProvider.autoDispose<OfficerDay>(
  (ref) => ref.watch(dashboardRepositoryProvider).today(),
);
