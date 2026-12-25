import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/api/api_client.dart';
import '../../../core/api/api_error.dart';
import '../../../core/api/signed_in_client.dart';
import '../../../core/config/saved_answers.dart';
import '../../../core/models/mine.dart';
import '../../auth/auth_controller.dart';

class MineRepository {
  const MineRepository(this._client, this._saved, this._userId);

  final ApiClient _client;
  final SavedAnswers _saved;
  final String? _userId;

  static const _page = 'mine';

  /// The server's answer; without internet, the last one the phone kept.
  Future<Mine> all() async {
    final userId = _userId;
    try {
      final answer = (await _client.get('citizen/mine/') as Map)
          .cast<String, dynamic>();
      if (userId != null) {
        await _saved.write(userId, _page, answer, now: DateTime.now());
      }
      return Mine.fromJson(answer);
    } on ApiError catch (e) {
      final unreached =
          e.kind == ApiErrorKind.offline || e.kind == ApiErrorKind.timeout;
      final kept = unreached && userId != null
          ? _saved.read(userId, _page)
          : null;
      if (kept == null) rethrow;
      return Mine.fromJson(kept.answer, savedAt: kept.at);
    }
  }

  /// Starts a renewal and returns the id of its application.
  Future<String> renew(MineCard card) async {
    final made = card.isVehicle
        ? await _client.post('citizen/vehicles/${card.id}/fitness-renewal/')
        : await _client.post(
            'citizen/licence-applications/',
            body: {'type': 'LICENCE_RENEWAL', 'renews': card.id},
          );
    return (made as Map)['id'] as String;
  }

  static String paper(MineCard card, Paper paper) =>
      'citizen/mine/${card.isVehicle ? 'vehicles' : 'licences'}/${card.id}'
      '/${paper.code}/';
}

final mineRepositoryProvider = Provider<MineRepository>(
  (ref) => MineRepository(
    ref.watch(apiClientProvider),
    ref.watch(savedAnswersProvider),
    ref.watch(meProvider)?.id,
  ),
);

final mineProvider = FutureProvider.autoDispose<Mine>(
  (ref) => ref.watch(mineRepositoryProvider).all(),
);
