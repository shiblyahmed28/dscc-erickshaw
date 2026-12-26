import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../../core/theme/spacing.dart';
import '../../../core/widgets/buttons.dart';
import '../../../core/widgets/empty_state.dart';
import '../../../core/widgets/load_error.dart';
import '../../../core/widgets/loading_view.dart';
import '../../../l10n/app_localizations.dart';
import 'case_list_controller.dart';
import 'case_tile.dart';

/// The cases this officer filed, by period.
class CasesScreen extends ConsumerWidget {
  const CasesScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l = AppLocalizations.of(context);
    final list = ref.watch(caseListProvider);
    final controller = ref.read(caseListProvider.notifier);
    return Scaffold(
      appBar: AppBar(title: Text(l.navCases)),
      body: RefreshIndicator(
        onRefresh: controller.reload,
        child: ListView(
          padding: const EdgeInsets.all(Space.m),
          physics: const AlwaysScrollableScrollPhysics(),
          children: [
            Wrap(
              spacing: Space.s,
              children: [
                for (final period in CasePeriod.values)
                  ChoiceChip(
                    label: Text(switch (period) {
                      CasePeriod.today => l.periodToday,
                      CasePeriod.week => l.periodWeek,
                      CasePeriod.month => l.periodMonth,
                      CasePeriod.all => l.periodAll,
                    }),
                    selected: list.period == period,
                    onSelected: (_) => controller.setPeriod(period),
                  ),
              ],
            ),
            const SizedBox(height: Space.s),
            for (final row in list.rows)
              Padding(
                padding: const EdgeInsets.only(bottom: Space.s),
                child: Card(
                  clipBehavior: Clip.antiAlias,
                  child: CaseTile(row: row),
                ),
              ),
            const SizedBox(height: Space.s),
            if (list.loading)
              const LoadingView()
            else if (list.error != null)
              LoadError(
                error: list.error,
                onRetry: list.rows.isEmpty
                    ? controller.reload
                    : controller.more,
              )
            else if (list.rows.isEmpty)
              EmptyState(message: l.noCases, icon: Icons.gavel)
            else if (list.hasMore)
              OutlineButton(
                label: l.showMore,
                icon: Icons.expand_more,
                onPressed: controller.more,
              ),
          ],
        ),
      ),
    );
  }
}
