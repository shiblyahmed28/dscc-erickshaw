import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../../core/api/api_error.dart';
import '../../../core/models/notification.dart';
import '../../../core/router/citizen_links.dart';
import '../../../core/theme/app_colors.dart';
import '../../../core/theme/spacing.dart';
import '../../../core/util/bn_digits.dart';
import '../../../core/widgets/empty_state.dart';
import '../../../core/widgets/load_error.dart';
import '../../../core/widgets/loading_view.dart';
import '../../../l10n/app_localizations.dart';
import 'notifications_controller.dart';

/// The citizen's messages; a tap reads one and opens the page it is about.
class NotificationsScreen extends ConsumerWidget {
  const NotificationsScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l = AppLocalizations.of(context);
    final inbox = ref.watch(notificationsProvider);
    final loaded = inbox.value;
    return Scaffold(
      appBar: AppBar(
        title: Text(l.notifications),
        actions: [
          if ((loaded?.unread ?? 0) > 0)
            IconButton(
              tooltip: l.markAllRead,
              icon: const Icon(Icons.done_all),
              onPressed: () => _try(
                context,
                ref.read(notificationsProvider.notifier).markAllRead,
              ),
            ),
        ],
      ),
      body: SafeArea(
        child: RefreshIndicator(
          onRefresh: () =>
              refreshOrSay(context, ref.refresh(notificationsProvider.future)),
          child: ListView(
            padding: const EdgeInsets.all(Space.m),
            physics: const AlwaysScrollableScrollPhysics(),
            children: [
              if (loaded == null)
                if (inbox.hasError && !inbox.isLoading)
                  LoadError(
                    error: inbox.error,
                    onRetry: () => ref.invalidate(notificationsProvider),
                  )
                else
                  const LoadingView()
              else if (loaded.messages.isEmpty)
                EmptyState(
                  message: l.noNotifications,
                  icon: Icons.notifications_none,
                )
              else
                for (final message in loaded.messages)
                  _MessageCard(message: message),
            ],
          ),
        ),
      ),
    );
  }
}

Future<void> _try(BuildContext context, Future<void> Function() call) async {
  try {
    await call();
  } on ApiError catch (e) {
    if (!context.mounted) return;
    final lang = Localizations.localeOf(context).languageCode;
    ScaffoldMessenger.of(context).showSnackBar(
      SnackBar(content: Text(e.text(AppLocalizations.of(context), lang))),
    );
  }
}

class _MessageCard extends ConsumerWidget {
  const _MessageCard({required this.message});

  final InboxMessage message;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l = AppLocalizations.of(context);
    final lang = Localizations.localeOf(context).languageCode;
    final path = portalPath(message.link);
    return Padding(
      padding: const EdgeInsets.only(bottom: Space.s),
      child: Card(
        clipBehavior: Clip.antiAlias,
        color: message.read ? null : AppColors.greenSoft,
        child: ListTile(
          leading: message.read
              ? const Icon(Icons.drafts_outlined, color: AppColors.grey)
              : Icon(
                  Icons.mark_email_unread_outlined,
                  color: AppColors.green,
                  semanticLabel: l.unreadLabel,
                ),
          title: Text(
            message.subject,
            style: TextStyle(
              fontWeight: message.read ? FontWeight.w500 : FontWeight.w700,
            ),
          ),
          subtitle: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(message.body),
              const SizedBox(height: Space.xs),
              Text(
                formatDateTime(message.createdAt, lang),
                style: const TextStyle(fontSize: 12, color: AppColors.ink2),
              ),
            ],
          ),
          trailing: path == null ? null : const Icon(Icons.chevron_right),
          onTap: () async {
            await _try(
              context,
              () => ref.read(notificationsProvider.notifier).markRead(message),
            );
            if (path == null || !context.mounted) return;
            await openCitizenTarget(context, ref, path);
          },
        ),
      ),
    );
  }
}
