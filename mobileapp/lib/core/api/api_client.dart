import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../config/app_config.dart';
import '../config/preferences.dart';
import 'api_error.dart';

const appVersion = '1.0.0';

/// The only place that speaks HTTP to the server.
class ApiClient {
  ApiClient({
    required String baseUrl,
    required String Function() language,
    Dio? dio,
  }) : dio = dio ?? Dio() {
    this.dio.options
      ..baseUrl = baseUrl.endsWith('/') ? baseUrl : '$baseUrl/'
      ..connectTimeout = const Duration(seconds: 15)
      ..receiveTimeout = const Duration(seconds: 30)
      ..sendTimeout = const Duration(seconds: 60);
    this.dio.interceptors.add(
      InterceptorsWrapper(
        onRequest: (options, handler) {
          options.headers['Accept'] = 'application/json';
          options.headers['Accept-Language'] = language();
          options.headers['X-App-Version'] = appVersion;
          handler.next(options);
        },
      ),
    );
  }

  final Dio dio;

  /// Paths are relative to the API base: `mobile/health/`.
  Future<Object?> get(String path, {Map<String, dynamic>? query}) =>
      _send(() => dio.get<Object?>(path, queryParameters: query));

  Future<Object?> post(String path, {Object? body, Options? options}) =>
      _send(() => dio.post<Object?>(path, data: body, options: options));

  Future<Object?> patch(String path, {Object? body}) =>
      _send(() => dio.patch<Object?>(path, data: body));

  Future<Object?> delete(String path) => _send(() => dio.delete<Object?>(path));

  Future<Object?> _send(Future<Response<Object?>> Function() call) async {
    try {
      return (await call()).data;
    } on DioException catch (e) {
      throw ApiError.fromDio(e);
    }
  }
}

/// Builds a client for an address (Server settings tests one before saving).
final apiClientFactoryProvider = Provider<ApiClient Function(String)>(
  (ref) =>
      (baseUrl) => ApiClient(
        baseUrl: baseUrl,
        language: () => ref.read(localeProvider).languageCode,
      ),
);

final apiClientProvider = Provider<ApiClient>((ref) {
  final base = ref.watch(configProvider.select((c) => c.apiBaseUrl));
  return ref.watch(apiClientFactoryProvider)(base);
});
