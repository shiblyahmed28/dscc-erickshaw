import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/api/api_client.dart';
import '../../core/config/preferences.dart';
import '../../core/util/bn_digits.dart';
import '../../core/widgets/info_card.dart';
import '../../l10n/app_localizations.dart';

/// What this app is: its name, version and build number.
class AboutCard extends ConsumerWidget {
  const AboutCard({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l = AppLocalizations.of(context);
    final lang = ref.watch(localeProvider).languageCode;
    return InfoCard(
      title: l.about,
      rows: [
        InfoRow(l.appLabel, l.appName),
        InfoRow(
          l.appVersionLabel,
          localDigits('$appVersion ($appBuild)', lang),
        ),
      ],
    );
  }
}
