import 'package:material_ui/material_ui.dart';

import '../theme/app_colors.dart';
import '../theme/spacing.dart';

enum AlertTone { danger, warning, info, success }

/// A message with an icon: colour is never the only signal.
class AlertBanner extends StatelessWidget {
  const AlertBanner({
    super.key,
    required this.message,
    this.tone = AlertTone.warning,
  });

  final String message;
  final AlertTone tone;

  @override
  Widget build(BuildContext context) {
    final (color, background, icon) = switch (tone) {
      AlertTone.danger => (
        AppColors.red,
        AppColors.redSoft,
        Icons.error_outline,
      ),
      AlertTone.warning => (
        const Color(0xFF7A5200),
        AppColors.goldSoft,
        Icons.warning_amber,
      ),
      AlertTone.info => (
        AppColors.blue,
        AppColors.blueSoft,
        Icons.info_outline,
      ),
      AlertTone.success => (
        AppColors.green,
        AppColors.greenSoft,
        Icons.check_circle_outline,
      ),
    };
    return Semantics(
      liveRegion: true,
      child: DecoratedBox(
        decoration: BoxDecoration(
          color: background,
          borderRadius: BorderRadius.circular(Radii.button),
        ),
        child: Padding(
          padding: const EdgeInsets.all(Space.m),
          child: Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Icon(icon, color: color),
              const SizedBox(width: Space.s),
              Expanded(
                child: Text(
                  message,
                  style: TextStyle(color: color, fontWeight: FontWeight.w600),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
