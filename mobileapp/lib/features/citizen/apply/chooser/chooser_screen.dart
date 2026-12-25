import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../../../core/router/citizen_links.dart';
import '../../../../core/theme/app_colors.dart';
import '../../../../core/theme/spacing.dart';
import '../../../../l10n/app_localizations.dart';

/// Mockup 8: what the citizen wants to apply for.
class ChooserScreen extends ConsumerWidget {
  const ChooserScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l = AppLocalizations.of(context);
    // a manufacturer applies in the citizen portal
    Widget tile(
      String label,
      IconData icon,
      Color ink,
      Color soft,
      String to,
    ) => _Tile(
      label: label,
      icon: icon,
      ink: ink,
      soft: soft,
      onTap: () => to == _portalServices
          ? openPortalPage(context, ref, to)
          : context.push(to),
    );
    final tiles = [
      tile(
        l.serviceErickshaw,
        Icons.electric_rickshaw,
        AppColors.green,
        AppColors.greenSoft,
        '/c/apply/new',
      ),
      tile(
        l.serviceDriving,
        Icons.badge_outlined,
        AppColors.blue,
        AppColors.blueSoft,
        '/c/licences/driving',
      ),
      tile(
        l.serviceGarage,
        Icons.garage_outlined,
        AppColors.plum,
        AppColors.plumSoft,
        '/c/licences/garage',
      ),
      tile(
        l.serviceMaker,
        Icons.factory_outlined,
        AppColors.brown,
        AppColors.brownSoft,
        _portalServices,
      ),
    ];
    return Scaffold(
      appBar: AppBar(title: Text(l.newApplication)),
      body: SafeArea(
        child: SingleChildScrollView(
          padding: const EdgeInsets.all(Space.m),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Text(
                l.applyQuestion,
                style: const TextStyle(
                  fontSize: 18,
                  fontWeight: FontWeight.w700,
                ),
              ),
              const SizedBox(height: Space.m),
              for (var i = 0; i < tiles.length; i += 2)
                Padding(
                  padding: const EdgeInsets.only(bottom: Space.s),
                  child: IntrinsicHeight(
                    child: Row(
                      crossAxisAlignment: CrossAxisAlignment.stretch,
                      spacing: Space.s,
                      children: [
                        Expanded(child: tiles[i]),
                        Expanded(child: tiles[i + 1]),
                      ],
                    ),
                  ),
                ),
              Card(
                clipBehavior: Clip.antiAlias,
                child: ListTile(
                  leading: const Icon(Icons.description_outlined),
                  title: Text(l.serviceAfter),
                  subtitle: Text(l.serviceAfterHint),
                  trailing: const Icon(Icons.chevron_right),
                  onTap: () => openCitizenTarget(context, ref, '/vehicles'),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

/// The portal's own page of services.
const _portalServices = '/apply';

class _Tile extends StatelessWidget {
  const _Tile({
    required this.label,
    required this.icon,
    required this.ink,
    required this.soft,
    required this.onTap,
  });

  final String label;
  final IconData icon;
  final Color ink;
  final Color soft;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) => Card(
    clipBehavior: Clip.antiAlias,
    child: InkWell(
      onTap: onTap,
      child: Padding(
        padding: const EdgeInsets.all(Space.l),
        child: Column(
          spacing: Space.s,
          children: [
            CircleAvatar(
              radius: 26,
              backgroundColor: soft,
              foregroundColor: ink,
              child: Icon(icon, size: 28),
            ),
            Text(
              label,
              textAlign: TextAlign.center,
              style: const TextStyle(fontWeight: FontWeight.w700),
            ),
          ],
        ),
      ),
    ),
  );
}
