import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/api/api_client.dart';
import '../../core/theme/app_colors.dart';
import '../../core/theme/app_theme.dart';
import '../../core/theme/spacing.dart';
import '../../core/util/bn_digits.dart';
import '../../l10n/app_localizations.dart';
import 'auth_controller.dart';

/// The first screen: restores a saved session.
class SplashScreen extends ConsumerStatefulWidget {
  const SplashScreen({super.key});

  @override
  ConsumerState<SplashScreen> createState() => _SplashScreenState();
}

class _SplashScreenState extends ConsumerState<SplashScreen> {
  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (mounted && ref.read(authProvider) is AuthUnknown) {
        ref.read(authProvider.notifier).restore();
      }
    });
  }

  @override
  Widget build(BuildContext context) {
    final l = AppLocalizations.of(context);
    final lang = Localizations.localeOf(context).languageCode;
    final state = ref.watch(authProvider);
    return Scaffold(
      backgroundColor: AppColors.green,
      body: SafeArea(
        child: Center(
          child: SingleChildScrollView(
            padding: const EdgeInsets.all(Space.xl),
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                // the DSCC logo, as on the native splash before it
                const Image(
                  image: AssetImage('assets/icon/logo.png'),
                  width: 128,
                  height: 128,
                  excludeFromSemantics: true,
                ),
                const SizedBox(height: Space.l),
                Text(
                  l.splashTitle,
                  textAlign: TextAlign.center,
                  style: screenTitleStyle.copyWith(
                    color: Colors.white,
                    fontSize: 28,
                  ),
                ),
                Text(
                  l.splashSubtitle,
                  textAlign: TextAlign.center,
                  style: const TextStyle(color: Colors.white),
                ),
                const SizedBox(height: Space.xl),
                if (state is AuthUnavailable) ...[
                  Text(
                    state.error.text(l, lang),
                    textAlign: TextAlign.center,
                    style: const TextStyle(color: Colors.white),
                  ),
                  const SizedBox(height: Space.m),
                  FilledButton(
                    style: FilledButton.styleFrom(
                      backgroundColor: AppColors.gold,
                      foregroundColor: AppColors.goldInk,
                    ),
                    onPressed: () => ref.read(authProvider.notifier).restore(),
                    child: Text(l.retry),
                  ),
                  TextButton(
                    style: TextButton.styleFrom(foregroundColor: Colors.white),
                    onPressed: () => context.push('/settings/server'),
                    child: Text(l.serverSettings),
                  ),
                  TextButton(
                    style: TextButton.styleFrom(foregroundColor: Colors.white),
                    onPressed: () =>
                        ref.read(authProvider.notifier).serverChanged(),
                    child: Text(l.logout),
                  ),
                ] else
                  Text(
                    localDigits(appVersion, lang),
                    style: const TextStyle(color: Colors.white70, fontSize: 12),
                  ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}
