import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/config/preferences.dart';
import '../../core/widgets/alert_banner.dart';
import '../../core/widgets/app_scaffold.dart';
import '../../core/widgets/buttons.dart';
import '../../l10n/app_localizations.dart';

/// Stands in for sign-in until M1.1.
class LoginScreen extends ConsumerWidget {
  const LoginScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l = AppLocalizations.of(context);
    final officer = ref.watch(roleProvider) == AppRole.officer;
    return AppScaffold(
      title: l.login,
      bottom: PrimaryButton(
        label: l.lookAround,
        onPressed: () => context.go(officer ? '/o/home' : '/c/home'),
      ),
      children: [AlertBanner(message: l.loginLater, tone: AlertTone.info)],
    );
  }
}
