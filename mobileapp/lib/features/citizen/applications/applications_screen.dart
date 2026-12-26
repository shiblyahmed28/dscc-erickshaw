import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../../core/models/application.dart';
import '../../../core/router/citizen_links.dart';
import '../../../core/theme/app_colors.dart';
import '../../../core/theme/spacing.dart';
import '../../../core/widgets/empty_state.dart';
import '../../../core/widgets/load_error.dart';
import '../../../core/widgets/loading_view.dart';
import '../../../core/widgets/status_chip.dart';
import '../../../l10n/app_localizations.dart';
import 'applications_repository.dart';

enum _Show { running, finished, all }

/// Every application of the citizen with its status and next step.
class ApplicationsScreen extends ConsumerStatefulWidget {
  const ApplicationsScreen({super.key});

  @override
  ConsumerState<ApplicationsScreen> createState() => _ApplicationsScreenState();
}

class _ApplicationsScreenState extends ConsumerState<ApplicationsScreen> {
  _Show _show = _Show.running;

  @override
  Widget build(BuildContext context) {
    final l = AppLocalizations.of(context);
    final list = ref.watch(myApplicationsProvider);
    final rows = list.value
        ?.where(
          (row) => switch (_show) {
            _Show.running => !row.finished,
            _Show.finished => row.finished,
            _Show.all => true,
          },
        )
        .toList();
    return Scaffold(
      appBar: AppBar(title: Text(l.navApplications)),
      body: RefreshIndicator(
        onRefresh: () =>
            refreshOrSay(context, ref.refresh(myApplicationsProvider.future)),
        child: ListView(
          padding: const EdgeInsets.all(Space.m),
          physics: const AlwaysScrollableScrollPhysics(),
          children: [
            Wrap(
              spacing: Space.s,
              children: [
                for (final show in _Show.values)
                  ChoiceChip(
                    label: Text(switch (show) {
                      _Show.running => l.applicationsRunning,
                      _Show.finished => l.applicationsFinished,
                      _Show.all => l.applicationsAll,
                    }),
                    selected: _show == show,
                    onSelected: (_) => setState(() => _show = show),
                  ),
              ],
            ),
            const SizedBox(height: Space.s),
            if (rows == null)
              if (list.hasError && !list.isLoading)
                LoadError(
                  error: list.error,
                  onRetry: () => ref.invalidate(myApplicationsProvider),
                )
              else
                const LoadingView()
            else if (rows.isEmpty)
              EmptyState(
                message: l.noApplications,
                icon: Icons.description_outlined,
              )
            else
              for (final row in rows)
                Padding(
                  padding: const EdgeInsets.only(bottom: Space.s),
                  child: _Tile(row: row),
                ),
          ],
        ),
      ),
    );
  }
}

class _Tile extends ConsumerWidget {
  const _Tile({required this.row});

  final MyApplication row;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l = AppLocalizations.of(context);
    final lang = Localizations.localeOf(context).languageCode;
    final next = row.next.text(lang);
    return Card(
      clipBehavior: Clip.antiAlias,
      child: InkWell(
        onTap: () => openCitizenTarget(context, ref, row.target),
        child: Padding(
          padding: const EdgeInsets.all(Space.m),
          child: Row(
            children: [
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  spacing: Space.xs,
                  children: [
                    Text(
                      row.service.of(lang),
                      style: const TextStyle(fontWeight: FontWeight.w700),
                    ),
                    Text(
                      [
                        if (row.applicationNo.isEmpty)
                          l.applicationNoNumber
                        else
                          row.applicationNo,
                        if (row.subject.isNotEmpty) row.subject,
                      ].join(' · '),
                      style: const TextStyle(
                        fontSize: 12,
                        color: AppColors.ink2,
                      ),
                    ),
                    StatusChip(label: row.status.of(lang), colour: row.colour),
                    if (next.isNotEmpty) Text(next),
                  ],
                ),
              ),
              const Icon(Icons.chevron_right),
            ],
          ),
        ),
      ),
    );
  }
}
