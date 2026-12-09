import 'dart:async';

import 'package:dio/dio.dart';
import 'package:dscc_erickshaw/core/api/api_client.dart';
import 'package:dscc_erickshaw/core/api/api_error.dart';
import 'package:dscc_erickshaw/core/auth/auth_gateway.dart';
import 'package:dscc_erickshaw/core/auth/session.dart';
import 'package:flutter_test/flutter_test.dart';

import '../auth/fakes.dart';
import 'fake_server.dart';

void main() {
  late FakeGateway gateway;
  late MemoryTokenStore store;
  late Session session;
  var expired = 0;

  setUp(() async {
    expired = 0;
    gateway = FakeGateway();
    store = MemoryTokenStore(savedCitizen);
    session = Session(gateway, store)..onExpired = () => expired++;
    await session.load(issuer);
    await session.renew(); // access-1
  });

  ApiClient client(FakeServer server) => ApiClient(
    baseUrl: 'http://x.test/api/v1',
    language: () => 'en',
    tokens: session,
    dio: server.dio,
  );

  /// Accepts only the token `good`.
  FakeServer serverAccepting(String good) => FakeServer(
    (options) => options.headers['Authorization'] == 'Bearer $good'
        ? FakeReply(200, {'path': options.path})
        : FakeReply(401, {'code': 'authentication_failed'}),
  );

  test('sends the bearer token and the language', () async {
    final server = serverAccepting('access-1');

    await client(server).get('citizen/me/');

    final headers = server.requests.single.headers;
    expect(headers['Authorization'], 'Bearer access-1');
    expect(headers['Accept-Language'], 'en');
    expect(headers['X-App-Version'], appVersion);
  });

  test('a 401 refreshes once and repeats the call', () async {
    final server = serverAccepting('access-2');

    final body = await client(server).get('citizen/me/');

    expect(body, {'path': 'citizen/me/'});
    expect(gateway.refreshes, 2);
    expect(server.requests, hasLength(2));
    expect(store.session?.refreshToken, 'refresh-2');
    expect(store.session?.idToken, 'id-0');
  });

  test('parallel 401s share one refresh', () async {
    gateway.gate = Completer<void>();
    final server = serverAccepting('access-2');
    final api = client(server);

    final calls = Future.wait([api.get('a/'), api.get('b/'), api.get('c/')]);
    await pumpEventQueue();
    gateway.gate!.complete();

    expect(await calls, hasLength(3));
    expect(gateway.refreshes, 2);
  });

  test('a refused refresh signs out once', () async {
    gateway.refreshError = const SessionExpired();
    final api = client(serverAccepting('nothing'));

    await expectLater(
      Future.wait([api.get('a/'), api.get('b/')]),
      throwsA(isA<ApiError>().having((e) => e.status, 'status', 401)),
    );
    await pumpEventQueue();

    expect(expired, 1);
    expect(store.session, isNull);
    expect(session.accessToken, isNull);
  });

  test('an unreachable sign-in server keeps the session', () async {
    gateway.refreshError = const SignInUnavailable();

    await expectLater(
      client(serverAccepting('nothing')).get('a/'),
      throwsA(isA<ApiError>()),
    );

    expect(expired, 0);
    expect(store.session, isNotNull);
  });

  test('a token refused again is not retried for ever', () async {
    final server = serverAccepting('nothing');

    await expectLater(client(server).get('a/'), throwsA(isA<ApiError>()));

    expect(server.requests, hasLength(2));
    expect(gateway.refreshes, 2);
  });

  test('a file upload is repeated with the same body', () async {
    final server = serverAccepting('access-2');

    await client(server).post('upload/', body: FormData.fromMap({'a': 'b'}));

    expect(server.requests, hasLength(2));
  });

  test('a saved session of another server is dropped', () async {
    expect(await session.load('https://other.test/realms/dscc'), isNull);
    expect(store.session, isNull);
  });
}
