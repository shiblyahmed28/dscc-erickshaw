import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../../../core/models/bilingual.dart';
import '../../../../core/models/registration_form.dart';
import '../../../../core/router/citizen_links.dart';
import '../../../../core/widgets/alert_banner.dart';
import '../../../../core/widgets/buttons.dart';
import '../../../../core/widgets/field_error.dart';
import '../../../../l10n/app_localizations.dart';
import '../../applications/section_card.dart';
import 'registration_controller.dart';
import 'step_frame.dart';
import 'vehicle_step.dart';

/// Everything once more, the declaration and "submit".
class ReviewStep extends ConsumerStatefulWidget {
  const ReviewStep({super.key, required this.form, required this.onGo});

  final RegistrationForm form;
  final ValueChanged<String> onGo;

  static const code = 'declaration';

  @override
  ConsumerState<ReviewStep> createState() => _ReviewStepState();
}

class _ReviewStepState extends ConsumerState<ReviewStep> {
  late bool _agreed = widget.form.stepOf(ReviewStep.code).done;

  RegistrationForm get form => widget.form;

  Future<void> _submit() async {
    final router = GoRouter.of(context);
    final sent = await ref
        .read(registrationControllerProvider(form.id).notifier)
        .submit();
    if (sent) router.pushReplacement('/c/apply/${form.id}/done');
  }

  String _driver(Map<String, dynamic> driver, AppLocalizations l, String lang) {
    final shift = form.shifts
        .where((s) => s.code == driver['shift'])
        .map((s) => s.label.of(lang))
        .join();
    final summary = (driver['summary'] as Map? ?? const {})
        .cast<String, dynamic>();
    final who = driver['who'] == 'owner'
        ? l.driverMyself
        : Words.fromJson(summary, 'name').of(lang);
    return '$who ($shift)';
  }

  @override
  Widget build(BuildContext context) {
    final l = AppLocalizations.of(context);
    final lang = Localizations.localeOf(context).languageCode;
    final open = [
      for (final step in form.steps)
        if (step.code != ReviewStep.code && !step.done) step,
    ];
    final vehicle = form.vehicle;

    Widget part(String code, List<Widget> children) => SectionCard(
      title: form.stepOf(code).name.of(lang),
      children: [
        ...children,
        OutlineButton(label: l.change, onPressed: () => widget.onGo(code)),
      ],
    );

    return StepFrame(
      form: form,
      code: ReviewStep.code,
      onGo: widget.onGo,
      nextLabel: l.submitApplication,
      onNext: _agreed && open.isEmpty && form.ownerErrors.isEmpty
          ? _submit
          : null,
      children: [
        if (form.ownerErrors.isNotEmpty) ...[
          StepMessages(errors: form.ownerErrors),
          OutlineButton(
            label: l.changeDetails,
            onPressed: () => openPortalPage(context, ref, '/profile'),
          ),
        ],
        if (open.isNotEmpty)
          AlertBanner(
            message: l.finishStepsFirst(
              open.map((s) => s.name.of(lang)).join(', '),
            ),
          ),
        part('vehicle', [
          if (vehicle == null)
            const Text('—')
          else
            VehicleCard(vehicle: vehicle),
        ]),
        part('zone_garage', [
          Text('${l.garageLabel}: ${form.garage?.of(lang) ?? '—'}'),
          if (form.zoneId != null)
            Text('${l.zoneLabel}: ${form.zoneName.of(lang)}'),
        ]),
        part('drivers', [
          if (form.drivers.isEmpty) Text(l.driverNone),
          for (final driver in form.drivers) Text(_driver(driver, l, lang)),
        ]),
        part('documents', [
          for (final slot in form.documents)
            if (slot.fileIds.isNotEmpty) Text('✓ ${slot.name.of(lang)}'),
        ]),
        SectionCard(
          title: l.declarationTitle,
          children: [
            Text(form.declaration.of(lang)),
            CheckboxListTile(
              contentPadding: EdgeInsets.zero,
              controlAffinity: ListTileControlAffinity.leading,
              title: Text(l.declarationAgree),
              value: _agreed,
              onChanged: (value) => setState(() => _agreed = value!),
            ),
          ],
        ),
      ],
    );
  }
}
