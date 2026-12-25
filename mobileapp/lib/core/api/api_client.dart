import 'dart:typed_data';

import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../config/preferences.dart';
import 'api_error.dart';

/// The version and build number of `pubspec.yaml` (a test keeps them equal).
const appVersion = '1.0.0';
const appBuild = '1';

/// Where a client gets its bearer token, and how it renews it.
abstract class TokenSource {
  String? get accessToken;

  /// `failedToken` was refused: true when there is now a newer one.
  Future<bool> refresh(String? failedToken);
}

/// The only place that speaks HTTP to the server.
class ApiClient {
  ApiClient({
    required String baseUrl,
    required String Function() language,
    TokenSource? tokens,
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
          final token = tokens?.accessToken;
          if (token != null) options.headers[_auth] = 'Bearer $token';
          handler.next(options);
        },
        onError: (error, handler) async {
          final options = error.requestOptions;
          if (tokens == null ||
              error.response?.statusCode != 401 ||
              options.extra[_retried] == true) {
            return handler.next(error);
          }
          final sent = (options.headers[_auth] as String?)?.substring(7);
          if (!await tokens.refresh(sent)) return handler.next(error);
          options.extra[_retried] = true;
          // a multipart body can be sent only once
          final data = options.data;
          if (data is FormData) options.data = data.clone();
          try {
            handler.resolve(await this.dio.fetch<Object?>(options));
          } on DioException catch (again) {
            handler.next(again);
          }
        },
      ),
    );
  }

  static const _auth = 'Authorization';
  static const _retried = 'retried';

  final Dio dio;

  /// Paths are relative to the API base: `mobile/health/`.
  Future<Object?> get(String path, {Map<String, dynamic>? query}) =>
      _send(() => dio.get<Object?>(path, queryParameters: query));

  Future<Object?> post(String path, {Object? body, Options? options}) =>
      _send(() => dio.post<Object?>(path, data: body, options: options));

  Future<Object?> put(String path, {Object? body}) =>
      _send(() => dio.put<Object?>(path, data: body));

  Future<Object?> patch(String path, {Object? body}) =>
      _send(() => dio.patch<Object?>(path, data: body));

  Future<Object?> delete(String path) => _send(() => dio.delete<Object?>(path));

  /// A file's bytes, with the same sign-in as every other call.
  Future<Uint8List> bytes(String path) async {
    try {
      final response = await dio.get<List<int>>(
        path,
        options: Options(responseType: ResponseType.bytes),
      );
      return Uint8List.fromList(response.data ?? const []);
    } on DioException catch (e) {
      throw ApiError.fromDio(e);
    }
  }

  Future<Object?> _send(Future<Response<Object?>> Function() call) async {
    try {
      return (await call()).data;
    } on DioException catch (e) {
      throw ApiError.fromDio(e);
    }
  }
}

/// A client without sign-in (Server settings tests an address before saving).
final apiClientFactoryProvider = Provider<ApiClient Function(String)>(
  (ref) =>
      (baseUrl) => ApiClient(
        baseUrl: baseUrl,
        language: () => ref.read(localeProvider).languageCode,
      ),
);
