import 'package:dio/dio.dart';
import 'package:dscc_erickshaw/core/api/api_client.dart';
import 'package:dscc_erickshaw/core/api/api_error.dart';
import 'package:dscc_erickshaw/features/settings/server_repository.dart';
import 'package:flutter_test/flutter_test.dart';

import '../../core/api/fake_server.dart';

ServerRepository _repository(FakeServer server) => ServerRepository(
  (base) => ApiClient(baseUrl: base, language: () => 'bn', dio: server.dio),
);

void main() {
  const base = 'https://x.test/api/v1';

  test('asks the mobile health page under the API base', () async {
    final server = FakeServer((_) => FakeReply(200, {'status': 'ok'}));

    expect(await _repository(server).check(base), ServerCheck.ok);
    expect(
      server.requests.single.uri.toString(),
      'https://x.test/api/v1/mobile/health/',
    );
    expect(server.requests.single.headers['Accept-Language'], 'bn');
  });

  test('a server without the app service is told apart', () async {
    final server = FakeServer((_) => FakeReply(404, {}));

    expect(await _repository(server).check(base), ServerCheck.noMobileApi);
  });

  test('another web page is not our server', () async {
    final server = FakeServer((_) => FakeReply(200, '<html></html>'));

    expect(await _repository(server).check(base), ServerCheck.notOurs);
  });

  test('a server error is thrown', () async {
    final server = FakeServer((_) => FakeReply(500, {}));

    await expectLater(
      _repository(server).check(base),
      throwsA(
        isA<ApiError>().having((e) => e.kind, 'kind', ApiErrorKind.server),
      ),
    );
  });

  test('no network is reported as offline', () async {
    final server = FakeServer(
      (options) => throw DioException.connectionError(
        requestOptions: options,
        reason: 'refused',
      ),
    );

    await expectLater(
      _repository(server).check(base),
      throwsA(
        isA<ApiError>().having((e) => e.kind, 'kind', ApiErrorKind.offline),
      ),
    );
  });
}
