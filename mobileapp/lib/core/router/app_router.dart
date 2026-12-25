import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../features/auth/auth_controller.dart';
import '../../features/auth/splash_screen.dart';
import '../../features/auth/wrong_role_screen.dart';
import '../../features/citizen/home/citizen_home_screen.dart';
import '../../features/citizen/citizen_shell.dart';
import '../../features/officer/cases/case_detail_screen.dart';
import '../../features/officer/cases/case_success_screen.dart';
import '../../features/officer/cases/cases_screen.dart';
import '../../features/officer/cases/file_case_screen.dart';
import '../../features/officer/home/officer_home_screen.dart';
import '../../features/officer/more/more_screen.dart';
import '../../features/officer/more/tasks_screen.dart';
import '../../features/officer/officer_shell.dart';
import '../../features/officer/profile/profile_screen.dart';
import '../../features/officer/scan/scan_screen.dart';
import '../../features/officer/search/search_screen.dart';
import '../../features/placeholder_screen.dart';
import '../../features/role/role_screen.dart';
import '../../features/settings/server_settings_screen.dart';
import '../../features/settings/settings_screen.dart';
import '../../l10n/app_localizations.dart';
import '../models/case_preview.dart';
import '../models/scan_result.dart';
import 'auth_redirect.dart';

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

StatefulShellBranch _screen(String path, Widget screen) => StatefulShellBranch(
  routes: [GoRoute(path: path, builder: (_, _) => screen)],
);

/// The route table of `STRUCTURE.md`.
GoRouter buildRouter({
  String initialLocation = '/splash',
  Listenable? refreshListenable,
  AuthState Function()? auth,
}) => GoRouter(
  initialLocation: initialLocation,
  refreshListenable: refreshListenable,
  redirect: auth == null
      ? null
      : (_, state) => authRedirect(auth(), state.matchedLocation),
  routes: [
    GoRoute(path: '/splash', builder: (_, _) => const SplashScreen()),
    GoRoute(path: '/role', builder: (_, _) => const RoleScreen()),
    GoRoute(path: '/wrong-role', builder: (_, _) => const WrongRoleScreen()),
    GoRoute(
      path: '/o/profile/:type/:id',
      builder: (_, state) => ProfileScreen(
        type: ProfileType.values.byName(state.pathParameters['type']!),
        id: state.pathParameters['id']!,
        summary: state.extra as ScanSummary?,
      ),
    ),
    GoRoute(
      path: '/o/profile/:type/:id/case',
      builder: (_, state) => FileCaseScreen(
        type: ProfileType.values.byName(state.pathParameters['type']!),
        id: state.pathParameters['id']!,
      ),
    ),
    GoRoute(
      path: '/o/profile/:type/:id/case/done',
      // the numbers travel with the navigation: without them, show the profile
      redirect: (_, state) => state.extra is CaseResult
          ? null
          : '/o/profile/${state.pathParameters['type']}'
                '/${state.pathParameters['id']}',
      builder: (_, state) =>
          CaseSuccessScreen(result: state.extra! as CaseResult),
    ),
    GoRoute(
      path: '/o/cases/:id',
      builder: (_, state) => CaseDetailScreen(id: state.pathParameters['id']!),
    ),
    GoRoute(path: '/o/tasks', builder: (_, _) => const TasksScreen()),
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
        _screen('/c/home', const CitizenHomeScreen()),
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
        _screen('/o/home', const OfficerHomeScreen()),
        _screen('/o/search', const OfficerSearchScreen()),
        _screen('/o/scan', const ScanScreen()),
        _screen('/o/cases', const CasesScreen()),
        _screen('/o/more', const MoreScreen()),
      ],
    ),
  ],
);

/// Tests start somewhere else.
final initialLocationProvider = Provider<String>((ref) => '/splash');

final routerProvider = Provider<GoRouter>((ref) {
  // the router re-checks where it is whenever the sign-in state changes
  final changes = ValueNotifier(0);
  ref.listen(authProvider, (_, _) => changes.value++);
  final router = buildRouter(
    initialLocation: ref.watch(initialLocationProvider),
    refreshListenable: changes,
    auth: () => ref.read(authProvider),
  );
  ref.onDispose(() {
    router.dispose();
    changes.dispose();
  });
  return router;
});
