import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../../core/config/saved_answers.dart';
import '../../core/api/api_client.dart';
import '../../core/api/signed_in_client.dart';
import '../../core/auth/auth_gateway.dart';
import '../../core/auth/session.dart';
import '../../core/config/app_config.dart';
import '../../core/config/preferences.dart';
import '../../core/models/me.dart';
import '../officer/scan/recent_scans.dart';
import '../officer/search/recent_searches.dart';

String clientIdFor(AppRole role) =>
    role == AppRole.officer ? 'officer-mobile' : 'citizen-mobile';

/// Sign-in, the saved session and "who am I".
class AuthRepository {
  const AuthRepository(this._gateway, this._session, this._client, this._prefs);

  final AuthGateway _gateway;
  final Session _session;
  final ApiClient _client;
  final SharedPreferences _prefs;

  /// Opens the sign-in page, then keeps the tokens.
  Future<void> signIn({
    required AppRole role,
    required String issuer,
    required String lang,
  }) async {
    final clientId = clientIdFor(role);
    final tokens = await _gateway.signIn(
      clientId: clientId,
      issuer: issuer,
      lang: lang,
    );
    await _session.start(tokens, clientId: clientId, issuer: issuer);
  }

  /// Null when nobody is signed in on this server.
  Future<Renewal?> restore(String issuer) async {
    if (await _session.load(issuer) == null) return null;
    return _session.renew();
  }

  Future<Me> me() async {
    final body = await _client.get('mobile/me/');
    return Me.fromJson((body as Map).cast<String, dynamic>());
  }

  /// Ends the Keycloak session (best effort) and wipes the phone's copy.
  Future<void> signOut() async {
    final stored = _session.stored;
    final idToken = stored?.idToken;
    if (stored != null && idToken != null) {
      try {
        await _gateway.endSession(issuer: stored.issuer, idToken: idToken);
      } on Exception {
        // Offline or closed: the phone forgets the tokens all the same.
      }
    }
    await _session.clear();
  }

  Future<void> forget() => _session.clear();

  /// On sign-out: what the officer scanned or looked for, and the citizen's
  /// kept cards, do not stay on the phone.
  Future<void> forgetScans() async {
    for (final key in _prefs.getKeys().toList()) {
      if (key.startsWith(recentScansPrefix) ||
          key.startsWith(savedAnswersPrefix) ||
          key.startsWith(recentSearchesPrefix)) {
        await _prefs.remove(key);
      }
    }
  }
}

final authRepositoryProvider = Provider<AuthRepository>(
  (ref) => AuthRepository(
    ref.watch(authGatewayProvider),
    ref.watch(sessionProvider),
    ref.watch(apiClientProvider),
    ref.watch(sharedPreferencesProvider),
  ),
);
