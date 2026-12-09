import 'package:flutter_appauth/flutter_appauth.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

const appRedirect = 'bd.gov.dscc.erickshaw:/oauthredirect';

class Tokens {
  const Tokens({required this.access, this.refresh, this.id});

  final String access;
  final String? refresh;
  final String? id;
}

/// The user closed the sign-in page.
class SignInCancelled implements Exception {
  const SignInCancelled();
}

/// The sign-in server refuses the session: sign in again.
class SessionExpired implements Exception {
  const SessionExpired();
}

/// The sign-in server was not reached, or answered with something else.
class SignInUnavailable implements Exception {
  const SignInUnavailable();
}

/// Keycloak, through the browser tab (authorization code with PKCE).
abstract class AuthGateway {
  Future<Tokens> signIn({
    required String clientId,
    required String issuer,
    required String lang,
  });

  Future<Tokens> refresh({
    required String clientId,
    required String issuer,
    required String refreshToken,
  });

  /// Ends the Keycloak session of the browser.
  Future<void> endSession({required String issuer, required String idToken});
}

class AppAuthGateway implements AuthGateway {
  const AppAuthGateway([this._appAuth = const FlutterAppAuth()]);

  final FlutterAppAuth _appAuth;

  static const _scopes = ['openid', 'profile', 'email'];

  /// Plain HTTP only for a laptop's server (the `local` flavor).
  static bool _insecure(String issuer) => issuer.startsWith('http://');

  @override
  Future<Tokens> signIn({
    required String clientId,
    required String issuer,
    required String lang,
  }) => _guard(() async {
    final result = await _appAuth.authorizeAndExchangeCode(
      AuthorizationTokenRequest(
        clientId,
        appRedirect,
        issuer: issuer,
        scopes: _scopes,
        allowInsecureConnections: _insecure(issuer),
        additionalParameters: {'ui_locales': lang},
      ),
    );
    return _tokens(result.accessToken, result.refreshToken, result.idToken);
  });

  @override
  Future<Tokens> refresh({
    required String clientId,
    required String issuer,
    required String refreshToken,
  }) => _guard(() async {
    final result = await _appAuth.token(
      TokenRequest(
        clientId,
        appRedirect,
        issuer: issuer,
        scopes: _scopes,
        refreshToken: refreshToken,
        allowInsecureConnections: _insecure(issuer),
      ),
    );
    return _tokens(result.accessToken, result.refreshToken, result.idToken);
  });

  @override
  Future<void> endSession({required String issuer, required String idToken}) =>
      _guard(() async {
        await _appAuth.endSession(
          EndSessionRequest(
            idTokenHint: idToken,
            postLogoutRedirectUrl: appRedirect,
            issuer: issuer,
            allowInsecureConnections: _insecure(issuer),
          ),
        );
      });

  static Tokens _tokens(String? access, String? refresh, String? id) {
    if (access == null) throw const SignInUnavailable();
    return Tokens(access: access, refresh: refresh, id: id);
  }

  static Future<T> _guard<T>(Future<T> Function() call) async {
    try {
      return await call();
    } on FlutterAppAuthUserCancelledException {
      throw const SignInCancelled();
    } on FlutterAppAuthPlatformException catch (e) {
      if (e.platformErrorDetails.error == 'invalid_grant') {
        throw const SessionExpired();
      }
      throw const SignInUnavailable();
    }
  }
}

final authGatewayProvider = Provider<AuthGateway>(
  (ref) => const AppAuthGateway(),
);
