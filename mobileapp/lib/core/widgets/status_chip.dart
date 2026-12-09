import 'package:material_ui/material_ui.dart';

import '../theme/app_colors.dart';

/// A small pill; `colour` is the server's value (green, amber, red, grey, blue).
class StatusChip extends StatelessWidget {
  const StatusChip({super.key, required this.label, this.colour});

  final String label;
  final String? colour;

  @override
  Widget build(BuildContext context) {
    final (text, background) = AppColors.server(colour);
    return DecoratedBox(
      decoration: BoxDecoration(
        color: background,
        borderRadius: BorderRadius.circular(999),
      ),
      child: Padding(
        padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 3),
        child: Text(
          label,
          style: TextStyle(
            color: text,
            fontSize: 12,
            fontWeight: FontWeight.w700,
          ),
        ),
      ),
    );
  }
}
