import 'dart:io';

import 'package:dscc_erickshaw/core/api/api_client.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  test('the version shown in the app is the one of pubspec.yaml', () {
    final line = File('pubspec.yaml')
        .readAsLinesSync()
        .firstWhere((l) => l.startsWith('version:'));
    expect(line, 'version: $appVersion+$appBuild');
  });
}
