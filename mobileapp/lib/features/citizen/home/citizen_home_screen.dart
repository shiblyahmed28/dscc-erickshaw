import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../../core/models/next_action.dart';
import '../../../core/router/citizen_links.dart';
import '../../../core/theme/app_colors.dart';
import '../../../core/theme/spacing.dart';
import '../../../core/util/bn_digits.dart';
import '../../../core/util/open_url.dart';
import '../../../core/widgets/buttons.dart';
import '../../../core/widgets/load_error.dart';
import '../../../core/widgets/loading_view.dart';
import '../../../core/widgets/progress_dashes.dart';
import '../../../core/widgets/todo_card.dart';
import '../../../l10n/app_localizations.dart';
import '../../auth/auth_controller.dart';
import '../next_action_words.dart';
import 'home_repository.dart';

/// Mockup 4: what the citizen must do now, the applications under way, a new
/// application and the hotline. Every word and button comes from the server.
class CitizenHomeScreen extends ConsumerWidget {
  const CitizenHomeScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l = AppLocalizations.of(context);
    final lang = Localizations.localeOf(context).languageCode;
    final name = ref.watch(meProvider)?.name(lang) ?? '';
    final home = ref.watch(citizenHomeProvider);
    final loaded = home.value;
    return Scaffold(
      appBar: AppBar(
        title: Text(name.isEmpty ? l.navHome : l.greeting(name)),
        actions: [_Bell(unread: loaded?.unread ?? 0)],
      ),
      body: RefreshIndicator(
        onRefresh: () =>
            refreshOrSay(context, ref.refresh(citizenHomeProvider.future)),
        child: ListView(
          padding: const EdgeInsets.all(Space.m),
          physics: const AlwaysScrollableScrollPhysics(),
          children: [
            if (loaded == null)
              if (home.hasError && !home.isLoading)
                LoadError(
                  error: home.error,
                  onRetry: () => ref.invalidate(citizenHomeProvider),
                )
              else
                const LoadingView()
            else
              Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                spacing: Space.m,
                children: _content(context, ref, l, lang, loaded),
              ),
          ],
        ),
      ),
    );
  }

  List<Widget> _content(
    BuildContext context,
    WidgetRef ref,
    AppLocalizations l,
    String lang,
    CitizenHome home,
  ) => [
    if (!home.profileComplete)
      TodoCard(
        title: l.completeProfile,
        items: [
          TodoItem(
            title: l.completeProfileHint,
            actionLabel: l.completeProfile,
            onTap: () => openPortalPage(context, ref, '/profile'),
          ),
        ],
      ),
    if (home.todo.isNotEmpty)
      TodoCard(
        title: l.todoTitle(localDigits('${home.todo.length}', lang)),
        items: [
          for (final action in home.todo)
            TodoItem(
              title: action.title(lang),
              subtitle: nextActionDetails(action, l, lang),
              actionLabel: action.button?.label(lang),
              onTap: action.button == null
                  ? null
                  : () =>
                        openCitizenTarget(context, ref, action.button!.target),
            ),
        ],
      )
    else if (home.profileComplete)
      Card(
        child: ListTile(
          leading: const Icon(Icons.task_alt, color: AppColors.green),
          title: Text(l.todoEmpty),
        ),
      ),
    if (home.current.isNotEmpty)
      Card(
        clipBehavior: Clip.antiAlias,
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Padding(
              padding: const EdgeInsets.fromLTRB(Space.m, Space.m, Space.m, 0),
              child: Text(
                l.currentApplications,
                style: const TextStyle(
                  fontSize: 15,
                  fontWeight: FontWeight.w700,
                ),
              ),
            ),
            for (final app in home.current) _CurrentTile(app: app),
          ],
        ),
      ),
    GoldButton(
      label: l.newApplication,
      icon: Icons.add,
      onPressed: () => openCitizenTarget(context, ref, '/apply'),
    ),
    if (home.hotline.isNotEmpty)
      Card(
        clipBehavior: Clip.antiAlias,
        child: ListTile(
          leading: const Icon(Icons.phone, color: AppColors.green),
          title: Text(l.needHelp),
          subtitle: Text(localDigits(home.hotline, lang)),
          onTap: () => ref.read(dialProvider)(home.hotline),
        ),
      ),
  ];
}

class _Bell extends StatelessWidget {
  const _Bell({required this.unread});

  final int unread;

  @override
  Widget build(BuildContext context) {
    final l = AppLocalizations.of(context);
    final lang = Localizations.localeOf(context).languageCode;
    final count = localDigits(unread > 99 ? '99+' : '$unread', lang);
    return IconButton(
      tooltip: unread > 0 ? l.notificationsUnread(count) : l.notifications,
      icon: Badge(
        isLabelVisible: unread > 0,
        label: ExcludeSemantics(child: Text(count)),
        child: const Icon(Icons.notifications_outlined),
      ),
      onPressed: () => context.push('/c/notifications'),
    );
  }
}

class _CurrentTile extends ConsumerWidget {
  const _CurrentTile({required this.app});

  final CurrentApplication app;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l = AppLocalizations.of(context);
    final lang = Localizations.localeOf(context).languageCode;
    return InkWell(
      onTap: () => openCitizenTarget(context, ref, app.target),
      child: Padding(
        padding: const EdgeInsets.all(Space.m),
        child: Row(
          children: [
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  Text(
                    app.service(lang),
                    style: const TextStyle(fontWeight: FontWeight.w600),
                  ),
                  Text(
                    [
                      if (app.applicationNo.isNotEmpty) app.applicationNo,
                      app.title(lang),
                      if (app.steps > 0)
                        l.stepOf(
                          localDigits('${app.step}', lang),
                          localDigits('${app.steps}', lang),
                        ),
                    ].join(' · '),
                    style: const TextStyle(fontSize: 12, color: AppColors.ink2),
                  ),
                  if (app.steps > 0) ...[
                    const SizedBox(height: Space.s),
                    ProgressDashes(total: app.steps, current: app.step),
                  ],
                ],
              ),
            ),
            const Icon(Icons.chevron_right),
          ],
        ),
      ),
    );
  }
}
