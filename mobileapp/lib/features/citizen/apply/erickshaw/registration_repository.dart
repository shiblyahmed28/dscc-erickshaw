import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../../core/api/api_client.dart';
import '../../../../core/api/signed_in_client.dart';
import '../../../../core/models/bilingual.dart';
import '../../../../core/models/registration_form.dart';

/// The web wizard's own calls; only the reading of the form is the app's.
class RegistrationRepository {
  const RegistrationRepository(this._client);

  final ApiClient _client;

  /// Starts a draft; the details come from the profile. Returns its id.
  Future<String> start(String type) async =>
      (await _client.post('citizen/applications/', body: {'type': type})
              as Map)['id']
          as String;

  Future<RegistrationForm> form(String id) async => RegistrationForm.fromJson(
    (await _client.get('citizen/my-applications/$id/form/') as Map).cast(),
  );

  /// Saves one step; true when the server finds it complete.
  Future<bool> save(String id, String step, Map<String, dynamic> body) async =>
      (await _client.put('citizen/applications/$id/steps/$step/', body: body)
              as Map)['valid']
          as bool;

  Future<ChassisAnswer> chassis(String number, String saleCode) async =>
      ChassisAnswer.fromJson(
        (await _client.post(
          'citizen/chassis/',
          body: {'chassis_no': number, 'sale_code': saleCode},
        ) as Map).cast(),
      );

  Future<List<GarageChoice>> garages() async => listOf(
    await _client.get('citizen/garages/approved/'),
    GarageChoice.fromJson,
  );

  Future<List<ZoneChoice>> zones() async =>
      listOf(await _client.get('citizen/zones/'), ZoneChoice.fromJson);

  Future<void> submit(String id) =>
      _client.post('citizen/applications/$id/submit/');
}

final registrationRepositoryProvider = Provider<RegistrationRepository>(
  (ref) => RegistrationRepository(ref.watch(apiClientProvider)),
);

final registrationFormProvider = FutureProvider.autoDispose
    .family<RegistrationForm, String>(
      (ref, id) => ref.watch(registrationRepositoryProvider).form(id),
      retry: (_, _) => null,
    );

final garagesProvider = FutureProvider.autoDispose<List<GarageChoice>>(
  (ref) => ref.watch(registrationRepositoryProvider).garages(),
);

final zonesProvider = FutureProvider.autoDispose<List<ZoneChoice>>(
  (ref) => ref.watch(registrationRepositoryProvider).zones(),
);
