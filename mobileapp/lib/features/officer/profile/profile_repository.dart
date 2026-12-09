import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/api/api_client.dart';
import '../../../core/api/signed_in_client.dart';
import '../../../core/models/profile.dart';
import '../../../core/models/scan_result.dart';

class ProfileRepository {
  const ProfileRepository(this._client);

  final ApiClient _client;

  Future<Profile> fetch(ProfileType type, String id) async {
    final body = await _client.get('mobile/profile/${type.name}/$id/');
    return Profile.fromJson((body as Map).cast<String, dynamic>());
  }
}

final profileRepositoryProvider = Provider<ProfileRepository>(
  (ref) => ProfileRepository(ref.watch(apiClientProvider)),
);

final profileProvider = FutureProvider.autoDispose
    .family<Profile, (ProfileType, String)>(
      (ref, key) => ref.watch(profileRepositoryProvider).fetch(key.$1, key.$2),
    );
