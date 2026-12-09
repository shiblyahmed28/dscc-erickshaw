import 'package:material_ui/material_ui.dart';

import '../theme/app_colors.dart';
import '../theme/spacing.dart';
import 'buttons.dart';

class TodoItem {
  const TodoItem({
    required this.title,
    this.subtitle,
    this.actionLabel,
    this.onTap,
  });

  final String title;
  final String? subtitle;
  final String? actionLabel;
  final VoidCallback? onTap;
}

/// The gold box "আপনার করণীয়": what to do next, with its buttons.
class TodoCard extends StatelessWidget {
  const TodoCard({super.key, required this.title, required this.items});

  final String title;
  final List<TodoItem> items;

  @override
  Widget build(BuildContext context) => DecoratedBox(
    decoration: BoxDecoration(
      color: AppColors.goldSoft,
      border: Border.all(color: AppColors.gold, width: 1.5),
      borderRadius: BorderRadius.circular(Radii.card),
    ),
    child: Padding(
      padding: const EdgeInsets.all(Space.m),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Text(
            title,
            style: const TextStyle(fontSize: 16, fontWeight: FontWeight.w700),
          ),
          for (final item in items) ...[
            const SizedBox(height: Space.m),
            Text(
              item.title,
              style: const TextStyle(fontWeight: FontWeight.w600),
            ),
            if (item.subtitle != null)
              Text(
                item.subtitle!,
                style: const TextStyle(fontSize: 12, color: AppColors.ink2),
              ),
            if (item.actionLabel != null) ...[
              const SizedBox(height: Space.s),
              GoldButton(label: item.actionLabel!, onPressed: item.onTap),
            ],
          ],
        ],
      ),
    ),
  );
}
