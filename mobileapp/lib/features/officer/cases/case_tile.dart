import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../../core/models/officer.dart';
import '../../../core/theme/app_colors.dart';
import '../../../core/theme/spacing.dart';
import '../../../core/util/bn_digits.dart';
import '../../../core/widgets/status_chip.dart';

/// A case in a list; a tap opens it.
class CaseTile extends StatelessWidget {
  const CaseTile({super.key, required this.row});

  final CaseRow row;

  @override
  Widget build(BuildContext context) {
    final lang = Localizations.localeOf(context).languageCode;
    return InkWell(
      onTap: () => context.push('/o/cases/${row.id}'),
      child: Padding(
        padding: const EdgeInsets.symmetric(
          horizontal: Space.m,
          vertical: Space.s,
        ),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              row.subject(lang).isEmpty ? row.caseNumber : row.subject(lang),
              style: const TextStyle(fontWeight: FontWeight.w700),
            ),
            Text(row.offence(lang)),
            Text(
              '${row.caseNumber} · ${formatDateTime(row.filedAt, lang)}',
              style: const TextStyle(fontSize: 12, color: AppColors.ink2),
            ),
            const SizedBox(height: Space.xs),
            Wrap(
              spacing: Space.s,
              runSpacing: Space.xs,
              crossAxisAlignment: WrapCrossAlignment.center,
              children: [
                Text(
                  formatMoney(row.amount, lang),
                  style: const TextStyle(fontWeight: FontWeight.w700),
                ),
                if (row.payment != null)
                  StatusChip(
                    label: row.payment!.label(lang),
                    colour: row.payment!.colour,
                  ),
              ],
            ),
          ],
        ),
      ),
    );
  }
}
