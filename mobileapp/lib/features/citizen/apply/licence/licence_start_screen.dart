import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../../../core/api/api_error.dart';
import '../../../../core/theme/app_colors.dart';
import '../../../../core/theme/spacing.dart';
import '../../../../core/widgets/alert_banner.dart';
import '../../../../core/widgets/buttons.dart';
import '../../../../l10n/app_localizations.dart';
import '../../applications/applications_repository.dart';
import '../../applications/section_card.dart';
import '../../home/home_repository.dart';
import 'licence_repository.dart';

/// Before a driving or garage licence application is made: what will come. A
/// refusal (the limit for one NID, the profile, the age) is the server's.
class LicenceStartScreen extends ConsumerStatefulWidget {
  const LicenceStartScreen.driving({super.key}) : type = 'DRIVING_LICENCE';

  const LicenceStartScreen.garage({super.key}) : type = 'GARAGE_LICENCE';

  final String type;

  @override
  ConsumerState<LicenceStartScreen> createState() => _LicenceStartScreenState();
}

class _LicenceStartScreenState extends ConsumerState<LicenceStartScreen> {
  bool _busy = false;
  ApiError? _error;

  Future<void> _start() async {
    final router = GoRouter.of(context);
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      final id = await ref.read(licenceRepositoryProvider).start(widget.type);
      if (!mounted) return;
      ref.invalidate(myApplicationsProvider);
      ref.invalidate(citizenHomeProvider);
      router.pushReplacement('/c/licence-forms/$id');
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
    final driving = widget.type == 'DRIVING_LICENCE';
    return Scaffold(
      appBar: AppBar(title: Text(driving ? l.serviceDriving : l.serviceGarage)),
      body: SafeArea(
        child: SingleChildScrollView(
          padding: const EdgeInsets.all(Space.m),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            spacing: Space.m,
            children: [
              SectionCard(
                title: l.whatNext,
                children: [Text(driving ? l.drivingSteps : l.garageSteps)],
              ),
              Text(l.draftSaved, style: const TextStyle(color: AppColors.ink2)),
              if (_error != null)
                AlertBanner(
                  message: _error!.text(l, lang),
                  tone: AlertTone.danger,
                ),
              PrimaryButton(
                label: l.applyStart,
                loading: _busy,
                onPressed: _start,
              ),
            ],
          ),
        ),
      ),
    );
  }
}
