import 'package:dscc_erickshaw/core/api/api_client.dart';
import 'package:dscc_erickshaw/core/api/signed_in_client.dart';
import 'package:dscc_erickshaw/core/auth/auth_gateway.dart';
import 'package:dscc_erickshaw/core/auth/session.dart';
import 'package:dscc_erickshaw/core/auth/token_store.dart';
import 'package:dscc_erickshaw/core/config/app_config.dart';
import 'package:dscc_erickshaw/core/config/preferences.dart';
import 'package:dscc_erickshaw/features/auth/auth_controller.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../../core/api/fake_server.dart';
import '../../core/auth/fakes.dart';

Map<String, Object?> _me(String type) => {
  'user_type': type,
  'id': 'u-1',
  'name_bn': 'করিম',
  'name_en': 'Karim',
  'organisation': {'kind': 'POLICE', 'name_bn': 'পুলিশ', 'name_en': 'Police'},
  'roles': [
    {'code': 'police_inspector', 'name_bn': 'x', 'name_en': 'y'},
  ],
  'flags': {'can_scan': type == 'STAFF'},
};

void main() {
  late FakeGateway gateway;
  late MemoryTokenStore store;
  late FakeReply Function() meReply;

  setUp(() {
    gateway = FakeGateway();
    store = MemoryTokenStore();
    meReply = () => FakeReply(200, _me('CITIZEN'));
  });

  Future<ProviderContainer> container({String role = 'citizen'}) async {
    SharedPreferences.setMockInitialValues({'role': role});
    final server = FakeServer((_) => meReply());
    final container = ProviderContainer(
      overrides: [
        sharedPreferencesProvider.overrideWithValue(
          await SharedPreferences.getInstance(),
        ),
        flavorProvider.overrideWithValue('local'),
        authGatewayProvider.overrideWithValue(gateway),
        tokenStoreProvider.overrideWithValue(store),
        apiClientProvider.overrideWith(
          (ref) => ApiClient(
            baseUrl: 'http://x.test/api/v1',
            language: () => 'bn',
            tokens: ref.watch(sessionProvider),
            dio: server.dio,
          ),
        ),
      ],
    );
    addTearDown(container.dispose);
    return container;
  }

  Future<AuthState> restore(ProviderContainer c) async {
    c.read(authProvider);
    await c.read(authProvider.notifier).restore();
    return c.read(authProvider);
  }

  test('no saved session: signed out, nothing is refreshed', () async {
    final state = await restore(await container());

    expect(state, isA<AuthSignedOut>());
    expect(gateway.refreshes, 0);
  });

  test('a good session opens the citizen side', () async {
    store.session = savedCitizen;

    final state = await restore(await container());

    expect((state as AuthSignedIn).me.isStaff, isFalse);
    expect(state.me.name('bn'), 'করিম');
  });

  test('a good officer session carries the flags', () async {
    store.session = savedCitizen;
    meReply = () => FakeReply(200, _me('STAFF'));

    final state = await restore(await container(role: 'officer'));

    expect((state as AuthSignedIn).me.isStaff, isTrue);
    expect(state.me.flags.canScan, isTrue);
    expect(state.me.flags.canFileCase, isFalse);
  });

  test('a session the server ended signs out with the reason', () async {
    store.session = savedCitizen;
    gateway.refreshError = const SessionExpired();

    final state = await restore(await container());

    expect((state as AuthSignedOut).reason, SignedOutReason.sessionEnded);
    expect(store.session, isNull);
  });

  test('without network the session is kept for a retry', () async {
    store.session = savedCitizen;
    gateway.refreshError = const SignInUnavailable();

    final state = await restore(await container());

    expect(state, isA<AuthUnavailable>());
    expect(store.session, isNotNull);
  });

  test('sign-in uses the client of the chosen role', () async {
    final c = await container(role: 'officer');
    meReply = () => FakeReply(200, _me('STAFF'));

    await c.read(authProvider.notifier).signIn();

    expect(gateway.signIns, ['officer-mobile']);
    expect(c.read(authProvider), isA<AuthSignedIn>());
    expect(store.session?.clientId, 'officer-mobile');
  });

  test('closing the sign-in page just goes back', () async {
    final c = await container();
    gateway.signInError = const SignInCancelled();

    await c.read(authProvider.notifier).signIn();

    final state = c.read(authProvider) as AuthSignedOut;
    expect(state.reason, SignedOutReason.none);
  });

  test('a failed sign-in is told', () async {
    final c = await container();
    gateway.signInError = const SignInUnavailable();

    await c.read(authProvider.notifier).signIn();

    final state = c.read(authProvider) as AuthSignedOut;
    expect(state.reason, SignedOutReason.signInFailed);
  });

  test('the wrong role is explained and can be switched', () async {
    final c = await container();
    meReply = () => FakeReply(403, {'code': 'WRONG_APP_ROLE'});

    await c.read(authProvider.notifier).signIn();
    expect((c.read(authProvider) as AuthWrongRole).chosen, AppRole.citizen);

    meReply = () => FakeReply(200, _me('STAFF'));
    await c.read(authProvider.notifier).switchRole();

    expect(gateway.signIns, ['citizen-mobile', 'officer-mobile']);
    expect(c.read(roleProvider), AppRole.officer);
    expect(c.read(authProvider), isA<AuthSignedIn>());
  });

  test('a disabled account is refused with the server\'s words', () async {
    final c = await container();
    meReply = () =>
        FakeReply(403, {'code': 'account_disabled', 'message_bn': 'বন্ধ'});

    await c.read(authProvider.notifier).signIn();

    final state = c.read(authProvider) as AuthSignedOut;
    expect(state.reason, SignedOutReason.refused);
    expect(state.error?.messageBn, 'বন্ধ');
    expect(store.session, isNull);
  });

  test('sign-out ends the Keycloak session and wipes the tokens', () async {
    final c = await container();
    await c.read(authProvider.notifier).signIn();

    await c.read(authProvider.notifier).signOut();

    expect(gateway.ended, ['id-0']);
    expect(store.session, isNull);
    expect(c.read(sessionProvider).accessToken, isNull);
    expect(c.read(authProvider), isA<AuthSignedOut>());
  });

  test('sign-out without network still wipes the phone', () async {
    final c = await container();
    await c.read(authProvider.notifier).signIn();
    gateway.endSessionError = const SignInUnavailable();

    await c.read(authProvider.notifier).signOut();

    expect(store.session, isNull);
  });

  test('a session that ends while in use signs out', () async {
    final c = await container();
    await c.read(authProvider.notifier).signIn();
    gateway.refreshError = const SessionExpired();
    meReply = () => FakeReply(401, {});

    await expectLater(
      c.read(apiClientProvider).get('mobile/me/'),
      throwsA(anything),
    );

    final state = c.read(authProvider) as AuthSignedOut;
    expect(state.reason, SignedOutReason.sessionEnded);
  });
}
