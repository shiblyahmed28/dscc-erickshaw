import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/config/preferences.dart';
import '../../core/widgets/alert_banner.dart';
import '../../core/widgets/app_scaffold.dart';
import '../../core/widgets/buttons.dart';
import '../../l10n/app_localizations.dart';
import 'auth_controller.dart';

/// "This account is an officer's: choose officer" (and the reverse).
class WrongRoleScreen extends ConsumerWidget {
  const WrongRoleScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l = AppLocalizations.of(context);
    final state = ref.watch(authProvider);
    final citizen = state is! AuthWrongRole || state.chosen == AppRole.citizen;
    final controller = ref.read(authProvider.notifier);
    return AppScaffold(
      title: l.wrongRoleTitle,
      children: [
        AlertBanner(
          message: citizen ? l.wrongRoleIsOfficer : l.wrongRoleIsCitizen,
        ),
        PrimaryButton(
          label: citizen ? l.switchToOfficer : l.switchToCitizen,
          icon: Icons.swap_horiz,
          onPressed: controller.switchRole,
        ),
        OutlineButton(label: l.otherAccount, onPressed: controller.signOut),
      ],
    );
  }
}
