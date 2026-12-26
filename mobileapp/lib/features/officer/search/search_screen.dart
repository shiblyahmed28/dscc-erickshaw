import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../../core/widgets/field_node.dart';
import '../../../core/models/officer.dart';
import '../../../core/models/scan_result.dart';
import '../../../core/theme/app_colors.dart';
import '../../../core/theme/spacing.dart';
import '../../../core/widgets/empty_state.dart';
import '../../../core/widgets/load_error.dart';
import '../../../core/widgets/loading_view.dart';
import '../../../l10n/app_localizations.dart';
import 'recent_searches.dart';
import 'search_controller.dart';

/// Mockup 16: one box for a registration number, NID, mobile or licence
/// number; the server says what it took the text for.
class OfficerSearchScreen extends ConsumerStatefulWidget {
  const OfficerSearchScreen({super.key});

  @override
  ConsumerState<OfficerSearchScreen> createState() => _SearchScreenState();
}

class _SearchScreenState extends ConsumerState<OfficerSearchScreen> {
  final _text = TextEditingController();

  @override
  void dispose() {
    _text.dispose();
    super.dispose();
  }

  void _find() {
    FocusScope.of(context).unfocus();
    ref.read(officerSearchProvider.notifier).find(_text.text);
  }

  @override
  Widget build(BuildContext context) {
    final l = AppLocalizations.of(context);
    final lang = Localizations.localeOf(context).languageCode;
    final search = ref.watch(officerSearchProvider);
    final recent = ref.watch(recentSearchesProvider);
    final answer = search.value;
    return Scaffold(
      appBar: AppBar(title: Text(l.navSearch)),
      body: ListView(
        padding: const EdgeInsets.all(Space.m),
        children: [
          FieldNode(
            child: TextField(
              controller: _text,
              textInputAction: TextInputAction.search,
              autocorrect: false,
              enableSuggestions: false,
              onSubmitted: (_) => _find(),
              decoration: InputDecoration(
                labelText: l.searchLabel,
                helperText: l.searchHelp,
                helperMaxLines: 4,
                suffixIcon: IconButton(
                  tooltip: l.navSearch,
                  icon: const Icon(Icons.search),
                  onPressed: _find,
                ),
              ),
            ),
          ),
          const SizedBox(height: Space.m),
          if (search.isLoading)
            const LoadingView()
          else if (search.hasError)
            LoadError(error: search.error, onRetry: _find)
          else if (answer != null)
            ..._answer(context, l, lang, answer),
          if (recent.isNotEmpty) ...[
            const SizedBox(height: Space.m),
            Text(
              l.recentSearches,
              style: const TextStyle(color: AppColors.ink2),
            ),
            Card(
              clipBehavior: Clip.antiAlias,
              child: Column(
                children: [
                  for (final text in recent)
                    ListTile(
                      leading: const Icon(Icons.history),
                      title: Text(text),
                      onTap: () {
                        _text.text = text;
                        _find();
                      },
                    ),
                ],
              ),
            ),
          ],
        ],
      ),
    );
  }

  List<Widget> _answer(
    BuildContext context,
    AppLocalizations l,
    String lang,
    SearchAnswer answer,
  ) {
    final kind = switch (answer.kind) {
      'nid' => l.kindNid,
      'mobile' => l.kindMobile,
      'registration' => l.kindRegistration,
      'licence' => l.kindLicence,
      _ => null,
    };
    return [
      if (kind != null)
        Padding(
          padding: const EdgeInsets.only(bottom: Space.s),
          child: Text(kind, style: const TextStyle(color: AppColors.ink2)),
        ),
      if (answer.hits.isEmpty)
        EmptyState(message: l.searchNothing, icon: Icons.search_off)
      else
        Card(
          clipBehavior: Clip.antiAlias,
          child: Column(
            children: [
              for (final hit in answer.hits)
                ListTile(
                  leading: Icon(switch (hit.type) {
                    ProfileType.vehicle => Icons.electric_rickshaw,
                    ProfileType.person => Icons.person_outline,
                    ProfileType.licence => Icons.badge_outlined,
                  }, color: AppColors.green),
                  title: Text(hit.title(lang)),
                  subtitle: hit.subtitle.isEmpty ? null : Text(hit.subtitle),
                  trailing: const Icon(Icons.chevron_right),
                  onTap: () => context.push(hit.route),
                ),
            ],
          ),
        ),
    ];
  }
}
