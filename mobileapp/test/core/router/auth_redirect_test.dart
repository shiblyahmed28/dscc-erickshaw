import 'package:dscc_erickshaw/core/api/api_error.dart';
import 'package:dscc_erickshaw/core/config/preferences.dart';
import 'package:dscc_erickshaw/core/models/me.dart';
import 'package:dscc_erickshaw/core/router/auth_redirect.dart';
import 'package:dscc_erickshaw/features/auth/auth_controller.dart';
import 'package:flutter_test/flutter_test.dart';

const _citizen = AuthSignedIn(Me(userType: 'CITIZEN', id: 'c'));
const _officer = AuthSignedIn(Me(userType: 'STAFF', id: 'o'));

void main() {
  test('before the session is read, only the splash and settings', () {
    expect(authRedirect(const AuthUnknown(), '/c/home'), '/splash');
    expect(authRedirect(const AuthUnknown(), '/splash'), isNull);
    expect(
      authRedirect(
        const AuthUnavailable(ApiError(kind: ApiErrorKind.offline)),
        '/settings/server',
      ),
      isNull,
    );
  });

  test('signed out: the role chooser, sign-up and settings', () {
    expect(authRedirect(const AuthSignedOut(), '/o/home'), '/role');
    expect(authRedirect(const AuthSignedOut(), '/splash'), '/role');
    expect(authRedirect(const AuthSignedOut(), '/signup'), isNull);
    expect(authRedirect(const AuthSigningIn(), '/role'), isNull);
  });

  test('each user stays on their own side', () {
    expect(authRedirect(_citizen, '/role'), '/c/home');
    expect(authRedirect(_citizen, '/o/home'), '/c/home');
    expect(authRedirect(_citizen, '/c/apps'), isNull);
    expect(authRedirect(_officer, '/c/home'), '/o/home');
    expect(authRedirect(_officer, '/o/cases'), isNull);
    expect(authRedirect(_officer, '/settings'), isNull);
  });

  test('the wrong role has its own screen', () {
    expect(
      authRedirect(const AuthWrongRole(AppRole.citizen), '/role'),
      '/wrong-role',
    );
  });
}
