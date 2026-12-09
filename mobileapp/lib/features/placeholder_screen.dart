import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../core/widgets/buttons.dart';
import '../core/widgets/empty_state.dart';
import '../l10n/app_localizations.dart';

/// A tab or page that a later sub-phase fills in.
class PlaceholderScreen extends StatelessWidget {
  const PlaceholderScreen({
    super.key,
    required this.title,
    required this.icon,
    this.showSettings = false,
  });

  final String title;
  final IconData icon;
  final bool showSettings;

  @override
  Widget build(BuildContext context) {
    final l = AppLocalizations.of(context);
    return Scaffold(
      appBar: AppBar(title: Text(title)),
      body: EmptyState(
        message: l.comingSoon,
        icon: icon,
        action: showSettings
            ? OutlineButton(
                label: l.settings,
                icon: Icons.settings_outlined,
                onPressed: () => context.push('/settings'),
              )
            : null,
      ),
    );
  }
}
