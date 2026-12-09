import 'dart:async';

import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../../core/theme/app_colors.dart';
import '../../../core/theme/spacing.dart';
import '../../../core/widgets/buttons.dart';
import '../../../core/widgets/empty_state.dart';
import '../../../l10n/app_localizations.dart';
import '../../auth/auth_controller.dart';
import 'camera_view.dart';
import 'scan_controller.dart';

/// Point at a plate or card QR, or type its token (mockup 13).
class ScanScreen extends ConsumerWidget {
  const ScanScreen({super.key});

  Future<void> _typeToken(BuildContext context, WidgetRef ref) async {
    final text = await showDialog<String>(
      context: context,
      builder: (_) => const _TokenDialog(),
    );
    if (text != null && text.trim().isNotEmpty) {
      await ref.read(scanProvider.notifier).detect(text);
    }
  }

  Future<void> _showFailure(
    BuildContext context,
    WidgetRef ref,
    ScanFailed failed,
  ) async {
    final l = AppLocalizations.of(context);
    final lang = Localizations.localeOf(context).languageCode;
    await showModalBottomSheet<void>(
      context: context,
      useRootNavigator: true,
      builder: (sheet) => SafeArea(
        child: Padding(
          padding: const EdgeInsets.all(Space.l),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              const Icon(Icons.error_outline, color: AppColors.red, size: 40),
              const SizedBox(height: Space.s),
              Text(
                failed.error?.text(l, lang) ?? l.notOurQr,
                textAlign: TextAlign.center,
              ),
              const SizedBox(height: Space.m),
              PrimaryButton(
                label: l.scanAgain,
                icon: Icons.qr_code_scanner,
                onPressed: () => Navigator.of(sheet).pop(),
              ),
            ],
          ),
        ),
      ),
    );
    ref.read(scanProvider.notifier).reset();
  }

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l = AppLocalizations.of(context);
    ref.listen(scanProvider, (_, state) async {
      switch (state) {
        case ScanLooking():
          unawaited(HapticFeedback.mediumImpact());
        case ScanFound(:final result):
          await context.push(result.route, extra: result.summary);
          ref.read(scanProvider.notifier).reset();
        case ScanFailed():
          await _showFailure(context, ref, state);
        case ScanReady():
          break;
      }
    });
    final state = ref.watch(scanProvider);
    final allowed = ref.watch(meProvider)?.flags.canScan ?? false;
    // false on a tab that is not shown and under another page
    final visible = TickerMode.valuesOf(context).enabled;
    return Scaffold(
      appBar: AppBar(title: Text(l.navScan)),
      body: !allowed
          ? EmptyState(message: l.errorForbidden, icon: Icons.lock_outline)
          : Column(
              children: [
                Expanded(
                  child: Stack(
                    fit: StackFit.expand,
                    children: [
                      const ColoredBox(color: AppColors.ink),
                      if (visible && state is ScanReady)
                        ref.watch(cameraBuilderProvider)(
                          (text) =>
                              ref.read(scanProvider.notifier).detect(text),
                        ),
                      if (state is ScanLooking) _Looking(label: l.looking),
                    ],
                  ),
                ),
                Padding(
                  padding: const EdgeInsets.fromLTRB(
                    Space.m,
                    Space.s,
                    Space.m,
                    // clear of the gold button in the bar
                    Space.xl + Space.s,
                  ),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.stretch,
                    children: [
                      Text(
                        l.scanHint,
                        textAlign: TextAlign.center,
                        style: const TextStyle(color: AppColors.ink2),
                      ),
                      const SizedBox(height: Space.s),
                      OutlineButton(
                        label: l.typeToken,
                        icon: Icons.keyboard_outlined,
                        onPressed: state is ScanReady
                            ? () => _typeToken(context, ref)
                            : null,
                      ),
                    ],
                  ),
                ),
              ],
            ),
    );
  }
}

class _Looking extends StatelessWidget {
  const _Looking({required this.label});

  final String label;

  @override
  Widget build(BuildContext context) => Center(
    child: Column(
      mainAxisSize: MainAxisSize.min,
      children: [
        const CircularProgressIndicator(color: AppColors.gold),
        const SizedBox(height: Space.m),
        Text(label, style: const TextStyle(color: Colors.white)),
      ],
    ),
  );
}

class _TokenDialog extends StatefulWidget {
  const _TokenDialog();

  @override
  State<_TokenDialog> createState() => _TokenDialogState();
}

class _TokenDialogState extends State<_TokenDialog> {
  final _text = TextEditingController();

  @override
  void dispose() {
    _text.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final l = AppLocalizations.of(context);
    return AlertDialog(
      title: Text(l.typeToken),
      content: TextField(
        controller: _text,
        autofocus: true,
        autocorrect: false,
        decoration: InputDecoration(labelText: l.tokenLabel),
        onSubmitted: (value) => Navigator.of(context).pop(value),
      ),
      actions: [
        TextButton(
          onPressed: () => Navigator.of(context).pop(),
          child: Text(l.cancel),
        ),
        FilledButton(
          onPressed: () => Navigator.of(context).pop(_text.text),
          child: Text(l.openRecord),
        ),
      ],
    );
  }
}
