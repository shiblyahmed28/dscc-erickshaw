import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../../core/api/api_error.dart';
import '../../../core/models/profile.dart';
import '../../../core/models/scan_result.dart';
import '../../../core/models/server_status.dart';
import '../../../core/theme/app_colors.dart';
import '../../../core/theme/spacing.dart';
import '../../../core/widgets/alert_banner.dart';
import '../../../core/widgets/load_error.dart';
import '../../../core/widgets/auth_image.dart';
import '../../../core/widgets/buttons.dart';
import '../../../core/widgets/error_state.dart';
import '../../../core/widgets/info_card.dart';
import '../../../core/widgets/loading_view.dart';
import '../../../core/widgets/status_chip.dart';
import '../../../l10n/app_localizations.dart';
import 'profile_repository.dart';

/// A vehicle, person or licence (mockup 14): the warnings first, then the
/// sections the server sends. Only the title differs by type.
class ProfileScreen extends ConsumerWidget {
  const ProfileScreen({
    super.key,
    required this.type,
    required this.id,
    this.summary,
  });

  final ProfileType type;
  final String id;

  /// What the scan already told us, shown while the rest loads.
  final ScanSummary? summary;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l = AppLocalizations.of(context);
    final lang = Localizations.localeOf(context).languageCode;
    final key = (type, id);
    final profile = ref.watch(profileProvider(key));
    final loaded = profile.value;
    // after a case is filed the new warning stands at the top: show it
    ref.listen(profileProvider(key), (before, now) {
      final scroll = PrimaryScrollController.maybeOf(context);
      if (before?.value == null || now.isLoading || !now.hasValue) return;
      if (scroll != null && scroll.hasClients) scroll.jumpTo(0);
    });
    return Scaffold(
      appBar: AppBar(
        title: Text(switch (type) {
          ProfileType.vehicle => l.profileVehicle,
          ProfileType.person => l.profilePerson,
          ProfileType.licence => l.profileLicence,
        }),
      ),
      body: SafeArea(
        child: RefreshIndicator(
          onRefresh: () =>
              refreshOrSay(context, ref.refresh(profileProvider(key).future)),
          child: ListView(
            padding: const EdgeInsets.all(Space.m),
            physics: const AlwaysScrollableScrollPhysics(),
            children: [
              if (loaded != null)
                ..._body(context, loaded, lang)
              else ...[
                if (summary != null)
                  _Header(
                    title: summary!.title(lang),
                    subtitle: summary!.subtitle(lang),
                    status: summary!.status,
                  ),
                const SizedBox(height: Space.l),
                if (profile.hasError && !profile.isLoading)
                  ErrorState(
                    message: profile.error is ApiError
                        ? (profile.error! as ApiError).text(l, lang)
                        : l.errorServer,
                    onRetry: () => ref.invalidate(profileProvider(key)),
                  )
                else
                  const LoadingView(),
              ],
            ],
          ),
        ),
      ),
      bottomNavigationBar: loaded == null || !loaded.canFileCase
          ? null
          : SafeArea(
              child: Padding(
                padding: const EdgeInsets.all(Space.m),
                child: FilledButton.icon(
                  style: FilledButton.styleFrom(
                    backgroundColor: AppColors.red,
                    foregroundColor: Colors.white,
                    minimumSize: const Size.fromHeight(Sizes.touch),
                  ),
                  onPressed: () =>
                      context.push('/o/profile/${type.name}/$id/case'),
                  icon: const Icon(Icons.gavel),
                  label: Text(l.fileCase),
                ),
              ),
            ),
    );
  }

  List<Widget> _body(BuildContext context, Profile p, String lang) => [
    _Header(
      title: p.title(lang),
      subtitle: p.subtitle(lang),
      status: p.status,
      photo: p.photoFileId == null
          ? null
          : AuthImage(path: 'mobile/files/${p.photoFileId}/', size: 72),
    ),
    for (final alert in p.alerts) ...[
      const SizedBox(height: Space.s),
      AlertBanner(
        message: alert.text(lang),
        tone: alert.level == 'red' ? AlertTone.danger : AlertTone.warning,
      ),
    ],
    if (p.canCheckTags) ...[
      const SizedBox(height: Space.s),
      OutlineButton(
        label: AppLocalizations.of(context).tagCheck,
        icon: Icons.nfc,
        onPressed: () => context.push('/o/profile/vehicle/$id/tags'),
      ),
    ],
    for (final section in p.sections) ...[
      const SizedBox(height: Space.s),
      InfoCard(
        title: section.title(lang),
        rows: [
          for (final row in section.rows)
            InfoRow(
              row.label(lang),
              row.value(lang),
              onTap: row.link == null
                  ? null
                  : () => context.push(row.link!.route),
            ),
        ],
      ),
    ],
  ];
}

class _Header extends StatelessWidget {
  const _Header({
    required this.title,
    required this.subtitle,
    this.status,
    this.photo,
  });

  final String title;
  final String subtitle;
  final ServerStatus? status;
  final Widget? photo;

  @override
  Widget build(BuildContext context) {
    final lang = Localizations.localeOf(context).languageCode;
    // the photo sits beside the text, so the warnings below stay on screen
    final align = photo == null
        ? CrossAxisAlignment.center
        : CrossAxisAlignment.start;
    final textAlign = photo == null ? TextAlign.center : TextAlign.start;
    final text = Column(
      crossAxisAlignment: align,
      children: [
        Text(
          title,
          textAlign: textAlign,
          style: const TextStyle(fontSize: 18, fontWeight: FontWeight.w700),
        ),
        if (subtitle.isNotEmpty) Text(subtitle, textAlign: textAlign),
        if (status != null) ...[
          const SizedBox(height: Space.xs),
          StatusChip(label: status!.label(lang), colour: status!.colour),
        ],
      ],
    );
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(Space.m),
        child: photo == null
            ? SizedBox(width: double.infinity, child: text)
            : Row(
                children: [
                  photo!,
                  const SizedBox(width: Space.m),
                  Expanded(child: text),
                ],
              ),
      ),
    );
  }
}
