import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../../../core/models/registration_form.dart';
import '../../../../core/widgets/alert_banner.dart';
import '../../../../core/widgets/wizard_scaffold.dart';
import '../../../../l10n/app_localizations.dart';
import 'registration_controller.dart';

/// What every step of the registration form shares.
class StepFrame extends ConsumerWidget {
  const StepFrame({
    super.key,
    required this.form,
    required this.code,
    required this.onGo,
    required this.children,
    required this.onNext,
    this.nextLabel,
  });

  final RegistrationForm form;
  final String code;
  final ValueChanged<String> onGo;
  final List<Widget> children;

  /// Null while the step is not finished.
  final VoidCallback? onNext;
  final String? nextLabel;

  static String after(RegistrationForm form, String code) =>
      form.steps[form.steps.indexWhere((s) => s.code == code) + 1].code;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l = AppLocalizations.of(context);
    final lang = Localizations.localeOf(context).languageCode;
    final state = ref.watch(registrationControllerProvider(form.id));
    final index = form.steps.indexWhere((s) => s.code == code);
    return WizardScaffold(
      title: form.service.of(lang),
      step: index + 1,
      total: form.steps.length,
      stepName: form.steps[index].name.of(lang),
      nextLabel: nextLabel ?? l.next,
      busy: state.busy,
      onNext: onNext,
      onBack: index == 0 ? null : () => onGo(form.steps[index - 1].code),
      children: [
        ...children,
        if (state.error != null)
          AlertBanner(
            message: state.error!.text(l, lang),
            tone: AlertTone.danger,
          ),
      ],
    );
  }
}
