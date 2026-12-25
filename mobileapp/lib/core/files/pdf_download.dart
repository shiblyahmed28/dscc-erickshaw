import 'dart:io';

import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';
import 'package:open_filex/open_filex.dart';
import 'package:path_provider/path_provider.dart';

import '../../l10n/app_localizations.dart';
import '../api/api_error.dart';
import '../api/signed_in_client.dart';

/// Where downloads go: the phone's cache, emptied before each one, so that no
/// pile of personal papers stays on the phone.
final downloadFolderProvider = Provider<Future<Directory> Function()>(
  (ref) => () async {
    final folder = Directory(
      '${(await getTemporaryDirectory()).path}/downloads',
    );
    if (folder.existsSync()) folder.deleteSync(recursive: true);
    return folder..createSync(recursive: true);
  },
);

/// Shows a file in the phone's own viewer; false when it has none for it.
final fileViewerProvider = Provider<Future<bool> Function(String)>(
  (ref) => (path) async {
    try {
      return (await OpenFilex.open(path)).type == ResultType.done;
    } on PlatformException {
      return false;
    }
  },
);

/// The ending that tells the phone what to open the file with.
String fileEnding(List<int> bytes) => switch (bytes) {
  [0x89, 0x50, ...] => 'png',
  [0xFF, 0xD8, ...] => 'jpg',
  [0x52, 0x49, 0x46, 0x46, ...] => 'webp',
  _ => 'pdf',
};

/// Downloads a file with the sign-in and opens it. False: it cannot be shown.
/// Throws an [ApiError] when the server refuses.
final downloadProvider = Provider<Future<bool> Function(String, String)>(
  (ref) => (path, name) async {
    final bytes = await ref.read(apiClientProvider).bytes(path);
    final folder = await ref.read(downloadFolderProvider)();
    final file = File('${folder.path}/$name.${fileEnding(bytes)}');
    await file.writeAsBytes(bytes, flush: true);
    return ref.read(fileViewerProvider)(file.path);
  },
);

/// [downloadProvider] with what went wrong shown at the foot of the screen.
Future<void> downloadAndOpen(
  BuildContext context,
  WidgetRef ref,
  String path,
  String name,
) async {
  final l = AppLocalizations.of(context);
  final lang = Localizations.localeOf(context).languageCode;
  final messenger = ScaffoldMessenger.of(context);
  final download = ref.read(downloadProvider);
  String? problem;
  try {
    if (!await download(path, name)) problem = l.noFileViewer;
  } on ApiError catch (e) {
    problem = e.text(l, lang);
  } on FileSystemException {
    problem = l.fileNotSaved;
  }
  if (problem != null) {
    messenger.showSnackBar(SnackBar(content: Text(problem)));
  }
}
