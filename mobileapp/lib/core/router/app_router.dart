import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../features/auth/auth_controller.dart';
import '../../features/auth/splash_screen.dart';
import '../../features/auth/wrong_role_screen.dart';
import '../../features/citizen/applications/application_detail_screen.dart';
import '../../features/citizen/applications/applications_screen.dart';
import '../../features/citizen/apply/chooser/chooser_screen.dart';
import '../../features/citizen/apply/erickshaw/registration_form_screen.dart';
import '../../features/citizen/apply/licence/licence_form_screen.dart';
import '../../features/citizen/apply/licence/licence_start_screen.dart';
import '../../features/citizen/apply/erickshaw/start_screen.dart';
import '../../features/citizen/apply/erickshaw/submitted_screen.dart';
import '../../features/citizen/home/citizen_home_screen.dart';
import '../../features/citizen/citizen_shell.dart';
import '../../features/citizen/mine/mine_screen.dart';
import '../../features/citizen/notifications/notifications_screen.dart';
import '../../features/citizen/payments/pay_screen.dart';
import '../../features/citizen/payments/payments_screen.dart';
import '../../features/citizen/profile/citizen_profile_screen.dart';
import '../../features/citizen/signup/signup_screen.dart';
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
import '../../features/officer/tags/tag_check_screen.dart';
import '../../features/role/role_screen.dart';
import '../../features/settings/server_settings_screen.dart';
import '../../features/settings/settings_screen.dart';
import '../models/case_preview.dart';
import '../models/scan_result.dart';
import 'auth_redirect.dart';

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
      path: '/o/profile/vehicle/:id/tags',
      builder: (_, state) =>
          TagCheckScreen(vehicle: state.pathParameters['id']!),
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
    GoRoute(path: '/signup', builder: (_, _) => const SignUpScreen()),
    GoRoute(
      path: '/c/applications/:id',
      builder: (_, state) =>
          ApplicationDetailScreen(id: state.pathParameters['id']!),
    ),
    GoRoute(path: '/c/apply', builder: (_, _) => const ChooserScreen()),
    GoRoute(path: '/c/apply/new', builder: (_, _) => const StartScreen()),
    GoRoute(
      path: '/c/apply/:id',
      builder: (_, state) =>
          RegistrationFormScreen(id: state.pathParameters['id']!),
    ),
    GoRoute(
      path: '/c/apply/:id/done',
      builder: (_, state) => SubmittedScreen(id: state.pathParameters['id']!),
    ),
    GoRoute(
      path: '/c/licences/driving',
      builder: (_, _) => const LicenceStartScreen.driving(),
    ),
    GoRoute(
      path: '/c/licences/garage',
      builder: (_, _) => const LicenceStartScreen.garage(),
    ),
    GoRoute(
      path: '/c/licence-forms/:id',
      builder: (_, state) => LicenceFormScreen(id: state.pathParameters['id']!),
    ),
    GoRoute(
      path: '/c/bills/:id',
      builder: (_, state) => PayScreen(billId: state.pathParameters['id']!),
    ),
    GoRoute(
      path: '/c/notifications',
      builder: (_, _) => const NotificationsScreen(),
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
        _screen('/c/apps', const ApplicationsScreen()),
        _screen('/c/pay', const PaymentsScreen()),
        _screen('/c/mine', const MineScreen()),
        _screen('/c/profile', const CitizenProfileScreen()),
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
