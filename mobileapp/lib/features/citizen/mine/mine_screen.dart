import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../../core/api/api_error.dart';
import '../../../core/files/pdf_download.dart';
import '../../../core/models/mine.dart';
import '../../../core/router/citizen_links.dart';
import '../../../core/theme/app_colors.dart';
import '../../../core/theme/spacing.dart';
import '../../../core/util/bn_digits.dart';
import '../../../core/widgets/alert_banner.dart';
import '../../../core/widgets/buttons.dart';
import '../../../core/widgets/empty_state.dart';
import '../../../core/widgets/load_error.dart';
import '../../../core/widgets/loading_view.dart';
import '../../../core/widgets/status_chip.dart';
import '../../../l10n/app_localizations.dart';
import '../applications/applications_repository.dart';
import '../home/home_repository.dart';
import '../services/services_card.dart';
import 'mine_repository.dart';
import 'qr_screen.dart';

/// Mockup 7: the citizen's e-rickshaws and licences.
class MineScreen extends ConsumerWidget {
  const MineScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l = AppLocalizations.of(context);
    final lang = Localizations.localeOf(context).languageCode;
    final found = ref.watch(mineProvider);
    final mine = found.value;
    return Scaffold(
      appBar: AppBar(title: Text(l.mineTitle)),
      body: RefreshIndicator(
        onRefresh: () =>
            refreshOrSay(context, ref.refresh(mineProvider.future)),
        child: ListView(
          padding: const EdgeInsets.all(Space.m),
          physics: const AlwaysScrollableScrollPhysics(),
          children: [
            if (mine != null) ...[
              if (mine.savedAt case final at?)
                Padding(
                  padding: const EdgeInsets.only(bottom: Space.s),
                  child: AlertBanner(
                    message: l.savedCopy(
                      formatDateTime(at.toUtc().toIso8601String(), lang),
                    ),
                  ),
                ),
              if (mine.cards.isEmpty)
                EmptyState(
                  message: l.nothingMine,
                  icon: Icons.electric_rickshaw_outlined,
                ),
              for (final card in mine.cards)
                Padding(
                  key: ValueKey(card.id),
                  padding: const EdgeInsets.only(bottom: Space.s),
                  child: _MineCard(card: card, readOnly: mine.isSaved),
                ),
              if (!mine.isSaved && mine.services.isNotEmpty)
                ServicesCard(mine.services),
            ] else if (found.hasError && !found.isLoading)
              LoadError(
                error: found.error,
                onRetry: () => ref.invalidate(mineProvider),
              )
            else
              const LoadingView(),
          ],
        ),
      ),
    );
  }
}

/// The licence number or the plate names the file; a slash would be a folder.
String _fileName(MineCard card, Paper paper) {
  final number = [
    card.number.en,
    card.title.en,
    card.id,
  ].firstWhere((text) => text.isNotEmpty);
  return '${paper.code}-$number'.replaceAll(RegExp(r'[^A-Za-z0-9\-]+'), '-');
}

class _MineCard extends ConsumerStatefulWidget {
  const _MineCard({required this.card, required this.readOnly});

  final MineCard card;

  /// Without internet there is only something to look at.
  final bool readOnly;

  @override
  ConsumerState<_MineCard> createState() => _MineCardState();
}

class _MineCardState extends ConsumerState<_MineCard> {
  bool _busy = false;
  ApiError? _error;

  Future<void> _renew(Renewal renewal) async {
    if (renewal.target.isNotEmpty) {
      return openCitizenTarget(context, ref, renewal.target);
    }
    final router = GoRouter.of(context);
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      final id = await ref.read(mineRepositoryProvider).renew(widget.card);
      if (!mounted) return;
      setState(() => _busy = false);
      ref.invalidate(mineProvider);
      ref.invalidate(myApplicationsProvider);
      ref.invalidate(citizenHomeProvider);
      // its first step is the fee
      await router.push('/c/applications/$id');
    } on ApiError catch (e) {
      if (!mounted) return;
      setState(() {
        _busy = false;
        _error = e;
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    final l = AppLocalizations.of(context);
    final lang = Localizations.localeOf(context).languageCode;
    final card = widget.card;
    final renewal = widget.readOnly ? null : card.renewal;
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(Space.m),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          spacing: Space.s,
          children: [
            Row(
              spacing: Space.s,
              children: [
                CircleAvatar(
                  backgroundColor: card.isVehicle
                      ? AppColors.greenSoft
                      : AppColors.blueSoft,
                  foregroundColor: card.isVehicle
                      ? AppColors.green
                      : AppColors.blue,
                  child: Icon(
                    card.isVehicle
                        ? Icons.electric_rickshaw
                        : Icons.badge_outlined,
                  ),
                ),
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        card.title.of(lang),
                        style: const TextStyle(
                          fontSize: 16,
                          fontWeight: FontWeight.w700,
                        ),
                      ),
                      for (final small in [card.number, card.subtitle])
                        if (small.of(lang).isNotEmpty) Text(small.of(lang)),
                    ],
                  ),
                ),
              ],
            ),
            Align(
              alignment: AlignmentDirectional.centerStart,
              child: StatusChip(
                label: card.status.of(lang),
                colour: card.colour,
              ),
            ),
            for (final line in card.lines)
              Text.rich(
                TextSpan(
                  children: [
                    TextSpan(
                      text: '${line.label.of(lang)}: ',
                      style: const TextStyle(color: AppColors.ink2),
                    ),
                    TextSpan(
                      text: line.text.of(lang),
                      style: const TextStyle(fontWeight: FontWeight.w600),
                    ),
                  ],
                ),
              ),
            if (card.warning.of(lang).isNotEmpty)
              AlertBanner(message: card.warning.of(lang)),
            if (card.note.of(lang).isNotEmpty) Text(card.note.of(lang)),
            if (card.qr != null)
              PrimaryButton(
                label: l.showQr,
                icon: Icons.qr_code_2,
                onPressed: () =>
                    Navigator.of(context, rootNavigator: true).push(
                      MaterialPageRoute<void>(
                        fullscreenDialog: true,
                        builder: (_) => QrScreen(card: card),
                      ),
                    ),
              ),
            if (renewal != null)
              GoldButton(
                label: renewal.label.of(lang),
                loading: _busy,
                onPressed: () => _renew(renewal),
              ),
            if (_error != null)
              AlertBanner(
                message: _error!.text(l, lang),
                tone: AlertTone.danger,
              ),
            if (!widget.readOnly)
              for (final paper in card.documents)
                OutlineButton(
                  label: paper.name.of(lang),
                  icon: Icons.download_outlined,
                  onPressed: () => downloadAndOpen(
                    context,
                    ref,
                    MineRepository.paper(card, paper),
                    _fileName(card, paper),
                  ),
                ),
          ],
        ),
      ),
    );
  }
}
