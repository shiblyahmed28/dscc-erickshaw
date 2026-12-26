import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../../core/api/api_error.dart';
import '../../../core/models/tag_check.dart';
import '../../../core/nfc/tag_reader.dart';
import '../../../core/theme/app_colors.dart';
import '../../../core/theme/spacing.dart';
import '../../../core/widgets/alert_banner.dart';
import '../../../core/widgets/buttons.dart';
import '../../../core/widgets/error_state.dart';
import '../../../core/widgets/loading_view.dart';
import '../../../core/widgets/status_chip.dart';
import '../../../l10n/app_localizations.dart';
import 'tag_check_controller.dart';

/// Is the plate genuine, and does it belong to this vehicle? The officer taps
/// the plate and the chassis chip with the phone (M7.1).
class TagCheckScreen extends ConsumerWidget {
  const TagCheckScreen({super.key, required this.vehicle});

  final String vehicle;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l = AppLocalizations.of(context);
    final lang = Localizations.localeOf(context).languageCode;
    final provider = tagCheckProvider(vehicle);
    final state = ref.watch(provider);
    final loaded = state.value;
    return Scaffold(
      appBar: AppBar(title: Text(l.tagCheck)),
      body: SafeArea(
        child: loaded == null
            ? state.hasError && !state.isLoading
                  ? ErrorState(
                      message: state.error is ApiError
                          ? (state.error! as ApiError).text(l, lang)
                          : l.errorServer,
                      onRetry: () => ref.invalidate(provider),
                    )
                  : const LoadingView()
            : _Body(vehicle: vehicle, state: loaded),
      ),
      bottomNavigationBar: loaded == null || !loaded.check.canFileCase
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
                      context.push('/o/profile/vehicle/$vehicle/case'),
                  icon: const Icon(Icons.gavel),
                  label: Text(l.fileCase),
                ),
              ),
            ),
    );
  }
}

class _Body extends ConsumerWidget {
  const _Body({required this.vehicle, required this.state});

  final String vehicle;
  final TagCheckState state;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l = AppLocalizations.of(context);
    final lang = Localizations.localeOf(context).languageCode;
    final controller = ref.read(tagCheckProvider(vehicle).notifier);
    final check = state.check;
    final simulator = check.simulator && ref.watch(simulatorAllowedProvider);
    final problem = switch (state.problem) {
      TapProblem.nfcNone => l.nfcNone,
      TapProblem.nfcOff => l.nfcOff,
      TapProblem.notOurs => l.tagNotOurs,
      null => state.error?.text(l, lang),
    };
    return ListView(
      padding: const EdgeInsets.all(Space.m),
      children: [
        Text(
          check.title(lang),
          textAlign: TextAlign.center,
          style: const TextStyle(fontSize: 18, fontWeight: FontWeight.w700),
        ),
        const SizedBox(height: Space.s),
        AlertBanner(
          message: check.level.label(lang),
          tone: switch (check.level.colour) {
            'green' => AlertTone.success,
            'red' => AlertTone.danger,
            'amber' => AlertTone.warning,
            _ => AlertTone.info,
          },
        ),
        if (problem != null) ...[
          const SizedBox(height: Space.s),
          AlertBanner(message: problem, tone: AlertTone.warning),
        ],
        if (state.problem == TapProblem.nfcOff) ...[
          const SizedBox(height: Space.s),
          OutlineButton(
            label: l.openNfcSettings,
            icon: Icons.settings,
            onPressed: ref.read(tagReaderProvider).openSettings,
          ),
        ],
        for (final step in check.steps) ...[
          const SizedBox(height: Space.s),
          _StepCard(
            step: step,
            waiting: state.waitingFor == step.key,
            busy: state.sending || state.waitingFor != null,
            onTap: () => controller.tap(step.key),
            onCancel: controller.cancel,
            onSimulate: simulator
                ? (tap) => controller.simulate(step.key, tap)
                : null,
          ),
        ],
      ],
    );
  }
}

class _StepCard extends StatelessWidget {
  const _StepCard({
    required this.step,
    required this.waiting,
    required this.busy,
    required this.onTap,
    required this.onCancel,
    this.onSimulate,
  });

  final TagStep step;
  final bool waiting;
  final bool busy;
  final VoidCallback onTap;
  final VoidCallback onCancel;
  final void Function(String tap)? onSimulate;

  @override
  Widget build(BuildContext context) {
    final l = AppLocalizations.of(context);
    final lang = Localizations.localeOf(context).languageCode;
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(Space.m),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Wrap(
              alignment: WrapAlignment.spaceBetween,
              crossAxisAlignment: WrapCrossAlignment.center,
              spacing: Space.s,
              runSpacing: Space.xs,
              children: [
                Text(
                  step.title(lang),
                  style: const TextStyle(fontWeight: FontWeight.w700),
                ),
                StatusChip(
                  label: step.status.label(lang),
                  colour: step.status.colour,
                ),
              ],
            ),
            if (step.text(lang).isNotEmpty) ...[
              const SizedBox(height: Space.xs),
              Text(step.text(lang)),
            ],
            if (waiting) ...[
              const SizedBox(height: Space.s),
              AlertBanner(message: l.holdPhone, tone: AlertTone.info),
              const SizedBox(height: Space.s),
              OutlineButton(label: l.cancel, onPressed: onCancel),
            ] else if (step.canTap) ...[
              const SizedBox(height: Space.s),
              PrimaryButton(
                label: l.tapTag,
                icon: Icons.nfc,
                loading: busy,
                onPressed: onTap,
              ),
              if (onSimulate != null)
                PopupMenuButton<String>(
                  enabled: !busy,
                  onSelected: onSimulate,
                  itemBuilder: (_) => [
                    PopupMenuItem(value: 'good', child: Text(l.simulateGood)),
                    PopupMenuItem(
                      value: 'replay',
                      child: Text(l.simulateReplay),
                    ),
                    PopupMenuItem(value: 'other', child: Text(l.simulateOther)),
                  ],
                  child: Padding(
                    padding: const EdgeInsets.all(Space.m),
                    child: Text(
                      l.simulator,
                      textAlign: TextAlign.center,
                      style: const TextStyle(color: AppColors.ink2),
                    ),
                  ),
                ),
            ],
          ],
        ),
      ),
    );
  }
}
