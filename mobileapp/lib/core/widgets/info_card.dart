import 'package:material_ui/material_ui.dart';

import '../theme/app_colors.dart';
import '../theme/spacing.dart';

class InfoRow {
  const InfoRow(this.label, this.value, {this.onTap});

  final String label;
  final String value;

  /// A row with an action is a link: green, with a chevron.
  final VoidCallback? onTap;
}

/// A title and label/value rows.
class InfoCard extends StatelessWidget {
  const InfoCard({super.key, this.title, required this.rows, this.trailing});

  final String? title;
  final List<InfoRow> rows;
  final Widget? trailing;

  @override
  Widget build(BuildContext context) => Card(
    child: Padding(
      padding: const EdgeInsets.all(Space.m),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          if (title != null)
            Row(
              children: [
                Expanded(
                  child: Text(
                    title!,
                    style: const TextStyle(
                      fontSize: 15,
                      fontWeight: FontWeight.w700,
                    ),
                  ),
                ),
                ?trailing,
              ],
            ),
          for (final row in rows)
            InkWell(
              onTap: row.onTap,
              child: ConstrainedBox(
                constraints: BoxConstraints(
                  minHeight: row.onTap == null ? 28 : Sizes.touch,
                ),
                child: Row(
                  children: [
                    Expanded(
                      flex: 2,
                      child: Text(
                        row.label,
                        style: const TextStyle(color: AppColors.ink2),
                      ),
                    ),
                    const SizedBox(width: Space.s),
                    Expanded(
                      flex: 3,
                      child: Text(
                        row.value,
                        textAlign: TextAlign.end,
                        style: TextStyle(
                          fontWeight: FontWeight.w600,
                          color: row.onTap == null ? null : AppColors.green,
                        ),
                      ),
                    ),
                    if (row.onTap != null)
                      const Icon(Icons.chevron_right, color: AppColors.green),
                  ],
                ),
              ),
            ),
        ],
      ),
    ),
  );
}
