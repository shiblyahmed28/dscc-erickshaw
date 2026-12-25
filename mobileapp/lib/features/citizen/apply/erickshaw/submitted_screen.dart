import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../../../core/theme/app_colors.dart';
import '../../../../core/theme/spacing.dart';
import '../../../../core/widgets/buttons.dart';
import '../../../../core/widgets/load_error.dart';
import '../../../../core/widgets/loading_view.dart';
import '../../../../l10n/app_localizations.dart';
import '../../applications/applications_repository.dart';
import '../../applications/section_card.dart';

/// Mockup 11: the application number and what the server says comes next.
class SubmittedScreen extends ConsumerWidget {
  const SubmittedScreen({super.key, required this.id});

  final String id;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l = AppLocalizations.of(context);
    final lang = Localizations.localeOf(context).languageCode;
    final provider = applicationDetailProvider(id);
    final found = ref.watch(provider);
    final row = found.value?.row;
    return Scaffold(
      appBar: AppBar(title: Text(l.submittedTitle)),
      body: SafeArea(
        child: ListView(
          padding: const EdgeInsets.all(Space.l),
          children: [
            const Icon(Icons.check_circle, color: AppColors.green, size: 72),
            const SizedBox(height: Space.s),
            Text(
              l.submittedTitle,
              textAlign: TextAlign.center,
              style: const TextStyle(fontSize: 18, fontWeight: FontWeight.w700),
            ),
            const SizedBox(height: Space.l),
            if (row != null) ...[
              Text(
                l.yourApplicationNo,
                textAlign: TextAlign.center,
                style: const TextStyle(color: AppColors.ink2),
              ),
              SelectableText(
                row.applicationNo,
                textAlign: TextAlign.center,
                style: const TextStyle(
                  fontSize: 22,
                  fontWeight: FontWeight.w700,
                ),
              ),
              const SizedBox(height: Space.l),
              SectionCard(
                title: l.whatNext,
                children: [Text(row.next.text(lang))],
              ),
            ] else if (found.hasError && !found.isLoading)
              LoadError(
                error: found.error,
                onRetry: () => ref.invalidate(provider),
              )
            else
              const LoadingView(),
            const SizedBox(height: Space.l),
            PrimaryButton(
              label: l.seeSteps,
              onPressed: () => context.pushReplacement('/c/applications/$id'),
            ),
            const SizedBox(height: Space.s),
            OutlineButton(
              label: l.backToHome,
              onPressed: () => context.go('/c/home'),
            ),
          ],
        ),
      ),
    );
  }
}
