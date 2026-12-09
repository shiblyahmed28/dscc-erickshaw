import 'package:dio/dio.dart';

import '../../l10n/app_localizations.dart';

enum ApiErrorKind { offline, timeout, insecure, server, refused }

/// One failed call: the server's error envelope (`docs/API.md`), or why the
/// server was not reached.
class ApiError implements Exception {
  const ApiError({
    required this.kind,
    this.status,
    this.code,
    this.messageBn,
    this.messageEn,
    this.fields = const {},
    this.data = const {},
  });

  final ApiErrorKind kind;
  final int? status;
  final String? code;
  final String? messageBn;
  final String? messageEn;

  /// Validation messages per field.
  final Map<String, List<String>> fields;
  final Map<String, dynamic> data;

  factory ApiError.fromDio(DioException e) {
    switch (e.type) {
      case DioExceptionType.connectionTimeout:
      case DioExceptionType.sendTimeout:
      case DioExceptionType.receiveTimeout:
        return const ApiError(kind: ApiErrorKind.timeout);
      case DioExceptionType.badCertificate:
        return const ApiError(kind: ApiErrorKind.insecure);
      case DioExceptionType.badResponse:
        return ApiError.fromResponse(e.response?.statusCode, e.response?.data);
      default:
        return const ApiError(kind: ApiErrorKind.offline);
    }
  }

  factory ApiError.fromResponse(int? status, Object? body) {
    final map = body is Map ? body : const <String, dynamic>{};
    final fields = <String, List<String>>{};
    final errors = map['errors'];
    if (errors is Map) {
      for (final entry in errors.entries) {
        final value = entry.value;
        fields['${entry.key}'] = value is List
            ? value.map((v) => '$v').toList()
            : ['$value'];
      }
    }
    final data = map['data'];
    return ApiError(
      kind: (status ?? 500) >= 500 ? ApiErrorKind.server : ApiErrorKind.refused,
      status: status,
      code: map['code'] as String?,
      messageBn: map['message_bn'] as String?,
      messageEn: map['message_en'] as String?,
      fields: fields,
      data: data is Map ? data.cast<String, dynamic>() : const {},
    );
  }

  /// What to show: the server's words as they are, else a plain sentence.
  String text(AppLocalizations l, String lang) {
    final server = lang == 'bn' ? messageBn : messageEn;
    if (server != null && server.isNotEmpty) return server;
    return switch (kind) {
      ApiErrorKind.offline => l.errorOffline,
      ApiErrorKind.timeout => l.errorTimeout,
      ApiErrorKind.insecure => l.errorInsecure,
      ApiErrorKind.server => l.errorServer,
      ApiErrorKind.refused => switch (status) {
        401 => l.sessionEnded,
        403 => l.errorForbidden,
        404 => l.errorNotFound,
        409 => l.errorConflict,
        410 => l.errorGone,
        429 => l.errorTooMany,
        _ => l.errorServer,
      },
    };
  }

  @override
  String toString() => 'ApiError($kind, $status, $code)';
}
