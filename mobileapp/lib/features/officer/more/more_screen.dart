import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../../core/api/api_client.dart';
import '../../../core/config/preferences.dart';
import '../../../core/theme/spacing.dart';
import '../../../core/util/bn_digits.dart';
import '../../../core/widgets/app_scaffold.dart';
import '../../../core/widgets/buttons.dart';
import '../../../core/widgets/info_card.dart';
import '../../../l10n/app_localizations.dart';
import '../../auth/auth_controller.dart';
import '../../settings/language_card.dart';

/// Tasks, language, server, sign-out and what this app is.
class MoreScreen extends ConsumerWidget {
  const MoreScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l = AppLocalizations.of(context);
    final lang = ref.watch(localeProvider).languageCode;
    final me = ref.watch(meProvider);
    return AppScaffold(
      title: l.navMore,
      children: [
        Card(
          clipBehavior: Clip.antiAlias,
          child: Column(
            children: [
              if (me?.flags.canViewTasks ?? false)
                ListTile(
                  leading: const Icon(Icons.checklist),
                  title: Text(l.tasks),
                  trailing: const Icon(Icons.chevron_right),
                  onTap: () => context.push('/o/tasks'),
                ),
              ListTile(
                leading: const Icon(Icons.dns_outlined),
                title: Text(l.serverSettings),
                trailing: const Icon(Icons.chevron_right),
                onTap: () => context.push('/settings/server'),
              ),
            ],
          ),
        ),
        const LanguageCard(),
        InfoCard(
          title: l.about,
          rows: [
            InfoRow(l.appLabel, l.appName),
            InfoRow(l.appVersionLabel, localDigits(appVersion, lang)),
          ],
        ),
        const SizedBox(height: Space.xs),
        if (me != null)
          OutlineButton(
            label: l.logout,
            icon: Icons.logout,
            onPressed: ref.read(authProvider.notifier).signOut,
          ),
      ],
    );
  }
}
