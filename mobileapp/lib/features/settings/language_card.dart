import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/config/preferences.dart';
import '../../core/theme/spacing.dart';
import '../../l10n/app_localizations.dart';

/// Bangla or English.
class LanguageCard extends ConsumerWidget {
  const LanguageCard({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l = AppLocalizations.of(context);
    final lang = ref.watch(localeProvider).languageCode;
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(Space.m),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Text(
              l.language,
              style: const TextStyle(fontWeight: FontWeight.w700),
            ),
            const SizedBox(height: Space.s),
            SegmentedButton<String>(
              segments: [
                ButtonSegment(value: 'bn', label: Text(l.languageBangla)),
                ButtonSegment(value: 'en', label: Text(l.languageEnglish)),
              ],
              selected: {lang},
              onSelectionChanged: (v) =>
                  ref.read(localeProvider.notifier).set(v.first),
            ),
          ],
        ),
      ),
    );
  }
}
