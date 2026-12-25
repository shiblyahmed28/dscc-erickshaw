import 'package:material_ui/material_ui.dart';

import '../../l10n/app_localizations.dart';
import '../theme/app_colors.dart';
import '../theme/spacing.dart';
import '../util/bn_digits.dart';
import 'buttons.dart';
import 'progress_dashes.dart';

/// One step of a long form: the dashes, the name of the step, its fields and
/// the big button at the bottom.
class WizardScaffold extends StatelessWidget {
  const WizardScaffold({
    super.key,
    required this.title,
    required this.step,
    required this.total,
    required this.stepName,
    required this.children,
    required this.nextLabel,
    required this.onNext,
    this.onBack,
    this.busy = false,
  });

  final String title;

  /// Counts from 1.
  final int step;
  final int total;
  final String stepName;
  final List<Widget> children;
  final String nextLabel;

  /// Null while the step is not finished.
  final VoidCallback? onNext;
  final VoidCallback? onBack;
  final bool busy;

  @override
  Widget build(BuildContext context) {
    final l = AppLocalizations.of(context);
    final lang = Localizations.localeOf(context).languageCode;
    return Scaffold(
      appBar: AppBar(title: Text(title)),
      body: SafeArea(
        child: SingleChildScrollView(
          key: ValueKey(step), // a new step starts at its top
          padding: const EdgeInsets.all(Space.m),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            spacing: Space.m,
            children: [
              ProgressDashes(total: total, current: step),
              Text(
                l.stepNamed(
                  localDigits('$step', lang),
                  localDigits('$total', lang),
                  stepName,
                ),
                style: const TextStyle(color: AppColors.ink2),
              ),
              ...children,
            ],
          ),
        ),
      ),
      bottomNavigationBar: SafeArea(
        child: Padding(
          padding: EdgeInsets.fromLTRB(
            Space.m,
            Space.m,
            Space.m,
            Space.m + MediaQuery.viewInsetsOf(context).bottom,
          ),
          child: Row(
            spacing: Space.s,
            children: [
              if (onBack != null)
                Expanded(
                  child: OutlineButton(
                    label: l.previous,
                    onPressed: busy ? null : onBack,
                  ),
                ),
              Expanded(
                flex: 2,
                child: PrimaryButton(
                  label: nextLabel,
                  loading: busy,
                  onPressed: onNext,
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
