import 'dart:async';

import 'package:dscc_erickshaw/core/auth/auth_gateway.dart';
import 'package:dscc_erickshaw/core/auth/token_store.dart';

const issuer = 'http://localhost:8081/realms/dscc';

class MemoryTokenStore implements TokenStore {
  MemoryTokenStore([this.session]);

  StoredSession? session;

  @override
  Future<StoredSession?> read() async => session;

  @override
  Future<void> write(StoredSession value) async => session = value;

  @override
  Future<void> clear() async => session = null;
}

const savedCitizen = StoredSession(
  refreshToken: 'refresh-0',
  clientId: 'citizen-mobile',
  issuer: issuer,
  idToken: 'id-0',
);

class FakeGateway implements AuthGateway {
  /// What the next sign-in and refresh do (null: succeed).
  Exception? signInError;
  Exception? refreshError;
  Exception? endSessionError;

  /// Holds a refresh back until the test lets it go.
  Completer<void>? gate;

  int refreshes = 0;
  final signIns = <String>[];
  final ended = <String>[];

  @override
  Future<Tokens> signIn({
    required String clientId,
    required String issuer,
    required String lang,
  }) async {
    signIns.add(clientId);
    if (signInError != null) throw signInError!;
    return const Tokens(access: 'access-0', refresh: 'refresh-0', id: 'id-0');
  }

  @override
  Future<Tokens> refresh({
    required String clientId,
    required String issuer,
    required String refreshToken,
  }) async {
    refreshes++;
    await gate?.future;
    if (refreshError != null) throw refreshError!;
    return Tokens(access: 'access-$refreshes', refresh: 'refresh-$refreshes');
  }

  @override
  Future<void> endSession({
    required String issuer,
    required String idToken,
  }) async {
    ended.add(idToken);
    if (endSessionError != null) throw endSessionError!;
  }
}
