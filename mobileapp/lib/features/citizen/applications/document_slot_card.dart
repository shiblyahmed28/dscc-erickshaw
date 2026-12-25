import 'package:material_ui/material_ui.dart';

import '../../../core/models/application.dart';
import '../../../core/models/registration_form.dart';
import '../../../core/theme/app_colors.dart';
import '../../../core/theme/spacing.dart';
import '../../../core/util/bn_digits.dart';
import '../../../core/widgets/document_picker.dart';
import '../../../l10n/app_localizations.dart';
import 'section_card.dart';

/// Mockup 10: the box of one paper. A tap asks for the file.
class DocumentSlotCard extends StatelessWidget {
  const DocumentSlotCard({
    super.key,
    required this.slot,
    required this.rules,
    required this.busy,
    required this.sending,
    required this.onAdd,
    this.onRemove,
    this.note = '',
  });

  final DocumentSlot slot;
  final UploadRules rules;
  final bool busy;
  final bool sending;
  final ValueChanged<PickedDocument> onAdd;

  /// Null when a sent file stays (a new one takes its place).
  final ValueChanged<String>? onRemove;

  /// Why the last file was not accepted.
  final String note;

  Future<void> _add(BuildContext context) async {
    final lang = Localizations.localeOf(context).languageCode;
    final document = await showModalBottomSheet<PickedDocument>(
      context: context,
      showDragHandle: true,
      isScrollControlled: true,
      builder: (sheet) => SafeArea(
        child: Padding(
          padding: const EdgeInsets.fromLTRB(Space.m, 0, Space.m, Space.m),
          child: SectionCard(
            title: slot.name.of(lang),
            children: [
              DocumentPicker(
                rules: rules,
                onPicked: (picked) => Navigator.of(sheet).pop(picked),
              ),
            ],
          ),
        ),
      ),
    );
    if (document != null) onAdd(document);
  }

  @override
  Widget build(BuildContext context) {
    final l = AppLocalizations.of(context);
    final lang = Localizations.localeOf(context).languageCode;
    return Card(
      clipBehavior: Clip.antiAlias,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          ListTile(
            enabled: !busy,
            leading: sending
                ? const SizedBox.square(
                    dimension: 24,
                    child: CircularProgressIndicator(strokeWidth: 2.5),
                  )
                : Icon(
                    slot.full
                        ? Icons.check_circle
                        : Icons.photo_camera_outlined,
                    color: slot.full ? AppColors.green : AppColors.ink2,
                  ),
            title: Text(slot.name.of(lang)),
            subtitle: Text(
              [
                slot.required ? l.required : l.optional,
                if (slot.count > 1)
                  l.filesOf(
                    localDigits('${slot.fileIds.length}', lang),
                    localDigits('${slot.count}', lang),
                  ),
                if (note.isNotEmpty) note,
              ].join(' · '),
            ),
            trailing: slot.full && slot.count == 1
                ? Text(l.change)
                : slot.full
                ? null
                : const Icon(Icons.add),
            onTap: slot.full && slot.count > 1 ? null : () => _add(context),
          ),
          if (onRemove != null)
            for (final (index, fileId) in slot.fileIds.indexed)
              Align(
                alignment: AlignmentDirectional.centerStart,
                child: TextButton.icon(
                  icon: const Icon(Icons.delete_outline, size: 18),
                  label: Text(
                    slot.count > 1
                        ? '${l.remove} ${localDigits('${index + 1}', lang)}'
                        : l.remove,
                  ),
                  onPressed: busy ? null : () => onRemove!(fileId),
                ),
              ),
        ],
      ),
    );
  }
}
