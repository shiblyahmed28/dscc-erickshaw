import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/api/api_error.dart';
import '../../core/auth/auth_gateway.dart';
import '../../core/auth/session.dart';
import '../../core/config/app_config.dart';
import '../../core/config/preferences.dart';
import '../../core/models/me.dart';
import 'auth_repository.dart';

sealed class AuthState {
  const AuthState();
}

/// Start-up: the saved session is not read yet.
class AuthUnknown extends AuthState {
  const AuthUnknown();
}

/// Why the user is on the sign-in screen.
enum SignedOutReason { none, sessionEnded, signInFailed, refused }

class AuthSignedOut extends AuthState {
  const AuthSignedOut({this.reason = SignedOutReason.none, this.error});

  final SignedOutReason reason;
  final ApiError? error;
}

class AuthSigningIn extends AuthState {
  const AuthSigningIn();
}

class AuthSignedIn extends AuthState {
  const AuthSignedIn(this.me);

  final Me me;
}

/// An officer's account chosen as citizen, or the reverse.
class AuthWrongRole extends AuthState {
  const AuthWrongRole(this.chosen);

  final AppRole chosen;
}

/// A saved session that cannot be checked now (no network): try again.
class AuthUnavailable extends AuthState {
  const AuthUnavailable(this.error);

  final ApiError error;
}

class AuthController extends Notifier<AuthState> {
  AuthRepository get _repository => ref.read(authRepositoryProvider);

  String get _issuer => ref.read(configProvider).keycloakIssuer;

  @override
  AuthState build() {
    final session = ref.watch(sessionProvider);
    session.onExpired = () =>
        state = const AuthSignedOut(reason: SignedOutReason.sessionEnded);
    return const AuthUnknown();
  }

  /// From the splash screen.
  Future<void> restore() async {
    state = const AuthUnknown();
    final renewal = await _repository.restore(_issuer);
    switch (renewal) {
      case null:
        state = const AuthSignedOut();
      case Renewal.expired:
        await _repository.forget();
        state = const AuthSignedOut(reason: SignedOutReason.sessionEnded);
      case Renewal.unreachable:
        state = const AuthUnavailable(ApiError(kind: ApiErrorKind.offline));
      case Renewal.ok:
        await _loadMe(keepSessionWhenOffline: true);
    }
  }

  Future<void> signIn() async {
    final role = ref.read(roleProvider);
    if (role == null || state is AuthSigningIn) return;
    state = const AuthSigningIn();
    try {
      await _repository.signIn(
        role: role,
        issuer: _issuer,
        lang: ref.read(localeProvider).languageCode,
      );
    } on SignInCancelled {
      state = const AuthSignedOut();
      return;
    } on Exception {
      state = const AuthSignedOut(reason: SignedOutReason.signInFailed);
      return;
    }
    await _loadMe(keepSessionWhenOffline: false);
  }

  Future<void> _loadMe({required bool keepSessionWhenOffline}) async {
    try {
      state = AuthSignedIn(await _repository.me());
    } on ApiError catch (e) {
      if (e.code == 'WRONG_APP_ROLE') {
        // The tokens are kept so that "another account" can end the session.
        state = AuthWrongRole(ref.read(roleProvider) ?? AppRole.citizen);
      } else if (e.kind == ApiErrorKind.refused) {
        await _repository.forget();
        state = AuthSignedOut(reason: SignedOutReason.refused, error: e);
      } else if (keepSessionWhenOffline) {
        state = AuthUnavailable(e);
      } else {
        await _repository.forget();
        state = AuthSignedOut(reason: SignedOutReason.refused, error: e);
      }
    }
  }

  /// Wrong role: choose the other one and sign in with the same account.
  Future<void> switchRole() async {
    final current = state;
    if (current is! AuthWrongRole) return;
    final other = current.chosen == AppRole.citizen
        ? AppRole.officer
        : AppRole.citizen;
    await ref.read(roleProvider.notifier).set(other);
    await _repository.forget();
    state = const AuthSignedOut();
    await signIn();
  }

  Future<void> signOut() async {
    await _repository.signOut();
    await _repository.forgetScans();
    state = const AuthSignedOut();
  }

  /// The saved server address changed: that session belongs elsewhere.
  Future<void> serverChanged() async {
    await _repository.forget();
    await _repository.forgetScans();
    state = const AuthSignedOut();
  }
}

final authProvider = NotifierProvider<AuthController, AuthState>(
  AuthController.new,
);

/// The signed-in user, or null.
final meProvider = Provider<Me?>((ref) {
  final state = ref.watch(authProvider);
  return state is AuthSignedIn ? state.me : null;
});
