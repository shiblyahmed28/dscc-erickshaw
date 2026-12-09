import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../../core/widgets/empty_state.dart';
import '../../../l10n/app_localizations.dart';
import '../../auth/auth_controller.dart';

/// The greeting; the to-do list arrives in M3.1.
class CitizenHomeScreen extends ConsumerWidget {
  const CitizenHomeScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l = AppLocalizations.of(context);
    final lang = Localizations.localeOf(context).languageCode;
    final name = ref.watch(meProvider)?.name(lang) ?? '';
    return Scaffold(
      appBar: AppBar(title: Text(name.isEmpty ? l.navHome : l.greeting(name))),
      body: EmptyState(message: l.comingSoon, icon: Icons.home_outlined),
    );
  }
}
