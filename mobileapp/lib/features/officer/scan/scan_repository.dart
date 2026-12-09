import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/api/api_client.dart';
import '../../../core/api/signed_in_client.dart';
import '../../../core/models/scan_result.dart';

class ScanRepository {
  const ScanRepository(this._client);

  final ApiClient _client;

  Future<ScanResult> resolve(String token) async {
    final body = await _client.post('mobile/scan/', body: {'qr': token});
    return ScanResult.fromJson((body as Map).cast<String, dynamic>());
  }
}

final scanRepositoryProvider = Provider<ScanRepository>(
  (ref) => ScanRepository(ref.watch(apiClientProvider)),
);
