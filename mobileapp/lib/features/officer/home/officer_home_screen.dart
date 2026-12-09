import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../../core/theme/app_colors.dart';
import '../../../core/theme/spacing.dart';
import '../../../core/widgets/empty_state.dart';
import '../../../core/widgets/info_card.dart';
import '../../../l10n/app_localizations.dart';
import '../../auth/auth_controller.dart';

/// Who is signed in; counts and recent scans arrive in M2.2.
class OfficerHomeScreen extends ConsumerWidget {
  const OfficerHomeScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l = AppLocalizations.of(context);
    final lang = Localizations.localeOf(context).languageCode;
    final me = ref.watch(meProvider);
    final police = me?.organisationKind == 'POLICE';
    return Scaffold(
      appBar: AppBar(
        title: Text(l.navHome),
        // the header colour says which organisation (UI_GUIDE)
        backgroundColor: police ? AppColors.blue : AppColors.green,
      ),
      body: me == null
          ? EmptyState(message: l.comingSoon, icon: Icons.home_outlined)
          : ListView(
              padding: const EdgeInsets.all(Space.m),
              children: [
                InfoCard(
                  title: me.name(lang),
                  rows: [
                    if (me.designation(lang).isNotEmpty)
                      InfoRow(l.designation, me.designation(lang)),
                    InfoRow(l.organisation, me.organisation(lang)),
                  ],
                ),
              ],
            ),
    );
  }
}
