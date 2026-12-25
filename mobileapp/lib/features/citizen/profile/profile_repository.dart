import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/api/api_client.dart';
import '../../../core/api/signed_in_client.dart';
import '../../../core/models/citizen_profile.dart';

class CitizenProfileRepository {
  const CitizenProfileRepository(this._client);

  final ApiClient _client;

  Future<CitizenProfile> load() async {
    final (me, account) = await (
      _client.get('citizen/me/'),
      _client.get('iam/me/'),
    ).wait;
    return CitizenProfile.fromJson(
      (me! as Map).cast(),
      (account! as Map).cast(),
    );
  }

  /// The address the code went to; the same answer for every contact.
  Future<String> sendContactCode(String contact, String lang) async {
    final body = await _client.post(
      'iam/me/contact/code/',
      body: {'contact': contact, 'lang': lang},
    );
    return (body as Map)['contact_hint'] as String;
  }

  Future<void> confirmContact(String contact, String code) => _client.post(
    'iam/me/contact/confirm/',
    body: {'contact': contact, 'code': code},
  );
}

final citizenProfileRepositoryProvider = Provider<CitizenProfileRepository>(
  (ref) => CitizenProfileRepository(ref.watch(apiClientProvider)),
);

final citizenProfileProvider = FutureProvider.autoDispose<CitizenProfile>(
  (ref) => ref.watch(citizenProfileRepositoryProvider).load(),
);
