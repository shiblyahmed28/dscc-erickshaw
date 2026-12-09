import 'dart:convert';
import 'dart:typed_data';

import 'package:dio/dio.dart';

class FakeReply {
  FakeReply(this.status, this.body);

  final int status;
  final Object? body;
}

/// Answers Dio's requests in memory and keeps them for the test to read.
class FakeServer implements HttpClientAdapter {
  FakeServer(this.answer);

  final FakeReply Function(RequestOptions options) answer;
  final requests = <RequestOptions>[];

  Dio get dio => Dio()..httpClientAdapter = this;

  @override
  Future<ResponseBody> fetch(
    RequestOptions options,
    Stream<Uint8List>? requestStream,
    Future<void>? cancelFuture,
  ) async {
    requests.add(options);
    final reply = answer(options);
    final text = reply.body is String;
    return ResponseBody.fromString(
      text ? reply.body! as String : jsonEncode(reply.body),
      reply.status,
      headers: {
        Headers.contentTypeHeader: [text ? 'text/html' : 'application/json'],
      },
    );
  }

  @override
  void close({bool force = false}) {}
}
