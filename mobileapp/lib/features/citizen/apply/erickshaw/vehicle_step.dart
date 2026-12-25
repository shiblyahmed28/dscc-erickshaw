import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../../../core/api/api_error.dart';
import '../../../../core/models/registration_form.dart';
import '../../../../core/theme/app_colors.dart';
import '../../../../core/theme/spacing.dart';
import '../../../../core/util/bn_digits.dart';
import '../../../../core/widgets/alert_banner.dart';
import '../../../../core/widgets/buttons.dart';
import '../../../../core/widgets/field_error.dart';
import '../../../../l10n/app_localizations.dart';
import '../../applications/section_card.dart';
import 'manual_chassis_card.dart';
import 'registration_controller.dart';
import 'step_frame.dart';

/// Mockup 9: the chassis number and the sale code. A match shows only the
/// maker and the model.
class VehicleStep extends ConsumerWidget {
  const VehicleStep({super.key, required this.form, required this.onGo});

  final RegistrationForm form;
  final ValueChanged<String> onGo;

  static const code = 'vehicle';

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final step = form.stepOf(code);
    final vehicle = form.vehicle;
    final asked = {
      if (vehicle != null) ...[
        'applicant_battery.serial_no',
        'applicant_battery.capacity_ah',
      ],
    };
    return StepFrame(
      form: form,
      code: code,
      onGo: onGo,
      onNext: step.done ? () => onGo(StepFrame.after(form, code)) : null,
      children: [
        if (vehicle == null)
          _Check(form: form)
        else ...[
          VehicleCard(
            vehicle: vehicle,
            onChange: () => ref
                .read(registrationControllerProvider(form.id).notifier)
                .save(code, const {}),
          ),
          _Battery(form: form, vehicle: vehicle),
        ],
        StepMessages(
          errors: [
            for (final e in step.errors)
              if (!asked.contains(e.field) && !e.field.startsWith('manual.')) e,
          ],
          warnings: vehicle?.typed ?? false ? const [] : step.warnings,
        ),
      ],
    );
  }
}

/// The chosen vehicle: maker, model and the number the citizen gave.
class VehicleCard extends StatelessWidget {
  const VehicleCard({super.key, required this.vehicle, this.onChange});

  final ChosenVehicle vehicle;
  final VoidCallback? onChange;

  @override
  Widget build(BuildContext context) {
    final l = AppLocalizations.of(context);
    final lang = Localizations.localeOf(context).languageCode;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      spacing: Space.s,
      children: [
        MatchCard(
          model: vehicle.model,
          maker: vehicle.maker.of(lang),
          number: vehicle.chassisNo,
        ),
        if (vehicle.typed) AlertBanner(message: l.manualNote),
        if (onChange != null)
          OutlineButton(label: l.change, onPressed: onChange),
      ],
    );
  }
}

class MatchCard extends StatelessWidget {
  const MatchCard({
    super.key,
    required this.model,
    required this.maker,
    this.number = '',
  });

  final String model;
  final String maker;
  final String number;

  @override
  Widget build(BuildContext context) {
    final l = AppLocalizations.of(context);
    return Card(
      color: AppColors.greenSoft,
      child: ListTile(
        leading: const Icon(Icons.check_circle, color: AppColors.green),
        title: Text(l.vehicleModel(model.isEmpty ? '—' : model)),
        subtitle: Text(
          [
            l.vehicleMaker(maker.isEmpty ? '—' : maker),
            if (number.isNotEmpty) number,
          ].join('\n'),
        ),
      ),
    );
  }
}

class _Check extends ConsumerStatefulWidget {
  const _Check({required this.form});

  final RegistrationForm form;

  @override
  ConsumerState<_Check> createState() => _CheckState();
}

class _CheckState extends ConsumerState<_Check> {
  final _number = TextEditingController();
  final _code = TextEditingController();

  @override
  void dispose() {
    _number.dispose();
    _code.dispose();
    super.dispose();
  }

  void _changed(String _) {
    ref.read(chassisCheckProvider.notifier).clear();
    setState(() {});
  }

  void _use(ChassisAnswer answer) => ref
      .read(registrationControllerProvider(widget.form.id).notifier)
      .save(VehicleStep.code, {
        'mode': 'new',
        'chassis_master_id': answer.id,
        'claim_token': answer.claimToken,
        'vehicle': <String, dynamic>{},
        'photos': <String, dynamic>{},
      });

  @override
  Widget build(BuildContext context) {
    final l = AppLocalizations.of(context);
    final lang = Localizations.localeOf(context).languageCode;
    final check = ref.watch(chassisCheckProvider);
    final busy = ref.watch(registrationControllerProvider(widget.form.id)).busy;
    final answer = check.isLoading ? null : check.value;
    final error = check.isLoading ? null : check.error;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      spacing: Space.m,
      children: [
        TextField(
          controller: _number,
          textCapitalization: TextCapitalization.characters,
          autocorrect: false,
          decoration: InputDecoration(labelText: l.chassisLabel),
          onChanged: _changed,
        ),
        if (widget.form.saleCodeRequired)
          TextField(
            controller: _code,
            textCapitalization: TextCapitalization.characters,
            autocorrect: false,
            decoration: InputDecoration(labelText: l.saleCodeLabel),
            onChanged: _changed,
          ),
        if (answer == null || !answer.found)
          OutlineButton(
            label: l.chassisCheck,
            icon: Icons.search,
            loading: check.isLoading,
            onPressed: _number.text.trim().isEmpty
                ? null
                : () {
                    FocusScope.of(context).unfocus();
                    ref
                        .read(chassisCheckProvider.notifier)
                        .check(
                          toAsciiDigits(_number.text),
                          toAsciiDigits(_code.text),
                        );
                  },
          )
        else ...[
          MatchCard(model: answer.model, maker: answer.maker.of(lang)),
          PrimaryButton(
            label: l.chassisUse,
            onPressed: busy ? null : () => _use(answer),
          ),
        ],
        if (answer != null && !answer.found) ...[
          AlertBanner(message: answer.message.of(lang), tone: AlertTone.danger),
          if (widget.form.manualAllowed)
            ManualChassisCard(form: widget.form, number: _number.text.trim()),
        ],
        if (error is ApiError)
          AlertBanner(message: error.text(l, lang), tone: AlertTone.danger),
      ],
    );
  }
}

/// The battery as the citizen declares it; may stay empty.
class _Battery extends ConsumerStatefulWidget {
  const _Battery({required this.form, required this.vehicle});

  final RegistrationForm form;
  final ChosenVehicle vehicle;

  @override
  ConsumerState<_Battery> createState() => _BatteryState();
}

class _BatteryState extends ConsumerState<_Battery> {
  late final _serial = TextEditingController(
    text: widget.vehicle.batterySerial,
  );
  late final _capacity = TextEditingController(
    text: widget.vehicle.batteryCapacity,
  );

  @override
  void dispose() {
    _serial.dispose();
    _capacity.dispose();
    super.dispose();
  }

  Future<void> _save() async {
    final saved = await ref
        .read(registrationControllerProvider(widget.form.id).notifier)
        .save(VehicleStep.code, {
          ...widget.vehicle.body,
          'applicant_battery': {
            'serial_no': _serial.text.trim(),
            'capacity_ah': toAsciiDigits(_capacity.text.trim()),
          },
        });
    if (!saved || !mounted) return;
    // as the server keeps it (120 is 120.00 there)
    await WidgetsBinding.instance.endOfFrame;
    if (!mounted) return;
    setState(() {
      _serial.text = widget.vehicle.batterySerial;
      _capacity.text = widget.vehicle.batteryCapacity;
    });
  }

  @override
  Widget build(BuildContext context) {
    final l = AppLocalizations.of(context);
    final lang = Localizations.localeOf(context).languageCode;
    final errors = widget.form.stepOf(VehicleStep.code).errors;
    final busy = ref.watch(registrationControllerProvider(widget.form.id)).busy;
    final changed =
        _serial.text != widget.vehicle.batterySerial ||
        _capacity.text != widget.vehicle.batteryCapacity;
    return SectionCard(
      title: l.batteryTitle,
      children: [
        TextField(
          controller: _serial,
          onChanged: (_) => setState(() {}),
          decoration: InputDecoration(
            labelText: l.batterySerial,
            errorText: messageFor(errors, 'applicant_battery.serial_no', lang),
            errorMaxLines: 3,
          ),
        ),
        TextField(
          controller: _capacity,
          keyboardType: const TextInputType.numberWithOptions(decimal: true),
          onChanged: (_) => setState(() {}),
          decoration: InputDecoration(
            labelText: l.batteryCapacity,
            errorText: messageFor(
              errors,
              'applicant_battery.capacity_ah',
              lang,
            ),
            errorMaxLines: 3,
          ),
        ),
        if (changed)
          OutlineButton(label: l.save, onPressed: busy ? null : _save),
      ],
    );
  }
}
