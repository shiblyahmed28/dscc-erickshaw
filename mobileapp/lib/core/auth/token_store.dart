import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';

/// What survives a restart. The access token is never stored.
class StoredSession {
  const StoredSession({
    required this.refreshToken,
    required this.clientId,
    required this.issuer,
    this.idToken,
  });

  final String refreshToken;
  final String clientId;
  final String issuer;
  final String? idToken;
}

abstract class TokenStore {
  Future<StoredSession?> read();
  Future<void> write(StoredSession session);
  Future<void> clear();
}

/// The Android keystore.
class SecureTokenStore implements TokenStore {
  const SecureTokenStore([this._storage = const FlutterSecureStorage()]);

  final FlutterSecureStorage _storage;

  static const _refresh = 'refresh_token';
  static const _id = 'id_token';
  static const _client = 'client_id';
  static const _issuer = 'issuer';

  @override
  Future<StoredSession?> read() async {
    try {
      final refresh = await _storage.read(key: _refresh);
      final client = await _storage.read(key: _client);
      final issuer = await _storage.read(key: _issuer);
      if (refresh == null || client == null || issuer == null) return null;
      return StoredSession(
        refreshToken: refresh,
        clientId: client,
        issuer: issuer,
        idToken: await _storage.read(key: _id),
      );
    } on Exception {
      // A keystore that cannot be read any more (restored phone): start over.
      await clear();
      return null;
    }
  }

  @override
  Future<void> write(StoredSession session) async {
    await _storage.write(key: _refresh, value: session.refreshToken);
    await _storage.write(key: _client, value: session.clientId);
    await _storage.write(key: _issuer, value: session.issuer);
    await _storage.write(key: _id, value: session.idToken);
  }

  @override
  Future<void> clear() => _storage.deleteAll();
}

final tokenStoreProvider = Provider<TokenStore>(
  (ref) => const SecureTokenStore(),
);
