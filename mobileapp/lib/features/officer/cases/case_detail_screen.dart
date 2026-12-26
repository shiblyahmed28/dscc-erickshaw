import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../../core/theme/spacing.dart';
import '../../../core/util/bn_digits.dart';
import '../../../core/widgets/auth_image.dart';
import '../../../core/widgets/info_card.dart';
import '../../../core/widgets/load_error.dart';
import '../../../core/widgets/loading_view.dart';
import '../../../core/widgets/status_chip.dart';
import '../../../l10n/app_localizations.dart';
import 'cases_repository.dart';

/// One case, read only: what was filed, who pays, the payment and the photos.
class CaseDetailScreen extends ConsumerWidget {
  const CaseDetailScreen({super.key, required this.id});

  final String id;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l = AppLocalizations.of(context);
    final lang = Localizations.localeOf(context).languageCode;
    final found = ref.watch(caseDetailProvider(id));
    final detail = found.value;
    return Scaffold(
      appBar: AppBar(title: Text(l.caseDetail)),
      body: SafeArea(
        child: RefreshIndicator(
          onRefresh: () =>
              refreshOrSay(context, ref.refresh(caseDetailProvider(id).future)),
          child: ListView(
            padding: const EdgeInsets.all(Space.m),
            physics: const AlwaysScrollableScrollPhysics(),
            children: [
              if (detail == null)
                if (found.hasError && !found.isLoading)
                  LoadError(
                    error: found.error,
                    onRetry: () => ref.invalidate(caseDetailProvider(id)),
                  )
                else
                  const LoadingView()
              else ...[
                Text(
                  detail.row.caseNumber,
                  style: const TextStyle(
                    fontSize: 18,
                    fontWeight: FontWeight.w700,
                  ),
                ),
                const SizedBox(height: Space.xs),
                if (detail.row.payment != null)
                  Align(
                    alignment: Alignment.centerLeft,
                    child: StatusChip(
                      label: detail.row.payment!.label(lang),
                      colour: detail.row.payment!.colour,
                    ),
                  ),
                const SizedBox(height: Space.s),
                InfoCard(
                  rows: [
                    for (final (label, value) in [
                      (l.caseSubject, detail.row.subject(lang)),
                      (
                        l.caseOffence,
                        detail.isRepeat
                            ? '${detail.row.offence(lang)} (${l.caseRepeat})'
                            : detail.row.offence(lang),
                      ),
                      (l.caseAmount, formatMoney(detail.row.amount, lang)),
                      (l.casePayerLabel, detail.payer(lang)),
                      (
                        l.caseDue,
                        detail.dueDate == null
                            ? ''
                            : formatDate(detail.dueDate!, lang),
                      ),
                      (l.caseStatus, detail.status(lang)),
                      (l.caseDivision, detail.division(lang)),
                      (l.casePlace, detail.place),
                      (l.caseFiledAt, formatDateTime(detail.row.filedAt, lang)),
                      (l.caseNoteLabel, detail.note),
                    ])
                      if (value.isNotEmpty) InfoRow(label, value),
                  ],
                ),
                if (detail.photoIds.isNotEmpty) ...[
                  const SizedBox(height: Space.m),
                  Text(
                    l.photos,
                    style: const TextStyle(fontWeight: FontWeight.w700),
                  ),
                  const SizedBox(height: Space.s),
                  Wrap(
                    spacing: Space.s,
                    runSpacing: Space.s,
                    children: [
                      for (final photo in detail.photoIds)
                        Semantics(
                          button: true,
                          label: l.photos,
                          child: InkWell(
                            onTap: () => _enlarge(context, photo),
                            child: AuthImage(path: 'mobile/files/$photo/'),
                          ),
                        ),
                    ],
                  ),
                ],
              ],
            ],
          ),
        ),
      ),
    );
  }

  void _enlarge(BuildContext context, String photo) => showDialog<void>(
    context: context,
    builder: (context) => Dialog(
      child: LayoutBuilder(
        builder: (_, box) => InteractiveViewer(
          child: AuthImage(
            path: 'mobile/files/$photo/',
            size: box.maxWidth,
            fit: BoxFit.contain,
          ),
        ),
      ),
    ),
  );
}
