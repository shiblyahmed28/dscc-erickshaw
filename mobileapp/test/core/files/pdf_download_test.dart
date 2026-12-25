import 'dart:io';

import 'package:dio/dio.dart';
import 'package:dscc_erickshaw/core/api/api_client.dart';
import 'package:dscc_erickshaw/core/api/api_error.dart';
import 'package:dscc_erickshaw/core/api/signed_in_client.dart';
import 'package:dscc_erickshaw/core/files/pdf_download.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';

import '../api/fake_server.dart';

void main() {
  late Directory folder;
  final shown = <String>[];

  setUp(() {
    folder = Directory.systemTemp.createTempSync('dscc-download');
    shown.clear();
  });
  tearDown(() => folder.deleteSync(recursive: true));

  ProviderContainer container(FakeServer server) {
    final made = ProviderContainer(
      overrides: [
        apiClientProvider.overrideWithValue(
          ApiClient(
            baseUrl: 'http://localhost:8080/api/v1',
            language: () => 'bn',
            dio: server.dio..options.headers['Authorization'] = 'Bearer test',
          ),
        ),
        downloadFolderProvider.overrideWithValue(() async => folder),
        fileViewerProvider.overrideWithValue((path) async {
          shown.add(path);
          return true;
        }),
      ],
    );
    addTearDown(made.dispose);
    return made;
  }

  test('a receipt is fetched with the sign-in, saved and shown', () async {
    late RequestOptions asked;
    final server = FakeServer((options) {
      asked = options;
      return FakeReply(200, '%PDF-1.7 receipt');
    });
    final done = await container(server).read(downloadProvider)(
      'citizen/my-payments/PAY-1/receipt/',
      'receipt-1',
    );
    expect(done, isTrue);
    expect(asked.headers['Authorization'], 'Bearer test');
    expect(shown, ['${folder.path}/receipt-1.pdf']);
    expect(File(shown.single).readAsStringSync(), '%PDF-1.7 receipt');
  });

  test('a refused file is an error in the server’s words, and no file', () {
    final server = FakeServer(
      (_) => FakeReply(404, {'code': 'NOT_FOUND', 'message_bn': 'নেই'}),
    );
    expect(
      container(server).read(downloadProvider)('x/', 'x'),
      throwsA(isA<ApiError>()),
    );
    expect(folder.listSync(), isEmpty);
  });

  test('the ending comes from the content', () {
    expect(fileEnding('%PDF'.codeUnits), 'pdf');
    expect(fileEnding([0x89, 0x50, 0x4E]), 'png');
    expect(fileEnding([0xFF, 0xD8, 0xFF]), 'jpg');
    expect(fileEnding([]), 'pdf');
  });
}
