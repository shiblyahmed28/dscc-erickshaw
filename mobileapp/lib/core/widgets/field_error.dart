import 'package:material_ui/material_ui.dart';

import '../models/registration_form.dart';
import '../theme/app_colors.dart';
import '../theme/spacing.dart';
import 'alert_banner.dart';

/// The server's message for [field], to show under that field; null when it
/// has none.
String? messageFor(List<FieldMessage> errors, String field, String lang) {
  for (final error in errors) {
    if (error.field == field) return error.message.of(lang);
  }
  return null;
}

/// A message under something that is not a text field.
class FieldError extends StatelessWidget {
  const FieldError(this.message, {super.key});

  final String? message;

  @override
  Widget build(BuildContext context) => message == null
      ? const SizedBox.shrink()
      : Semantics(
          liveRegion: true,
          child: Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            spacing: Space.xs,
            children: [
              const Icon(Icons.error_outline, size: 18, color: AppColors.red),
              Expanded(
                child: Text(
                  message!,
                  style: const TextStyle(fontSize: 13, color: AppColors.red),
                ),
              ),
            ],
          ),
        );
}

/// What no field of the screen shows: each message once.
class StepMessages extends StatelessWidget {
  const StepMessages({
    super.key,
    this.errors = const [],
    this.warnings = const [],
  });

  final List<FieldMessage> errors;
  final List<FieldMessage> warnings;

  @override
  Widget build(BuildContext context) {
    final lang = Localizations.localeOf(context).languageCode;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      spacing: Space.s,
      children: [
        for (final text in {for (final e in errors) e.message.of(lang)})
          AlertBanner(message: text, tone: AlertTone.danger),
        for (final text in {for (final w in warnings) w.message.of(lang)})
          AlertBanner(message: text),
      ],
    );
  }
}
