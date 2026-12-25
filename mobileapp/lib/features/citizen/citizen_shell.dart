import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../l10n/app_localizations.dart';
import 'applications/applications_repository.dart';
import 'home/home_repository.dart';
import 'mine/mine_repository.dart';
import 'payments/payments_repository.dart';
import 'profile/profile_repository.dart';

/// The citizen's five tabs.
class CitizenShell extends ConsumerStatefulWidget {
  const CitizenShell({super.key, required this.shell});

  final StatefulNavigationShell shell;

  @override
  ConsumerState<CitizenShell> createState() => _CitizenShellState();
}

class _CitizenShellState extends ConsumerState<CitizenShell> {
  /// Work done in the browser tab changes what waits for the citizen.
  late final _lifecycle = AppLifecycleListener(
    onResume: () {
      ref.invalidate(citizenHomeProvider);
      ref.invalidate(citizenProfileProvider);
      ref.invalidate(myApplicationsProvider);
      ref.invalidate(applicationDetailProvider);
      ref.invalidate(myPaymentsProvider);
      ref.invalidate(mineProvider);
    },
  );

  @override
  void initState() {
    super.initState();
    _lifecycle; // starts listening
  }

  @override
  void dispose() {
    _lifecycle.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final l = AppLocalizations.of(context);
    final shell = widget.shell;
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
