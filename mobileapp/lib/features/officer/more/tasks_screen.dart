import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../../core/models/officer.dart';
import '../../../core/theme/app_colors.dart';
import '../../../core/theme/spacing.dart';
import '../../../core/util/bn_digits.dart';
import '../../../core/util/open_url.dart';
import '../../../core/widgets/empty_state.dart';
import '../../../core/widgets/load_error.dart';
import '../../../core/widgets/loading_view.dart';
import '../../../l10n/app_localizations.dart';
import 'tasks_repository.dart';

/// The officer's open tasks. A task is done in the web portal, so a tap
/// opens its page there.
class TasksScreen extends ConsumerWidget {
  const TasksScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l = AppLocalizations.of(context);
    final tasks = ref.watch(tasksProvider);
    final loaded = tasks.value;
    return Scaffold(
      appBar: AppBar(title: Text(l.tasks)),
      body: SafeArea(
        child: RefreshIndicator(
          onRefresh: () =>
              refreshOrSay(context, ref.refresh(tasksProvider.future)),
          child: ListView(
            padding: const EdgeInsets.all(Space.m),
            physics: const AlwaysScrollableScrollPhysics(),
            children: [
              if (loaded == null)
                if (tasks.hasError && !tasks.isLoading)
                  LoadError(
                    error: tasks.error,
                    onRetry: () => ref.invalidate(tasksProvider),
                  )
                else
                  const LoadingView()
              else if (loaded.isEmpty)
                EmptyState(message: l.noTasks, icon: Icons.task_alt)
              else ...[
                Text(
                  l.tasksHint,
                  style: const TextStyle(color: AppColors.ink2),
                ),
                const SizedBox(height: Space.s),
                for (final task in loaded)
                  Padding(
                    padding: const EdgeInsets.only(bottom: Space.s),
                    child: _TaskCard(task: task),
                  ),
              ],
            ],
          ),
        ),
      ),
    );
  }
}

class _TaskCard extends ConsumerWidget {
  const _TaskCard({required this.task});

  final OfficerTask task;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l = AppLocalizations.of(context);
    final lang = Localizations.localeOf(context).languageCode;
    final due = task.dueOn;
    return Card(
      clipBehavior: Clip.antiAlias,
      child: ListTile(
        title: Text(task.title(lang)),
        subtitle: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(task.applicationNo),
            if (due != null)
              Text(
                l.taskDue(formatDate(due, lang)),
                style: TextStyle(
                  color: task.overdue ? AppColors.red : null,
                  fontWeight: task.overdue ? FontWeight.w700 : null,
                ),
              ),
            Text(task.mine ? l.taskMine : l.taskUnclaimed),
          ],
        ),
        trailing: const Icon(Icons.open_in_new),
        onTap: () async {
          if (await ref.read(openUrlProvider)(task.webUrl)) return;
          if (!context.mounted) return;
          ScaffoldMessenger.of(context)
              .showSnackBar(SnackBar(content: Text(l.cannotOpenPage)));
        },
      ),
    );
  }
}
