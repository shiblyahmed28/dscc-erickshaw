import 'package:dscc_erickshaw/core/models/application.dart';
import 'package:dscc_erickshaw/core/widgets/document_picker.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import '../../helpers.dart';

void main() {
  const limits = UploadRules(maxMb: 1, extensions: ['pdf', 'jpg']);

  Future<List<PickedDocument>> pump(
    WidgetTester tester, {
    Future<PickedDocument?> Function()? camera,
    Future<PickedDocument?> Function(List<String>)? file,
  }) async {
    final picked = <PickedDocument>[];
    await tester.pumpWidget(
      ProviderScope(
        overrides: [
          if (camera != null) documentCameraProvider.overrideWithValue(camera),
          if (file != null) documentFileProvider.overrideWithValue(file),
        ],
        child: localized(
          Scaffold(
            body: DocumentPicker(rules: limits, onPicked: picked.add),
          ),
        ),
      ),
    );
    return picked;
  }

  PickedDocument sized(int bytes) => PickedDocument('a.pdf', Uint8List(bytes));

  testWidgets('a file of the allowed kinds and size is handed on', (t) async {
    late List<String> asked;
    final picked = await pump(
      t,
      file: (extensions) async {
        asked = extensions;
        return sized(1024 * 1024);
      },
    );
    await t.tap(find.text('ফাইল বেছে নিন'));
    await t.pumpAndSettle();
    expect(asked, ['pdf', 'jpg']);
    expect(picked, hasLength(1));
  });

  testWidgets('a file over the server limit is refused on the phone', (
    t,
  ) async {
    final picked = await pump(t, file: (_) async => sized(1024 * 1024 + 1));
    await t.tap(find.text('ফাইল বেছে নিন'));
    await t.pumpAndSettle();
    expect(picked, isEmpty);
    expect(find.text('ফাইলটি ১ এমবির বড়। ছোট ফাইল দিন।'), findsOneWidget);
  });

  testWidgets('backing out says nothing; no camera permission says why', (
    t,
  ) async {
    var denied = false;
    final picked = await pump(
      t,
      camera: () async =>
          denied ? throw PlatformException(code: 'camera_access_denied') : null,
    );
    await t.tap(find.byIcon(Icons.photo_camera_outlined));
    await t.pumpAndSettle();
    expect(find.textContaining('অনুমতি'), findsNothing);
    denied = true;
    await t.tap(find.byIcon(Icons.photo_camera_outlined));
    await t.pumpAndSettle();
    expect(find.text('ছবি তুলতে ক্যামেরার অনুমতি দিন।'), findsOneWidget);
    expect(picked, isEmpty);
  });
}
