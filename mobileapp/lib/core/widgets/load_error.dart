import 'package:material_ui/material_ui.dart';

import '../../l10n/app_localizations.dart';
import '../api/api_error.dart';
import 'error_state.dart';

/// A failed load in the server's words, with a retry button.
class LoadError extends StatelessWidget {
  const LoadError({super.key, required this.error, required this.onRetry});

  final Object? error;
  final VoidCallback onRetry;

  @override
  Widget build(BuildContext context) {
    final l = AppLocalizations.of(context);
    final lang = Localizations.localeOf(context).languageCode;
    final error = this.error;
    return ErrorState(
      message: error is ApiError ? error.text(l, lang) : l.errorServer,
      onRetry: onRetry,
    );
  }
}
