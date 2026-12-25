import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../../../core/models/registration_form.dart';
import '../../../../core/theme/app_colors.dart';
import '../../../../core/util/bn_digits.dart';
import '../../../../core/widgets/buttons.dart';
import '../../../../core/widgets/field_error.dart';
import '../../../../l10n/app_localizations.dart';
import '../../applications/section_card.dart';
import 'registration_controller.dart';
import 'step_frame.dart';

/// Asks for a date of birth; a test answers without the calendar.
final birthDatePickerProvider =
    Provider<Future<DateTime?> Function(BuildContext, DateTime?)>(
      (ref) => (context, chosen) {
        final today = toDhaka(DateTime.now());
        return showDatePicker(
          context: context,
          initialDate: chosen ?? DateTime(today.year - 30),
          firstDate: DateTime(1900),
          lastDate: DateTime(today.year, today.month, today.day),
          initialDatePickerMode: DatePickerMode.year,
        );
      },
    );

/// Nobody, the citizen, or other people described by name and NID.
class DriversStep extends ConsumerStatefulWidget {
  const DriversStep({super.key, required this.form, required this.onGo});

  final RegistrationForm form;
  final ValueChanged<String> onGo;

  static const code = 'drivers';

  @override
  ConsumerState<DriversStep> createState() => _DriversStepState();
}

class _DriversStepState extends ConsumerState<DriversStep> {
  late final List<Map<String, dynamic>> _drivers = [
    for (final driver in widget.form.drivers) {...driver},
  ];

  /// A message belongs to what was sent: a change of the list drops it.
  bool _stale = false;

  RegistrationForm get form => widget.form;

  void _edit(void Function() change) => setState(() {
    change();
    _stale = true;
  });

  String _freeShift() {
    final taken = {for (final d in _drivers) d['shift']};
    for (final shift in form.shifts) {
      if (!taken.contains(shift.code)) return shift.code;
    }
    return form.shifts.first.code;
  }

  Future<void> _next() async {
    FocusScope.of(context).unfocus();
    final done = await ref
        .read(registrationControllerProvider(form.id).notifier)
        .save(DriversStep.code, {'drivers': _drivers});
    if (!mounted) return;
    setState(() => _stale = false);
    if (done) widget.onGo(StepFrame.after(form, DriversStep.code));
  }

  @override
  Widget build(BuildContext context) {
    final l = AppLocalizations.of(context);
    final lang = Localizations.localeOf(context).languageCode;
    final errors = _stale
        ? const <FieldMessage>[]
        : form.stepOf(DriversStep.code).errors;
    final myself = _drivers.any((d) => d['who'] == 'owner');
    final room = _drivers.length < form.maxDrivers;
    var number = 0;
    return StepFrame(
      form: form,
      code: DriversStep.code,
      onGo: widget.onGo,
      onNext: _next,
      children: [
        Text(l.driverHint, style: const TextStyle(color: AppColors.ink2)),
        Card(
          clipBehavior: Clip.antiAlias,
          child: SwitchListTile(
            title: Text(l.driverMyself),
            value: myself,
            onChanged: !myself && !room
                ? null
                : (on) => _edit(() {
                    if (on) {
                      _drivers.add({'shift': _freeShift(), 'who': 'owner'});
                    } else {
                      _drivers.removeWhere((d) => d['who'] == 'owner');
                    }
                  }),
          ),
        ),
        for (final (index, driver) in _drivers.indexed)
          if (driver['who'] != 'owner')
            _DriverCard(
              key: ObjectKey(driver),
              title: l.driverNumber(localDigits('${++number}', lang)),
              form: form,
              driver: driver,
              errorOf: (field) =>
                  messageFor(errors, 'drivers.$index.$field', lang),
              onChanged: (change) => _edit(change),
              onRemove: () => _edit(() => _drivers.remove(driver)),
            ),
        if (_drivers.isEmpty)
          Text(
            l.driverNone,
            style: const TextStyle(fontWeight: FontWeight.w600),
          ),
        if (room)
          OutlineButton(
            label: l.driverAdd,
            icon: Icons.person_add_alt,
            onPressed: () => _edit(
              () => _drivers.add({
                'shift': _freeShift(),
                'who': 'new',
                'person': <String, dynamic>{},
              }),
            ),
          ),
        StepMessages(
          errors: [
            for (final e in errors)
              if (!_DriverCard.shows(e.field)) e,
          ],
          warnings: _stale ? const [] : form.stepOf(DriversStep.code).warnings,
        ),
      ],
    );
  }
}

class _DriverCard extends ConsumerWidget {
  const _DriverCard({
    super.key,
    required this.title,
    required this.form,
    required this.driver,
    required this.errorOf,
    required this.onChanged,
    required this.onRemove,
  });

  final String title;
  final RegistrationForm form;
  final Map<String, dynamic> driver;
  final String? Function(String field) errorOf;
  final ValueChanged<void Function()> onChanged;
  final VoidCallback onRemove;

  static final _own = RegExp(
    r'^drivers\.\d+\.(shift|person\.(name_bn|name_en|date_of_birth|gender|mobile|nid))$',
  );

  /// Whether this card shows the message itself.
  static bool shows(String field) => _own.hasMatch(field);

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l = AppLocalizations.of(context);
    final lang = Localizations.localeOf(context).languageCode;
    final person = (driver['person'] as Map? ?? const {})
        .cast<String, dynamic>();

    void set(String key, String value) => onChanged(
      () => driver['person'] = {...?driver['person'] as Map?, key: value},
    );

    Widget field(
      String key,
      String label, {
      TextInputType? keyboard,
      String? hint,
      int? digits,
    }) => TextFormField(
      initialValue: person[key] as String? ?? '',
      keyboardType: keyboard,
      inputFormatters: [
        if (digits != null) ...[
          FilteringTextInputFormatter.allow(RegExp('[0-9০-৯+]')),
          LengthLimitingTextInputFormatter(digits),
        ],
      ],
      decoration: InputDecoration(
        labelText: label,
        helperText: hint,
        errorText: errorOf('person.$key'),
        errorMaxLines: 3,
      ),
      onChanged: (value) =>
          set(key, digits == null ? value.trim() : toAsciiDigits(value)),
    );

    final birth = person['date_of_birth'] as String? ?? '';
    final birthError = errorOf('person.date_of_birth');
    return SectionCard(
      title: title,
      children: [
        DropdownButtonFormField<String>(
          initialValue: driver['shift'] as String?,
          isExpanded: true,
          decoration: InputDecoration(
            labelText: l.shiftLabel,
            errorText: errorOf('shift'),
          ),
          items: [
            for (final shift in form.shifts)
              DropdownMenuItem(
                value: shift.code,
                child: Text(shift.label.of(lang)),
              ),
          ],
          onChanged: (value) => onChanged(() => driver['shift'] = value),
        ),
        field('name_bn', l.nameBnLabel),
        field('name_en', l.nameEnglishLabel),
        OutlineButton(
          label: birth.isEmpty
              ? '${l.birthDateLabel}: ${l.chooseDate}'
              : '${l.birthDateLabel}: ${formatDate(birth, lang)}',
          icon: Icons.calendar_today_outlined,
          onPressed: () async {
            final date = await ref.read(birthDatePickerProvider)(
              context,
              DateTime.tryParse(birth),
            );
            if (date != null) {
              set('date_of_birth', date.toIso8601String().substring(0, 10));
            }
          },
        ),
        FieldError(birthError),
        DropdownButtonFormField<String>(
          initialValue: person['gender'] as String?,
          isExpanded: true,
          decoration: InputDecoration(
            labelText: l.genderLabel,
            errorText: errorOf('person.gender'),
          ),
          items: [
            DropdownMenuItem(value: 'MALE', child: Text(l.genderMale)),
            DropdownMenuItem(value: 'FEMALE', child: Text(l.genderFemale)),
            DropdownMenuItem(value: 'THIRD_GENDER', child: Text(l.genderThird)),
          ],
          onChanged: (value) => set('gender', value!),
        ),
        field(
          'mobile',
          l.mobileLabel,
          keyboard: TextInputType.phone,
          hint: l.mobileExample,
          digits: 14,
        ),
        field(
          'nid',
          l.nidLabel,
          keyboard: TextInputType.number,
          hint: l.nidHint,
          digits: 17,
        ),
        TextButton.icon(
          icon: const Icon(Icons.delete_outline),
          label: Text(l.driverRemove),
          onPressed: onRemove,
        ),
      ],
    );
  }
}
