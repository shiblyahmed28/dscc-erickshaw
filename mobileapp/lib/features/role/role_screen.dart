import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:flutter/services.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/config/preferences.dart';
import '../../core/router/citizen_links.dart';
import '../../core/theme/app_colors.dart';
import '../../core/theme/app_theme.dart';
import '../../core/theme/spacing.dart';
import '../../core/widgets/alert_banner.dart';
import '../../core/widgets/buttons.dart';
import '../../l10n/app_localizations.dart';
import '../auth/auth_controller.dart';
import '../auth/auth_notice.dart';

/// Mockup screen 2: who are you? The choice is remembered.
class RoleScreen extends ConsumerWidget {
  const RoleScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l = AppLocalizations.of(context);
    final role = ref.watch(roleProvider);
    final lang = ref.watch(localeProvider).languageCode;
    final choose = ref.read(roleProvider.notifier).set;
    final auth = ref.watch(authProvider);
    final notice = authNotice(auth, l, lang);
    return AnnotatedRegion<SystemUiOverlayStyle>(
      // no green bar here: the phone's clock and signs are dark on the light page
      value: const SystemUiOverlayStyle(
        statusBarColor: AppColors.paper,
        statusBarIconBrightness: Brightness.dark,
        statusBarBrightness: Brightness.light,
      ),
      child: Scaffold(
        body: SafeArea(
          child: ListView(
            padding: const EdgeInsets.all(Space.l),
            children: [
              const SizedBox(height: Space.xl),
              Text(
                l.whoAreYou,
                textAlign: TextAlign.center,
                style: screenTitleStyle.copyWith(fontSize: 26),
              ),
              Text(
                l.chooseOne,
                textAlign: TextAlign.center,
                style: const TextStyle(color: AppColors.ink2),
              ),
              const SizedBox(height: Space.xl),
              if (notice != null) ...[
                AlertBanner(message: notice),
                const SizedBox(height: Space.m),
              ],
              _RoleCard(
                title: l.citizenTitle,
                subtitle: l.citizenSubtitle,
                icon: Icons.person,
                selected: role == AppRole.citizen,
                onTap: () => choose(AppRole.citizen),
              ),
              const SizedBox(height: Space.m),
              _RoleCard(
                title: l.officerTitle,
                subtitle: l.officerSubtitle,
                icon: Icons.badge,
                selected: role == AppRole.officer,
                onTap: () => choose(AppRole.officer),
              ),
              const SizedBox(height: Space.xl),
              PrimaryButton(
                label: l.login,
                icon: Icons.login,
                loading: auth is AuthSigningIn,
                onPressed: role == null
                    ? null
                    : ref.read(authProvider.notifier).signIn,
              ),
              if (role == AppRole.citizen) ...[
                const SizedBox(height: Space.s),
                OutlineButton(
                  label: l.signUp,
                  onPressed: () => context.push('/signup'),
                ),
                TextButton(
                  onPressed: () =>
                      openPortalPage(context, ref, '/forgot-password'),
                  child: Text(l.forgotPassword),
                ),
              ],
              const SizedBox(height: Space.l),
              Wrap(
                alignment: WrapAlignment.center,
                children: [
                  for (final (code, name) in [
                    ('bn', l.languageBangla),
                    ('en', l.languageEnglish),
                  ])
                    TextButton(
                      onPressed: () =>
                          ref.read(localeProvider.notifier).set(code),
                      child: Text(
                        name,
                        style: TextStyle(
                          decoration: lang == code
                              ? TextDecoration.underline
                              : null,
                        ),
                      ),
                    ),
                  TextButton(
                    onPressed: () => context.push('/settings/server'),
                    child: Text(l.serverSettings),
                  ),
                ],
              ),
            ],
          ),
        ),
      ),
    );
  }
}

class _RoleCard extends StatelessWidget {
  const _RoleCard({
    required this.title,
    required this.subtitle,
    required this.icon,
    required this.selected,
    required this.onTap,
  });

  final String title;
  final String subtitle;
  final IconData icon;
  final bool selected;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) => Semantics(
    selected: selected,
    button: true,
    child: Material(
      color: selected ? AppColors.greenSoft : AppColors.card,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(Radii.card),
        side: BorderSide(
          color: selected ? AppColors.green : AppColors.line,
          width: selected ? 2 : 1,
        ),
      ),
      child: InkWell(
        borderRadius: BorderRadius.circular(Radii.card),
        onTap: onTap,
        child: Padding(
          padding: const EdgeInsets.all(Space.l),
          child: Row(
            children: [
              Icon(icon, size: 36, color: AppColors.green),
              const SizedBox(width: Space.m),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      title,
                      style: const TextStyle(
                        fontSize: 16,
                        fontWeight: FontWeight.w700,
                      ),
                    ),
                    Text(
                      subtitle,
                      style: const TextStyle(
                        fontSize: 13,
                        color: AppColors.ink2,
                      ),
                    ),
                  ],
                ),
              ),
              if (selected)
                const Icon(Icons.check_circle, color: AppColors.green),
            ],
          ),
        ),
      ),
    ),
  );
}
