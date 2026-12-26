import 'package:material_ui/material_ui.dart';

import '../theme/app_colors.dart';
import '../util/bn_digits.dart';

/// The dashes at the top of a wizard: `current` counts from 1.
class ProgressDashes extends StatelessWidget {
  const ProgressDashes({super.key, required this.total, required this.current});

  final int total;
  final int current;

  @override
  Widget build(BuildContext context) => Semantics(
    container: true, // its own words, not the value of a field beside it
    value: localDigits(
      '$current / $total',
      Localizations.localeOf(context).languageCode,
    ),
    child: Row(
      children: [
        for (var i = 1; i <= total; i++)
          Expanded(
            child: Container(
              height: 5,
              margin: const EdgeInsets.symmetric(horizontal: 2),
              decoration: BoxDecoration(
                color: i < current
                    ? AppColors.green
                    : i == current
                    ? AppColors.gold
                    : AppColors.line,
                borderRadius: BorderRadius.circular(3),
              ),
            ),
          ),
      ],
    ),
  );
}
