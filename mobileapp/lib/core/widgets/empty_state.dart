import 'package:material_ui/material_ui.dart';

import '../theme/app_colors.dart';
import '../theme/spacing.dart';

/// "Nothing here yet", centred and scrollable for large fonts.
class EmptyState extends StatelessWidget {
  const EmptyState({
    super.key,
    required this.message,
    this.icon = Icons.inbox_outlined,
    this.action,
  });

  final String message;
  final IconData icon;
  final Widget? action;

  @override
  Widget build(BuildContext context) => Center(
    child: SingleChildScrollView(
      padding: const EdgeInsets.all(Space.xl),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          Icon(icon, size: 56, color: AppColors.grey),
          const SizedBox(height: Space.m),
          Text(
            message,
            textAlign: TextAlign.center,
            style: const TextStyle(color: AppColors.ink2, fontSize: 15),
          ),
          if (action != null) ...[const SizedBox(height: Space.l), action!],
        ],
      ),
    ),
  );
}
