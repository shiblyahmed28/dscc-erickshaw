import 'package:flutter/services.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../../core/models/case_preview.dart';
import '../../../core/theme/app_colors.dart';
import '../../../core/theme/spacing.dart';
import '../../../core/util/bn_digits.dart';
import '../../../core/widgets/buttons.dart';
import '../../../l10n/app_localizations.dart';

/// The case numbers: what the officer tells the driver or writes down.
class CaseSuccessScreen extends StatelessWidget {
  const CaseSuccessScreen({super.key, required this.result});

  final CaseResult result;

  @override
  Widget build(BuildContext context) {
    final l = AppLocalizations.of(context);
    final lang = Localizations.localeOf(context).languageCode;
    return Scaffold(
      appBar: AppBar(title: Text(l.caseFiled)),
      body: SafeArea(
        child: ListView(
          padding: const EdgeInsets.all(Space.l),
          children: [
            const Icon(Icons.check_circle, color: AppColors.green, size: 72),
            const SizedBox(height: Space.s),
            Text(
              l.caseFiled,
              textAlign: TextAlign.center,
              style: const TextStyle(fontSize: 18, fontWeight: FontWeight.w700),
            ),
            const SizedBox(height: Space.m),
            for (final line in result.cases)
              Card(
                child: ListTile(
                  title: Text(
                    line.caseNumber,
                    style: const TextStyle(fontWeight: FontWeight.w700),
                  ),
                  subtitle: Text(
                    '${line.title(lang)}\n${formatMoney(line.amount, lang)}',
                  ),
                  isThreeLine: true,
                  trailing: IconButton(
                    tooltip: l.copy,
                    icon: const Icon(Icons.copy),
                    onPressed: () async {
                      await Clipboard.setData(
                        ClipboardData(text: line.caseNumber),
                      );
                      if (!context.mounted) return;
                      ScaffoldMessenger.of(context)
                          .showSnackBar(SnackBar(content: Text(l.copied)));
                    },
                  ),
                ),
              ),
            Text(
              l.caseTotal(formatMoney(result.total, lang)),
              textAlign: TextAlign.end,
              style: const TextStyle(fontWeight: FontWeight.w700),
            ),
            const SizedBox(height: Space.l),
            PrimaryButton(
              label: l.backToProfile,
              onPressed: () => context.pop(),
            ),
            const SizedBox(height: Space.s),
            OutlineButton(
              label: l.scanMore,
              icon: Icons.qr_code_scanner,
              onPressed: () => context.go('/o/scan'),
            ),
          ],
        ),
      ),
    );
  }
}
