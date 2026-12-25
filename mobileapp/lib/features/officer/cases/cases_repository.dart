import 'dart:typed_data';

import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/api/api_client.dart';
import '../../../core/api/signed_in_client.dart';
import '../../../core/models/case_preview.dart';
import '../../../core/models/offence.dart';
import '../../../core/models/officer.dart';
import '../../../core/models/scan_result.dart';

/// A photo taken for a case, held in memory only.
class CasePhoto {
  const CasePhoto(this.name, this.bytes);

  final String name;
  final Uint8List bytes;
}

class CasesRepository {
  const CasesRepository(this._client);

  final ApiClient _client;

  Future<CaseOptions> options() async {
    final body = await _client.get('mobile/offences/');
    return CaseOptions.fromJson((body as Map).cast<String, dynamic>());
  }

  Future<CasePreview> preview(
    ProfileType type,
    String id,
    List<String> codes,
  ) async {
    final body = await _client.post(
      'mobile/cases/preview/',
      body: {
        'profile_type': type.name,
        'profile_id': id,
        'offence_codes': codes,
      },
    );
    return CasePreview.fromJson((body as Map).cast<String, dynamic>());
  }

  /// The signed-in officer's own cases, newest first.
  Future<CasePage> mine({required String period, required int page}) async {
    final body = await _client.get(
      'mobile/cases/',
      query: {
        'mine': '1',
        if (period.isNotEmpty) 'period': period,
        'page': '$page',
      },
    );
    return CasePage.fromJson((body as Map).cast<String, dynamic>());
  }

  Future<CaseDetail> detail(String id) async {
    final body = await _client.get('mobile/cases/$id/');
    return CaseDetail.fromJson((body as Map).cast<String, dynamic>());
  }

  /// The same `key` sent twice files once.
  Future<CaseResult> file({
    required ProfileType type,
    required String id,
    required List<String> codes,
    required String divisionId,
    required String place,
    required String note,
    required List<CasePhoto> photos,
    required String key,
  }) async {
    final form = FormData()
      ..fields.addAll([
        MapEntry('profile_type', type.name),
        MapEntry('profile_id', id),
        for (final code in codes) MapEntry('offence_codes', code),
        MapEntry('police_division_id', divisionId),
        MapEntry('place', place),
        MapEntry('note', note),
      ])
      ..files.addAll([
        for (final photo in photos)
          MapEntry(
            'photos',
            MultipartFile.fromBytes(photo.bytes, filename: photo.name),
          ),
      ]);
    final body = await _client.post(
      'mobile/cases/',
      body: form,
      options: Options(headers: {'Idempotency-Key': key}),
    );
    return CaseResult.fromJson((body as Map).cast<String, dynamic>());
  }
}

final casesRepositoryProvider = Provider<CasesRepository>(
  (ref) => CasesRepository(ref.watch(apiClientProvider)),
);

final caseOptionsProvider = FutureProvider.autoDispose<CaseOptions>(
  (ref) => ref.watch(casesRepositoryProvider).options(),
);

final caseDetailProvider = FutureProvider.autoDispose
    .family<CaseDetail, String>(
      (ref, id) => ref.watch(casesRepositoryProvider).detail(id),
    );
