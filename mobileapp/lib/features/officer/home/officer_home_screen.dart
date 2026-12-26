import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../../core/models/me.dart';
import '../../../core/models/officer.dart';
import '../../../core/theme/app_colors.dart';
import '../../../core/theme/spacing.dart';
import '../../../core/util/bn_digits.dart';
import '../../../core/widgets/empty_state.dart';
import '../../../core/widgets/load_error.dart';
import '../../../core/widgets/loading_view.dart';
import '../../../l10n/app_localizations.dart';
import '../../auth/auth_controller.dart';
import '../cases/case_tile.dart';
import '../scan/recent_scans.dart';
import 'dashboard_repository.dart';

/// Mockup 12: who is signed in, the big scan button, today's numbers, the
/// recent scans (kept on the phone) and the recent cases (from the server).
class OfficerHomeScreen extends ConsumerWidget {
  const OfficerHomeScreen({super.key});

  static const _shown = 3;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l = AppLocalizations.of(context);
    final lang = Localizations.localeOf(context).languageCode;
    final me = ref.watch(meProvider);
    final colour = me?.organisationKind == 'POLICE'
        ? AppColors.blue
        : AppColors.green;
    return Scaffold(
      appBar: AppBar(
        title: Text(l.navHome),
        // the header colour says which organisation (UI_GUIDE)
        backgroundColor: colour,
      ),
      body: me == null
          ? EmptyState(message: l.sessionEnded, icon: Icons.home_outlined)
          : RefreshIndicator(
              onRefresh: () =>
                  refreshOrSay(context, ref.refresh(dashboardProvider.future)),
              child: ListView(
                padding: const EdgeInsets.all(Space.m),
                physics: const AlwaysScrollableScrollPhysics(),
                children: [
                  _Who(me: me, colour: colour),
                  if (me.flags.canScan) ...[
                    const SizedBox(height: Space.m),
                    FilledButton.icon(
                      style: FilledButton.styleFrom(
                        backgroundColor: AppColors.gold,
                        foregroundColor: AppColors.goldInk,
                        minimumSize: const Size.fromHeight(72),
                      ),
                      onPressed: () => context.go('/o/scan'),
                      icon: const Icon(Icons.qr_code_scanner, size: 30),
                      label: Text(l.scanQr),
                    ),
                  ],
                  const SizedBox(height: Space.m),
                  ..._today(ref, l, lang),
                  ..._scans(context, ref, l, lang),
                ],
              ),
            ),
    );
  }

  List<Widget> _today(WidgetRef ref, AppLocalizations l, String lang) {
    final day = ref.watch(dashboardProvider);
    final loaded = day.value;
    if (loaded == null) {
      return [
        if (day.hasError && !day.isLoading)
          LoadError(
            error: day.error,
            onRetry: () => ref.invalidate(dashboardProvider),
          )
        else
          const LoadingView(),
      ];
    }
    return [
      _Numbers(day: loaded),
      if (loaded.recentCases.isNotEmpty) ...[
        const SizedBox(height: Space.m),
        _ListCard(
          title: l.recentCases,
          children: [for (final c in loaded.recentCases) CaseTile(row: c)],
        ),
      ],
    ];
  }

  List<Widget> _scans(
    BuildContext context,
    WidgetRef ref,
    AppLocalizations l,
    String lang,
  ) {
    final scans = ref.watch(recentScansProvider).take(_shown);
    if (scans.isEmpty) return const [];
    return [
      const SizedBox(height: Space.m),
      _ListCard(
        title: l.recentScans,
        children: [
          for (final s in scans)
            ListTile(
              title: Text(lang == 'bn' ? s.titleBn : s.titleEn),
              subtitle: Text(formatDateTime(s.at.toIso8601String(), lang)),
              trailing: const Icon(Icons.chevron_right),
              onTap: () => context.push('/o/profile/${s.type.name}/${s.id}'),
            ),
        ],
      ),
    ];
  }
}

class _Who extends StatelessWidget {
  const _Who({required this.me, required this.colour});

  final Me me;
  final Color colour;

  @override
  Widget build(BuildContext context) {
    final lang = Localizations.localeOf(context).languageCode;
    final name = me.name(lang);
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(Space.m),
        child: Row(
          children: [
            CircleAvatar(
              backgroundColor: colour,
              foregroundColor: Colors.white,
              child: Text(name.characters.take(1).toString()),
            ),
            const SizedBox(width: Space.m),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    name,
                    style: const TextStyle(
                      fontSize: 15,
                      fontWeight: FontWeight.w700,
                    ),
                  ),
                  if (me.designation(lang).isNotEmpty)
                    Text(me.designation(lang)),
                  Text(
                    me.organisation(lang),
                    style: TextStyle(
                      color: colour,
                      fontWeight: FontWeight.w600,
                    ),
                  ),
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _Numbers extends StatelessWidget {
  const _Numbers({required this.day});

  final OfficerDay day;

  @override
  Widget build(BuildContext context) {
    final l = AppLocalizations.of(context);
    final lang = Localizations.localeOf(context).languageCode;
    Widget number(String value, String label) => Expanded(
      child: Card(
        child: Padding(
          padding: const EdgeInsets.symmetric(
            horizontal: Space.xs,
            vertical: Space.m,
          ),
          child: Column(
            children: [
              FittedBox(
                child: Text(
                  value,
                  style: const TextStyle(
                    fontSize: 20,
                    fontWeight: FontWeight.w700,
                  ),
                ),
              ),
              Text(
                label,
                textAlign: TextAlign.center,
                style: const TextStyle(fontSize: 12, color: AppColors.ink2),
              ),
            ],
          ),
        ),
      ),
    );
    return IntrinsicHeight(
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        spacing: Space.s,
        children: [
          number(formatNumber(day.scans, lang), l.scansToday),
          number(formatNumber(day.cases, lang), l.casesToday),
          number(formatMoney(day.fines, lang), l.finesToday),
        ],
      ),
    );
  }
}

class _ListCard extends StatelessWidget {
  const _ListCard({required this.title, required this.children});

  final String title;
  final List<Widget> children;

  @override
  Widget build(BuildContext context) => Card(
    clipBehavior: Clip.antiAlias,
    child: Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Padding(
          padding: const EdgeInsets.fromLTRB(Space.m, Space.m, Space.m, 0),
          child: Text(
            title,
            style: const TextStyle(fontSize: 15, fontWeight: FontWeight.w700),
          ),
        ),
        ...children,
      ],
    ),
  );
}
