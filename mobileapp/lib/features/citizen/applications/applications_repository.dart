import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/api/api_client.dart';
import '../../../core/api/signed_in_client.dart';
import '../../../core/models/application.dart';
import '../../../core/models/bilingual.dart';
import '../../../core/models/slot.dart';
import '../../../core/widgets/document_picker.dart';

class ApplicationsRepository {
  const ApplicationsRepository(this._client);

  final ApiClient _client;

  Future<List<MyApplication>> mine() async => listOf(
    await _client.get('citizen/my-applications/'),
    MyApplication.fromJson,
  );

  Future<ApplicationDetail> detail(String id) async =>
      ApplicationDetail.fromJson(
        (await _client.get('citizen/my-applications/$id/') as Map).cast(),
      );

  Future<BookingOptions> booking(String id) async => BookingOptions.fromJson(
    (await _client.get('citizen/my-applications/$id/booking/') as Map).cast(),
  );

  /// Sends a file and returns its id.
  Future<String> upload(PickedDocument document) async {
    final body = await _client.post(
      'citizen/files/',
      body: FormData()
        ..fields.add(const MapEntry('purpose', 'APPLICATION_DOC'))
        ..files.add(
          MapEntry(
            'file',
            MultipartFile.fromBytes(document.bytes, filename: document.name),
          ),
        ),
    );
    return (body as Map)['id'] as String;
  }

  Future<void> answer(
    String id,
    String questionId,
    String text,
    List<String> fileIds,
  ) => _client.post(
    'citizen/applications/$id/clarifications/$questionId/answer/',
    body: {'answer': text, 'file_ids': fileIds},
  );

  Future<void> addDocument(String id, String type, String fileId) =>
      _client.post(
        'citizen/applications/$id/documents/',
        body: {'doc_type': type, 'file_id': fileId},
      );

  Future<void> resubmit(String id, String note) =>
      _client.post('citizen/applications/$id/resubmit/', body: {'note': note});

  Future<void> withdraw(
    String id,
    String reason, {
    required bool licence,
  }) => _client.post(
    'citizen/${licence ? 'licence-applications' : 'applications'}/$id/withdraw/',
    body: {'reason': reason},
  );

  Future<void> bookSlot(String id, String slotId) =>
      _client.post('citizen/applications/$id/booking/', body: {'slot': slotId});

  Future<void> proposeDates(String id, List<String> dates, String note) =>
      _client.post(
        'citizen/applications/$id/booking/',
        body: {'dates': dates, 'note': note},
      );

  Future<void> cancelBooking(String id) =>
      _client.post('citizen/applications/$id/booking/cancel/');
}

final applicationsRepositoryProvider = Provider<ApplicationsRepository>(
  (ref) => ApplicationsRepository(ref.watch(apiClientProvider)),
);

final myApplicationsProvider = FutureProvider.autoDispose<List<MyApplication>>(
  (ref) => ref.watch(applicationsRepositoryProvider).mine(),
);

final applicationDetailProvider = FutureProvider.autoDispose
    .family<ApplicationDetail, String>(
      (ref, id) => ref.watch(applicationsRepositoryProvider).detail(id),
    );

final bookingOptionsProvider = FutureProvider.autoDispose
    .family<BookingOptions, String>(
      (ref, id) => ref.watch(applicationsRepositoryProvider).booking(id),
    );
