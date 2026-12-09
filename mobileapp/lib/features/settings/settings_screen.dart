import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/config/preferences.dart';
import '../../core/theme/spacing.dart';
import '../../core/widgets/app_scaffold.dart';
import '../../core/widgets/buttons.dart';
import '../../l10n/app_localizations.dart';
import '../auth/auth_controller.dart';

class SettingsScreen extends ConsumerWidget {
  const SettingsScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l = AppLocalizations.of(context);
    final lang = ref.watch(localeProvider).languageCode;
    final me = ref.watch(meProvider);
    return AppScaffold(
      title: l.settings,
      children: [
        Card(
          child: Padding(
            padding: const EdgeInsets.all(Space.m),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                Text(
                  l.language,
                  style: const TextStyle(fontWeight: FontWeight.w700),
                ),
                const SizedBox(height: Space.s),
                SegmentedButton<String>(
                  segments: [
                    ButtonSegment(value: 'bn', label: Text(l.languageBangla)),
                    ButtonSegment(value: 'en', label: Text(l.languageEnglish)),
                  ],
                  selected: {lang},
                  onSelectionChanged: (v) =>
                      ref.read(localeProvider.notifier).set(v.first),
                ),
              ],
            ),
          ),
        ),
        Card(
          child: ListTile(
            leading: const Icon(Icons.dns_outlined),
            title: Text(l.serverSettings),
            trailing: const Icon(Icons.chevron_right),
            onTap: () => context.push('/settings/server'),
          ),
        ),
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
