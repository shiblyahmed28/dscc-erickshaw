import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/models/notification.dart';
import '../home/home_repository.dart';
import 'notifications_repository.dart';

class NotificationsController extends AsyncNotifier<Inbox> {
  static const _all = 'all';

  NotificationsRepository get _repository =>
      ref.read(notificationsRepositoryProvider);

  @override
  Future<Inbox> build() => ref.watch(notificationsRepositoryProvider).load();

  Future<void> markAllRead() => _mark(_all);

  Future<void> markRead(InboxMessage message) =>
      message.read ? Future.value() : _mark(message.id);

  /// Throws an `ApiError` when the server did not take it.
  Future<void> _mark(String id) async {
    final unread = await _repository.markRead(id);
    if (!ref.mounted) return;
    final inbox = state.value;
    if (inbox != null) {
      state = AsyncData(
        Inbox(
          unread: unread,
          messages: [
            for (final m in inbox.messages)
              id == _all || m.id == id ? m.asRead() : m,
          ],
        ),
      );
    }
    ref.invalidate(citizenHomeProvider); // the number on the bell
  }
}

final notificationsProvider =
    AsyncNotifierProvider.autoDispose<NotificationsController, Inbox>(
      NotificationsController.new,
    );
