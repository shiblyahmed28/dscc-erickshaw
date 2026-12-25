import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/widgets/app_scaffold.dart';
import '../../core/widgets/buttons.dart';
import '../../l10n/app_localizations.dart';
import '../auth/auth_controller.dart';
import 'about_card.dart';
import 'language_card.dart';

class SettingsScreen extends ConsumerWidget {
  const SettingsScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l = AppLocalizations.of(context);
    final me = ref.watch(meProvider);
    return AppScaffold(
      title: l.settings,
      children: [
        const LanguageCard(),
        Card(
          child: ListTile(
            leading: const Icon(Icons.dns_outlined),
            title: Text(l.serverSettings),
            trailing: const Icon(Icons.chevron_right),
            onTap: () => context.push('/settings/server'),
          ),
        ),
        const AboutCard(),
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
