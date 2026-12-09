import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../api/api_client.dart';
import 'auth_gateway.dart';
import 'token_store.dart';

enum Renewal { ok, expired, unreachable }

/// The tokens of the signed-in user. The access token stays in memory.
class Session implements TokenSource {
  Session(this._gateway, this._store);

  final AuthGateway _gateway;
  final TokenStore _store;

  String? _access;
  StoredSession? _stored;
  Future<Renewal>? _renewing;

  /// Called once when the server ends the session while the app is in use.
  void Function()? onExpired;

  @override
  String? get accessToken => _access;

  /// The saved session of this server, if any.
  Future<StoredSession?> load(String issuer) async {
    final stored = await _store.read();
    if (stored != null && stored.issuer != issuer) {
      await clear(); // the server setting changed: that session is elsewhere
      return null;
    }
    return _stored = stored;
  }

  StoredSession? get stored => _stored;

  Future<void> start(
    Tokens tokens, {
    required String clientId,
    required String issuer,
  }) async {
    _access = tokens.access;
    final refresh = tokens.refresh;
    if (refresh == null) return;
    _stored = StoredSession(
      refreshToken: refresh,
      clientId: clientId,
      issuer: issuer,
      idToken: tokens.id,
    );
    await _store.write(_stored!);
  }

  /// One renewal at a time: everyone who asks meanwhile gets the same answer.
  Future<Renewal> renew() => _renewing ??= _renew().whenComplete(() {
    _renewing = null;
  });

  Future<Renewal> _renew() async {
    final stored = _stored;
    if (stored == null) return Renewal.expired;
    try {
      final tokens = await _gateway.refresh(
        clientId: stored.clientId,
        issuer: stored.issuer,
        refreshToken: stored.refreshToken,
      );
      await start(
        Tokens(
          access: tokens.access,
          refresh: tokens.refresh ?? stored.refreshToken,
          id: tokens.id ?? stored.idToken,
        ),
        clientId: stored.clientId,
        issuer: stored.issuer,
      );
      return Renewal.ok;
    } on SessionExpired {
      return Renewal.expired;
    } on Exception {
      return Renewal.unreachable;
    }
  }

  /// After a 401: true when the call is worth repeating.
  @override
  Future<bool> refresh(String? failedToken) async {
    if (_access != null && failedToken != _access) return true;
    final hadSession = _stored != null;
    final result = await renew();
    if (result == Renewal.expired && hadSession && _stored != null) {
      await clear();
      onExpired?.call();
    }
    return result == Renewal.ok;
  }

  Future<void> clear() async {
    _access = null;
    _stored = null;
    await _store.clear();
  }
}

final sessionProvider = Provider<Session>(
  (ref) =>
      Session(ref.watch(authGatewayProvider), ref.watch(tokenStoreProvider)),
);
