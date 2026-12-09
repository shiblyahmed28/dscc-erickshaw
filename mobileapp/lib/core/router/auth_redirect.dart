import '../../features/auth/auth_controller.dart';

bool _open(String location) => location.startsWith('/settings');

/// Where a signed-in or signed-out user may be; null keeps the location.
String? authRedirect(AuthState state, String location) {
  switch (state) {
    case AuthUnknown() || AuthUnavailable():
      return location == '/splash' || _open(location) ? null : '/splash';
    case AuthSignedOut() || AuthSigningIn():
      if (location == '/role' || location == '/signup' || _open(location)) {
        return null;
      }
      return '/role';
    case AuthWrongRole():
      return location == '/wrong-role' ? null : '/wrong-role';
    case AuthSignedIn(:final me):
      final prefix = me.isStaff ? '/o/' : '/c/';
      if (location.startsWith(prefix) || _open(location)) return null;
      return '${prefix}home';
  }
}
