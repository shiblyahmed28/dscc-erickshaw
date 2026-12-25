import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../../../core/location/location_helper.dart';
import '../../../../core/models/licence_form.dart';
import '../../../../core/theme/app_colors.dart';
import '../../../../core/theme/spacing.dart';
import '../../../../core/util/bn_digits.dart';
import '../../../../core/widgets/buttons.dart';
import '../../../../core/widgets/field_error.dart';
import '../../../../l10n/app_localizations.dart';

/// What the citizen has in the fields of one part, saved or not.
class SectionValues {
  SectionValues(FormSection section)
    : _inputs = section.inputs,
      _values = {for (final i in section.inputs) i.code: i.value};

  final List<FormInput> _inputs;
  final Map<String, Object?> _values;

  Object? operator [](String code) => _values[code];
  void operator []=(String code, Object? value) => _values[code] = value;

  /// Is the field asked for now (its tick may be off)?
  bool wanted(FormInput input) =>
      input.requiredWith.isEmpty || _values[input.requiredWith] == true;

  bool _empty(FormInput input) => switch (_values[input.code]) {
    null => true,
    final String text => text.trim().isEmpty,
    _ => false,
  };

  /// The fields the server still waits for.
  List<FormInput> get missing => [
    for (final input in _inputs)
      if (!input.optional && wanted(input) && _empty(input)) input,
  ];

  /// As the web form sends them: empty fields are left out, a tick is always
  /// said, and digits are Latin where a number is meant.
  Map<String, Object> toJson() {
    final out = <String, Object>{};
    for (final input in _inputs) {
      final value = _values[input.code];
      if (value is bool) {
        out[input.code] = value;
      } else if (value is PlacePoint) {
        out['lat'] = value.lat;
        out['lon'] = value.lon;
      } else if (value is String && value.trim().isNotEmpty && wanted(input)) {
        out[input.code] = switch (input.kind) {
          InputKind.number ||
          InputKind.decimal ||
          InputKind.tel => toAsciiDigits(value.trim()),
          _ => value.trim(),
        };
      }
    }
    return out;
  }
}

/// One field, drawn by the kind the server gave it.
class InputField extends StatelessWidget {
  const InputField({
    super.key,
    required this.input,
    required this.value,
    required this.onChanged,
    this.error,
  });

  final FormInput input;
  final Object? value;
  final ValueChanged<Object?> onChanged;
  final String? error;

  @override
  Widget build(BuildContext context) {
    final l = AppLocalizations.of(context);
    final lang = Localizations.localeOf(context).languageCode;
    final label = input.optional
        ? '${input.label.of(lang)} (${l.optional})'
        : input.label.of(lang);
    return switch (input.kind) {
      InputKind.tick => CheckboxListTile(
        contentPadding: EdgeInsets.zero,
        controlAffinity: ListTileControlAffinity.leading,
        title: Text(label),
        value: value == true,
        onChanged: (on) => onChanged(on),
      ),
      InputKind.choice => DropdownButtonFormField<String>(
        initialValue: input.options.any((o) => o.code == value)
            ? value as String?
            : null,
        isExpanded: true,
        decoration: InputDecoration(labelText: label, errorText: error),
        items: [
          for (final option in input.options)
            DropdownMenuItem(
              value: option.code,
              child: Text(option.label.of(lang)),
            ),
        ],
        onChanged: onChanged,
      ),
      InputKind.location => LocationField(
        label: label,
        value: value as PlacePoint?,
        error: error,
        onChanged: onChanged,
      ),
      _ => TextFormField(
        initialValue: value as String? ?? '',
        minLines: 1,
        maxLines: input.kind == InputKind.long ? 4 : 1,
        keyboardType: switch (input.kind) {
          InputKind.tel => TextInputType.phone,
          InputKind.email => TextInputType.emailAddress,
          InputKind.number => TextInputType.number,
          InputKind.decimal => const TextInputType.numberWithOptions(
            decimal: true,
          ),
          InputKind.long => TextInputType.multiline,
          _ => TextInputType.text,
        },
        decoration: InputDecoration(
          labelText: label,
          errorText: error,
          errorMaxLines: 3,
        ),
        onChanged: onChanged,
      ),
    };
  }
}

/// "Take my location": the phone's position, no map.
class LocationField extends ConsumerStatefulWidget {
  const LocationField({
    super.key,
    required this.label,
    required this.value,
    required this.onChanged,
    this.error,
  });

  final String label;
  final PlacePoint? value;
  final ValueChanged<Object?> onChanged;
  final String? error;

  @override
  ConsumerState<LocationField> createState() => _LocationFieldState();
}

class _LocationFieldState extends ConsumerState<LocationField> {
  bool _busy = false;
  LocationProblem? _problem;

  Future<void> _take() async {
    setState(() {
      _busy = true;
      _problem = null;
    });
    PlacePoint? found;
    LocationProblem? problem;
    try {
      found = await ref.read(locationHelperProvider).here();
    } on LocationException catch (e) {
      problem = e.problem;
    }
    if (!mounted) return;
    setState(() {
      _busy = false;
      _problem = problem;
    });
    if (found != null) widget.onChanged(found);
  }

  @override
  Widget build(BuildContext context) {
    final l = AppLocalizations.of(context);
    final lang = Localizations.localeOf(context).languageCode;
    final point = widget.value;
    final problem = _problem;
    String degrees(double value) => localDigits(value.toStringAsFixed(5), lang);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      spacing: Space.s,
      children: [
        Text(widget.label, style: const TextStyle(fontWeight: FontWeight.w600)),
        if (point != null)
          Row(
            spacing: Space.s,
            children: [
              const Icon(Icons.location_on, color: AppColors.green),
              Expanded(
                child: Text(
                  [
                    '${degrees(point.lat)}, ${degrees(point.lon)}',
                    if (point.ward.of(lang).isNotEmpty) point.ward.of(lang),
                  ].join(' · '),
                ),
              ),
            ],
          ),
        OutlineButton(
          label: point == null ? l.takeLocation : l.takeLocationAgain,
          icon: Icons.my_location,
          loading: _busy,
          onPressed: _busy ? null : _take,
        ),
        FieldError(switch (problem) {
          null => widget.error,
          LocationProblem.off => l.locationOff,
          LocationProblem.denied || LocationProblem.blocked => l.locationDenied,
          LocationProblem.notFound => l.locationNotFound,
        }),
        if (problem == LocationProblem.off ||
            problem == LocationProblem.blocked)
          TextButton(
            onPressed: () =>
                ref.read(locationHelperProvider).openSettings(problem!),
            child: Text(l.openPhoneSettings),
          ),
      ],
    );
  }
}
