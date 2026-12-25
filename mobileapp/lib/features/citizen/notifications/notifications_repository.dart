import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/api/api_client.dart';
import '../../../core/api/signed_in_client.dart';
import '../../../core/models/notification.dart';

class NotificationsRepository {
  const NotificationsRepository(this._client);

  final ApiClient _client;

  Future<Inbox> load() async => Inbox.fromJson(
    (await _client.get('citizen/notifications/') as Map).cast(),
  );

  /// The number still unread; `all` marks every message.
  Future<int> markRead(String id) async {
    final body = await _client.post('citizen/notifications/$id/read/');
    return (body as Map)['unread'] as int;
  }
}

final notificationsRepositoryProvider = Provider<NotificationsRepository>(
  (ref) => NotificationsRepository(ref.watch(apiClientProvider)),
);
