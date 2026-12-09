import 'package:material_ui/material_ui.dart';

import '../../l10n/app_localizations.dart';
import 'buttons.dart';
import 'empty_state.dart';

/// An error in plain words with a retry button.
class ErrorState extends StatelessWidget {
  const ErrorState({super.key, required this.message, required this.onRetry});

  final String message;
  final VoidCallback onRetry;

  @override
  Widget build(BuildContext context) => EmptyState(
    message: message,
    icon: Icons.cloud_off_outlined,
    action: OutlineButton(
      label: AppLocalizations.of(context).retry,
      icon: Icons.refresh,
      onPressed: onRetry,
    ),
  );
}
