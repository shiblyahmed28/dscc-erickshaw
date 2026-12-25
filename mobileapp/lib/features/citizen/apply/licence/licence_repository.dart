import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../../core/api/api_client.dart';
import '../../../../core/api/signed_in_client.dart';
import '../../../../core/models/licence_form.dart';

/// The web's own calls for a driving or garage licence; only the reading of
/// the form is the app's.
class LicenceRepository {
  const LicenceRepository(this._client);

  final ApiClient _client;

  static const _base = 'citizen/licence-applications/';

  /// Starts an application and returns its id. [type] is the server's name.
  Future<String> start(String type) async =>
      (await _client.post(_base, body: {'type': type}) as Map)['id'] as String;

  Future<LicenceForm> form(String id) async => LicenceForm.fromJson(
    (await _client.get('citizen/my-licence-forms/$id/') as Map).cast(),
  );

  Future<void> save(String id, String section, Map<String, Object> values) =>
      _client.put(
        '$_base$id/form/',
        body: {
          'sections': {section: values},
        },
      );

  Future<void> attach(String id, String key, String fileId) => _client.post(
    '$_base$id/documents/',
    body: {
      'documents': {
        key: [fileId],
      },
    },
  );

  /// Also sends a returned application back to the office.
  Future<void> submit(String id) => _client.post('$_base$id/submit/');
}

final licenceRepositoryProvider = Provider<LicenceRepository>(
  (ref) => LicenceRepository(ref.watch(apiClientProvider)),
);

final licenceFormProvider = FutureProvider.autoDispose
    .family<LicenceForm, String>(
      (ref, id) => ref.watch(licenceRepositoryProvider).form(id),
      retry: (_, _) => null,
    );
