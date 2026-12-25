import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../../../core/models/registration_form.dart';
import '../../../../core/util/bn_digits.dart';
import '../../../../core/widgets/buttons.dart';
import '../../../../core/widgets/field_error.dart';
import '../../../../l10n/app_localizations.dart';
import '../../applications/section_card.dart';
import 'registration_controller.dart';
import 'vehicle_step.dart';

/// A chassis the system does not have, typed by the citizen. Shown only when
/// the server allows it.
class ManualChassisCard extends ConsumerStatefulWidget {
  const ManualChassisCard({
    super.key,
    required this.form,
    required this.number,
  });

  final RegistrationForm form;
  final String number;

  @override
  ConsumerState<ManualChassisCard> createState() => _ManualChassisCardState();
}

class _ManualChassisCardState extends ConsumerState<ManualChassisCard> {
  static const _fields = [
    'chassis_no',
    'motor_no',
    'manufacturer_name_text',
    'model_name_text',
    'body_colour',
    'manufacture_year',
    'passenger_capacity',
  ];
  static const _numbers = {'manufacture_year', 'passenger_capacity'};

  late final _text = {
    for (final field in _fields)
      field: TextEditingController(
        text: field == 'chassis_no' ? widget.number : '',
      ),
  };
  bool _open = false;
  bool _sent = false;

  @override
  void dispose() {
    for (final controller in _text.values) {
      controller.dispose();
    }
    super.dispose();
  }

  Future<void> _use() async {
    FocusScope.of(context).unfocus();
    await ref
        .read(registrationControllerProvider(widget.form.id).notifier)
        .save(VehicleStep.code, {
          'mode': 'new',
          'manual': {
            for (final MapEntry(:key, :value) in _text.entries)
              key: _numbers.contains(key)
                  ? toAsciiDigits(value.text.trim())
                  : value.text.trim(),
          },
          'vehicle': <String, dynamic>{},
          'photos': <String, dynamic>{},
        });
    if (mounted) setState(() => _sent = true);
  }

  @override
  Widget build(BuildContext context) {
    final l = AppLocalizations.of(context);
    final lang = Localizations.localeOf(context).languageCode;
    if (!_open) {
      return OutlineButton(
        label: l.manualOffer,
        icon: Icons.edit_outlined,
        onPressed: () => setState(() => _open = true),
      );
    }
    final state = ref.watch(registrationControllerProvider(widget.form.id));
    final errors = _sent
        ? widget.form.stepOf(VehicleStep.code).errors
        : const <FieldMessage>[];
    return SectionCard(
      title: l.manualOffer,
      children: [
        Text(l.manualHint),
        for (final field in _fields)
          TextField(
            controller: _text[field],
            keyboardType: _numbers.contains(field)
                ? TextInputType.number
                : null,
            onChanged: (_) => setState(() {}),
            decoration: InputDecoration(
              labelText: switch (field) {
                'chassis_no' => l.chassisLabel,
                'motor_no' => l.motorLabel,
                'manufacturer_name_text' => l.makerLabel,
                'model_name_text' => l.modelLabel,
                'body_colour' => l.colourLabel,
                'manufacture_year' => l.yearLabel,
                _ => l.seatsLabel,
              },
              errorText: messageFor(errors, 'manual.$field', lang),
              errorMaxLines: 3,
            ),
          ),
        PrimaryButton(
          label: l.chassisUse,
          loading: state.busy,
          onPressed: _text.values.any((c) => c.text.trim().isEmpty)
              ? null
              : _use,
        ),
      ],
    );
  }
}
