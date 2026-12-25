import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../../core/models/mine.dart';
import '../../../core/router/citizen_links.dart';
import '../../../core/theme/app_colors.dart';
import '../../../core/theme/spacing.dart';
import '../../../l10n/app_localizations.dart';

/// The services that have their page in the citizen portal.
class ServicesCard extends ConsumerWidget {
  const ServicesCard(this.services, {super.key});

  final List<PortalService> services;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l = AppLocalizations.of(context);
    final lang = Localizations.localeOf(context).languageCode;
    return Card(
      clipBehavior: Clip.antiAlias,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Padding(
            padding: const EdgeInsets.fromLTRB(Space.m, Space.m, Space.m, 0),
            child: Text(
              l.otherServices,
              style: const TextStyle(fontSize: 15, fontWeight: FontWeight.w700),
            ),
          ),
          Padding(
            padding: const EdgeInsets.symmetric(horizontal: Space.m),
            child: Text(
              l.opensOnWeb,
              style: const TextStyle(color: AppColors.ink2),
            ),
          ),
          for (final service in services)
            ListTile(
              title: Text(service.name.of(lang)),
              trailing: const Icon(Icons.open_in_new, size: 18),
              onTap: () => openPortalPage(context, ref, service.target),
            ),
        ],
      ),
    );
  }
}
