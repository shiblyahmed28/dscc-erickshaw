import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../features/auth/login_screen.dart';
import '../../features/auth/splash_screen.dart';
import '../../features/citizen/citizen_shell.dart';
import '../../features/officer/officer_shell.dart';
import '../../features/placeholder_screen.dart';
import '../../features/role/role_screen.dart';
import '../../features/settings/server_settings_screen.dart';
import '../../features/settings/settings_screen.dart';
import '../../l10n/app_localizations.dart';

StatefulShellBranch _tab(
  String path,
  String Function(AppLocalizations) title,
  IconData icon, {
  bool settings = false,
}) => StatefulShellBranch(
  routes: [
    GoRoute(
      path: path,
      builder: (context, _) => PlaceholderScreen(
        title: title(AppLocalizations.of(context)),
        icon: icon,
        showSettings: settings,
      ),
    ),
  ],
);

/// The route table of `STRUCTURE.md`.
GoRouter buildRouter({String initialLocation = '/splash'}) => GoRouter(
  initialLocation: initialLocation,
  routes: [
    GoRoute(path: '/splash', builder: (_, _) => const SplashScreen()),
    GoRoute(path: '/role', builder: (_, _) => const RoleScreen()),
    GoRoute(path: '/login', builder: (_, _) => const LoginScreen()),
    GoRoute(
      path: '/signup',
      builder: (context, _) => PlaceholderScreen(
        title: AppLocalizations.of(context).signUp,
        icon: Icons.person_add_alt,
      ),
    ),
    GoRoute(path: '/settings', builder: (_, _) => const SettingsScreen()),
    GoRoute(
      path: '/settings/server',
      builder: (_, _) => const ServerSettingsScreen(),
    ),
    StatefulShellRoute.indexedStack(
      builder: (_, _, shell) => CitizenShell(shell: shell),
      branches: [
        _tab('/c/home', (l) => l.navHome, Icons.home_outlined),
        _tab('/c/apps', (l) => l.navApplications, Icons.description_outlined),
        _tab('/c/pay', (l) => l.navPayments, Icons.payments_outlined),
        _tab('/c/mine', (l) => l.navVehicles, Icons.electric_rickshaw),
        _tab(
          '/c/profile',
          (l) => l.navProfile,
          Icons.person_outline,
          settings: true,
        ),
      ],
    ),
    StatefulShellRoute.indexedStack(
      builder: (_, _, shell) => OfficerShell(shell: shell),
      branches: [
        _tab('/o/home', (l) => l.navHome, Icons.home_outlined),
        _tab('/o/search', (l) => l.navSearch, Icons.search),
        _tab('/o/scan', (l) => l.navScan, Icons.qr_code_scanner),
        _tab('/o/cases', (l) => l.navCases, Icons.gavel),
        _tab('/o/more', (l) => l.navMore, Icons.menu, settings: true),
      ],
    ),
  ],
);

final routerProvider = Provider<GoRouter>((ref) {
  final router = buildRouter();
  ref.onDispose(router.dispose);
  return router;
});
