import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../l10n/app_localizations.dart';

/// The citizen's five tabs.
class CitizenShell extends StatelessWidget {
  const CitizenShell({super.key, required this.shell});

  final StatefulNavigationShell shell;

  @override
  Widget build(BuildContext context) {
    final l = AppLocalizations.of(context);
    final tabs = [
      (Icons.home_outlined, Icons.home, l.navHome),
      (Icons.description_outlined, Icons.description, l.navApplications),
      (Icons.payments_outlined, Icons.payments, l.navPayments),
      (
        Icons.electric_rickshaw_outlined,
        Icons.electric_rickshaw,
        l.navVehicles,
      ),
      (Icons.person_outline, Icons.person, l.navProfile),
    ];
    return Scaffold(
      body: shell,
      bottomNavigationBar: NavigationBar(
        selectedIndex: shell.currentIndex,
        onDestinationSelected: (i) =>
            shell.goBranch(i, initialLocation: i == shell.currentIndex),
        destinations: [
          for (final (icon, selected, label) in tabs)
            NavigationDestination(
              icon: Icon(icon),
              selectedIcon: Icon(selected),
              label: label,
            ),
        ],
      ),
    );
  }
}
