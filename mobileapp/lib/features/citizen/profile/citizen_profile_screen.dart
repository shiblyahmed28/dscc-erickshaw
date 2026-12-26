import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../../core/models/citizen_profile.dart';
import '../../../core/router/citizen_links.dart';
import '../../../core/theme/app_colors.dart';
import '../../../core/theme/spacing.dart';
import '../../../core/util/bn_digits.dart';
import '../../../core/widgets/buttons.dart';
import '../../../core/widgets/info_card.dart';
import '../../../core/widgets/load_error.dart';
import '../../../core/widgets/loading_view.dart';
import '../../../core/widgets/status_chip.dart';
import '../../../core/widgets/todo_card.dart';
import '../../../l10n/app_localizations.dart';
import '../../auth/auth_controller.dart';
import '../../settings/about_card.dart';
import '../../settings/language_card.dart';
import 'add_contact_card.dart';
import 'profile_repository.dart';

/// The citizen's own details, the second contact, language, server, sign-out.
class CitizenProfileScreen extends ConsumerWidget {
  const CitizenProfileScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l = AppLocalizations.of(context);
    final lang = Localizations.localeOf(context).languageCode;
    final profile = ref.watch(citizenProfileProvider);
    final loaded = profile.value;
    return Scaffold(
      appBar: AppBar(title: Text(l.navProfile)),
      body: RefreshIndicator(
        onRefresh: () =>
            refreshOrSay(context, ref.refresh(citizenProfileProvider.future)),
        child: SingleChildScrollView(
          padding: const EdgeInsets.all(Space.m),
          physics: const AlwaysScrollableScrollPhysics(),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            spacing: Space.m,
            children: [
              if (loaded == null)
                if (profile.hasError && !profile.isLoading)
                  LoadError(
                    error: profile.error,
                    onRetry: () => ref.invalidate(citizenProfileProvider),
                  )
                else
                  const LoadingView()
              else ...[
                ..._details(context, ref, l, lang, loaded),
                if (!loaded.hasMobile)
                  const AddContactCard(mobile: true)
                else if (!loaded.hasEmail)
                  const AddContactCard(mobile: false),
              ],
              const LanguageCard(),
              Card(
                clipBehavior: Clip.antiAlias,
                child: ListTile(
                  leading: const Icon(Icons.dns_outlined),
                  title: Text(l.serverSettings),
                  trailing: const Icon(Icons.chevron_right),
                  onTap: () => context.push('/settings/server'),
                ),
              ),
              const AboutCard(),
              OutlineButton(
                label: l.logout,
                icon: Icons.logout,
                onPressed: ref.read(authProvider.notifier).signOut,
              ),
            ],
          ),
        ),
      ),
    );
  }

  List<Widget> _details(
    BuildContext context,
    WidgetRef ref,
    AppLocalizations l,
    String lang,
    CitizenProfile profile,
  ) {
    void edit() => openPortalPage(context, ref, '/profile');
    final person = profile.person;
    if (person == null) {
      return [
        TodoCard(
          title: l.completeProfile,
          items: [
            TodoItem(
              title: l.completeProfileHint,
              actionLabel: l.completeProfile,
              onTap: edit,
            ),
          ],
        ),
      ];
    }
    final gender = switch (person.gender) {
      'MALE' => l.genderMale,
      'FEMALE' => l.genderFemale,
      'THIRD_GENDER' => l.genderThird,
      final other => other,
    };
    final rows = [
      (l.nameLabel, person.nameBn),
      (l.nameEnglishLabel, person.nameEn),
      (l.fatherLabel, person.fatherName),
      (l.motherLabel, person.motherName),
      (l.birthDateLabel, formatDate(person.dateOfBirth, lang)),
      (l.genderLabel, gender),
      (l.nidLabel, localDigits(person.nid, lang)),
      (l.mobileLabel, localDigits(person.mobile, lang)),
      (l.emailLabel, person.email),
      (l.occupationLabel, person.occupation),
      (l.presentAddressLabel, person.presentAddress),
      (l.permanentAddressLabel, person.permanentAddress),
    ];
    return [
      InfoCard(
        title: l.myDetails,
        trailing: StatusChip(
          label: profile.verified ? l.verified : l.notVerified,
          colour: profile.verified ? 'green' : 'amber',
        ),
        rows: [
          for (final (label, value) in rows)
            if (value.isNotEmpty) InfoRow(label, value),
        ],
      ),
      if (profile.identityLocked)
        Text(
          l.identityLocked,
          style: const TextStyle(fontSize: 13, color: AppColors.ink2),
        ),
      OutlineButton(
        label: l.changeDetails,
        icon: Icons.open_in_new,
        onPressed: edit,
      ),
    ];
  }
}
