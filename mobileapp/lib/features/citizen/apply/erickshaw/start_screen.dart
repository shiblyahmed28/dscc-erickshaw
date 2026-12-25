import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../../../core/api/api_error.dart';
import '../../../../core/models/citizen_profile.dart';
import '../../../../core/router/citizen_links.dart';
import '../../../../core/theme/app_colors.dart';
import '../../../../core/theme/spacing.dart';
import '../../../../core/util/bn_digits.dart';
import '../../../../core/widgets/alert_banner.dart';
import '../../../../core/widgets/buttons.dart';
import '../../../../core/widgets/info_card.dart';
import '../../../../core/widgets/load_error.dart';
import '../../../../core/widgets/loading_view.dart';
import '../../../../core/widgets/todo_card.dart';
import '../../../../l10n/app_localizations.dart';
import '../../applications/applications_repository.dart';
import '../../home/home_repository.dart';
import '../../profile/profile_repository.dart';
import 'registration_repository.dart';

/// Which registration, and who applies: then the draft is made.
class StartScreen extends ConsumerStatefulWidget {
  const StartScreen({super.key});

  @override
  ConsumerState<StartScreen> createState() => _StartScreenState();
}

class _StartScreenState extends ConsumerState<StartScreen> {
  String _type = 'NEW';
  bool _busy = false;
  ApiError? _error;

  Future<void> _start() async {
    final router = GoRouter.of(context);
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      final id = await ref.read(registrationRepositoryProvider).start(_type);
      if (!mounted) return;
      ref.invalidate(myApplicationsProvider);
      ref.invalidate(citizenHomeProvider);
      router.pushReplacement('/c/apply/$id');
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
    final found = ref.watch(citizenProfileProvider);
    final profile = found.value;
    return Scaffold(
      appBar: AppBar(title: Text(l.serviceErickshaw)),
      body: SafeArea(
        child: SingleChildScrollView(
          padding: const EdgeInsets.all(Space.m),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: profile == null
                ? [
                    if (found.hasError && !found.isLoading)
                      LoadError(
                        error: found.error,
                        onRetry: () => ref.invalidate(citizenProfileProvider),
                      )
                    else
                      const LoadingView(),
                  ]
                : profile.person == null
                ? [
                    TodoCard(
                      title: l.completeProfile,
                      items: [
                        TodoItem(
                          title: l.completeProfileHint,
                          actionLabel: l.completeProfile,
                          onTap: () => openPortalPage(context, ref, '/profile'),
                        ),
                      ],
                    ),
                  ]
                : _choices(l, profile.person!),
          ),
        ),
      ),
    );
  }

  List<Widget> _choices(AppLocalizations l, PersonDetails person) {
    final lang = Localizations.localeOf(context).languageCode;
    return [
      Card(
        clipBehavior: Clip.antiAlias,
        child: RadioGroup<String>(
          groupValue: _type,
          onChanged: (value) => setState(() => _type = value!),
          child: Column(
            children: [
              RadioListTile(
                value: 'NEW',
                enabled: !_busy,
                title: Text(l.applyKindNew),
                subtitle: Text(l.applyKindNewHint),
              ),
              RadioListTile(
                value: 'REGULARISE',
                enabled: !_busy,
                title: Text(l.applyKindOld),
                subtitle: Text(l.applyKindOldHint),
              ),
            ],
          ),
        ),
      ),
      const SizedBox(height: Space.m),
      InfoCard(
        title: l.applicantTitle,
        rows: [
          InfoRow(l.nameLabel, person.nameBn),
          InfoRow(l.nidLabel, localDigits(person.nid, lang)),
          if (person.mobile.isNotEmpty)
            InfoRow(l.mobileLabel, localDigits(person.mobile, lang)),
        ],
      ),
      const SizedBox(height: Space.s),
      Text(l.applicantHint, style: const TextStyle(color: AppColors.ink2)),
      if (_error != null) ...[
        const SizedBox(height: Space.m),
        AlertBanner(message: _error!.text(l, lang), tone: AlertTone.danger),
      ],
      const SizedBox(height: Space.l),
      PrimaryButton(label: l.applyStart, loading: _busy, onPressed: _start),
    ];
  }
}
