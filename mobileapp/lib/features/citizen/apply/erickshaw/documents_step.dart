import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../../../core/models/registration_form.dart';
import '../../../../core/theme/app_colors.dart';
import '../../../../core/widgets/field_error.dart';
import '../../../../l10n/app_localizations.dart';
import '../../applications/document_slot_card.dart';
import 'registration_controller.dart';
import 'step_frame.dart';

/// Mockup 10: a box for each paper. "Next" waits until every required one is
/// there and the server has nothing against them.
class DocumentsStep extends ConsumerWidget {
  const DocumentsStep({super.key, required this.form, required this.onGo});

  final RegistrationForm form;
  final ValueChanged<String> onGo;

  static const code = 'documents';

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l = AppLocalizations.of(context);
    final step = form.stepOf(code);
    final provider = registrationControllerProvider(form.id);
    final state = ref.watch(provider);
    final controller = ref.read(provider.notifier);
    // "this paper is missing" is what the empty box already says
    final missing = {for (final slot in form.documents) 'items.${slot.key}'};
    return StepFrame(
      form: form,
      code: code,
      onGo: onGo,
      onNext: step.done ? () => onGo(StepFrame.after(form, code)) : null,
      children: [
        Text(l.documentsHint, style: const TextStyle(color: AppColors.ink2)),
        StepMessages(
          errors: [
            for (final e in step.errors)
              if (!missing.contains(e.field)) e,
          ],
          warnings: step.warnings,
        ),
        for (final slot in form.documents)
          DocumentSlotCard(
            slot: slot,
            rules: form.upload,
            busy: state.busy,
            sending:
                state.running == RegistrationController.uploading(slot.key),
            onAdd: (document) => controller.upload(form, slot, document),
            onRemove: (fileId) => controller.removeFile(form, fileId),
          ),
      ],
    );
  }
}
