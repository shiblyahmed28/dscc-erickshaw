import 'package:file_picker/file_picker.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:image_picker/image_picker.dart';
import 'package:material_ui/material_ui.dart';

import '../../l10n/app_localizations.dart';
import '../models/application.dart';
import '../theme/spacing.dart';
import '../util/bn_digits.dart';
import 'alert_banner.dart';
import 'buttons.dart';

/// A photo or file the person chose, held in memory only.
class PickedDocument {
  const PickedDocument(this.name, this.bytes);

  final String name;
  final Uint8List bytes;
}

/// A photo is made smaller on the phone: still sharp enough to read a paper,
/// and well under the server's limit.
Future<PickedDocument?> _photo(ImageSource source) async {
  final taken = await ImagePicker().pickImage(
    source: source,
    imageQuality: 85,
    maxWidth: 2500,
    maxHeight: 2500,
  );
  if (taken == null) return null;
  return PickedDocument(taken.name, await taken.readAsBytes());
}

/// Takes one photo; null when the person backs out.
final documentCameraProvider = Provider<Future<PickedDocument?> Function()>(
  (ref) =>
      () => _photo(ImageSource.camera),
);

/// A photo that is already on the phone.
final documentGalleryProvider = Provider<Future<PickedDocument?> Function()>(
  (ref) =>
      () => _photo(ImageSource.gallery),
);

/// Lets the person choose a file of the given endings.
final documentFileProvider =
    Provider<Future<PickedDocument?> Function(List<String>)>(
      (ref) => (extensions) async {
        final file = await FilePicker.pickFile(
          type: FileType.custom,
          allowedExtensions: extensions,
        );
        if (file == null) return null;
        return PickedDocument(file.name, await file.readAsBytes());
      },
    );

/// "Take a photo" and "Choose a file". A file over the server's limit is
/// refused here, before it is sent over a slow line.
class DocumentPicker extends ConsumerStatefulWidget {
  const DocumentPicker({
    super.key,
    required this.rules,
    required this.onPicked,
    this.busy = false,
  });

  final UploadRules rules;
  final ValueChanged<PickedDocument> onPicked;
  final bool busy;

  @override
  ConsumerState<DocumentPicker> createState() => _DocumentPickerState();
}

class _DocumentPickerState extends ConsumerState<DocumentPicker> {
  String? _problem;

  Future<void> _pick(Future<PickedDocument?> Function() source) async {
    final l = AppLocalizations.of(context);
    final lang = Localizations.localeOf(context).languageCode;
    setState(() => _problem = null);
    final PickedDocument? document;
    try {
      document = await source();
    } on PlatformException catch (e) {
      if (!mounted) return;
      setState(
        () => _problem = e.code == 'camera_access_denied'
            ? l.cameraAccessDenied
            : l.fileCannotOpen,
      );
      return;
    }
    if (document == null || !mounted) return;
    final limit = widget.rules.maxMb;
    if (document.bytes.length > limit * 1024 * 1024) {
      setState(() => _problem = l.fileTooLarge(localDigits('$limit', lang)));
      return;
    }
    widget.onPicked(document);
  }

  @override
  Widget build(BuildContext context) {
    final l = AppLocalizations.of(context);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      spacing: Space.s,
      children: [
        OutlineButton(
          label: l.addPhoto,
          icon: Icons.photo_camera_outlined,
          loading: widget.busy,
          onPressed: () => _pick(ref.read(documentCameraProvider)),
        ),
        OutlineButton(
          label: l.choosePhoto,
          icon: Icons.photo_library_outlined,
          onPressed: widget.busy
              ? null
              : () => _pick(ref.read(documentGalleryProvider)),
        ),
        OutlineButton(
          label: l.chooseFile,
          icon: Icons.attach_file,
          onPressed: widget.busy
              ? null
              : () => _pick(
                  () => ref.read(documentFileProvider)(widget.rules.extensions),
                ),
        ),
        if (_problem != null)
          AlertBanner(message: _problem!, tone: AlertTone.danger),
      ],
    );
  }
}
