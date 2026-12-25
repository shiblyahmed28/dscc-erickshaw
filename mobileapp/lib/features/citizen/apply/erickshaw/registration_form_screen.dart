import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../../../core/api/api_error.dart';
import '../../../../core/models/registration_form.dart';
import '../../../../core/theme/app_colors.dart';
import '../../../../core/theme/spacing.dart';
import '../../../../core/widgets/buttons.dart';
import '../../../../core/widgets/load_error.dart';
import '../../../../core/widgets/loading_view.dart';
import '../../../../l10n/app_localizations.dart';
import '../../applications/section_card.dart';
import 'documents_step.dart';
import 'drivers_step.dart';
import 'garage_step.dart';
import 'registration_repository.dart';
import 'review_step.dart';
import 'vehicle_step.dart';

/// One draft: the form fee while it is due, then the steps. It opens at the
/// first step still to do.
class RegistrationFormScreen extends ConsumerStatefulWidget {
  const RegistrationFormScreen({super.key, required this.id});

  final String id;

  @override
  ConsumerState<RegistrationFormScreen> createState() =>
      _RegistrationFormScreenState();
}

class _RegistrationFormScreenState
    extends ConsumerState<RegistrationFormScreen> {
  /// The step the citizen went to; null follows the server.
  String? _step;

  void _go(String step) => setState(() => _step = step);

  @override
  Widget build(BuildContext context) {
    final provider = registrationFormProvider(widget.id);
    ref.listen(provider, (_, next) {
      final error = next.error;
      // submitted already (here or on the web): its page shows how it stands
      if (error is ApiError && error.status == 404 && !next.isLoading) {
        context.pushReplacement('/c/applications/${widget.id}');
      }
    });
    final found = ref.watch(provider);
    final form = found.value;
    if (form == null || form.billId != null) {
      return Scaffold(
        appBar: AppBar(title: Text(form?.service.of(_lang) ?? '')),
        body: SafeArea(
          child: ListView(
            padding: const EdgeInsets.all(Space.m),
            children: [
              if (form != null)
                _FormFee(form: form)
              else if (found.hasError && !found.isLoading)
                LoadError(
                  error: found.error,
                  onRetry: () => ref.invalidate(provider),
                )
              else
                const LoadingView(),
            ],
          ),
        ),
      );
    }
    // the first look decides; a saved step does not move the page by itself
    final step = _step ??= form.step;
    return switch (step) {
      'vehicle' => VehicleStep(form: form, onGo: _go),
      'zone_garage' => GarageStep(form: form, onGo: _go),
      'drivers' => DriversStep(form: form, onGo: _go),
      'documents' => DocumentsStep(form: form, onGo: _go),
      _ => ReviewStep(form: form, onGo: _go),
    };
  }

  String get _lang => Localizations.localeOf(context).languageCode;
}

class _FormFee extends ConsumerWidget {
  const _FormFee({required this.form});

  final RegistrationForm form;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l = AppLocalizations.of(context);
    return SectionCard(
      title: l.formFeeTitle,
      children: [
        Text(l.formFeeHint),
        PrimaryButton(
          label: l.goToPayment,
          onPressed: () async {
            await context.push('/c/bills/${form.billId}');
            ref.invalidate(registrationFormProvider(form.id));
          },
        ),
        Text(
          l.draftSaved,
          style: const TextStyle(fontSize: 13, color: AppColors.ink2),
        ),
      ],
    );
  }
}
