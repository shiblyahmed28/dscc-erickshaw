import 'package:material_ui/material_ui.dart';

import '../../../core/widgets/field_node.dart';
import '../../../core/theme/spacing.dart';
import '../../../core/widgets/buttons.dart';
import '../../../l10n/app_localizations.dart';

/// Asks why, and pops the reason; null when the citizen changes their mind.
class WithdrawSheet extends StatefulWidget {
  const WithdrawSheet({super.key});

  @override
  State<WithdrawSheet> createState() => _WithdrawSheetState();
}

class _WithdrawSheetState extends State<WithdrawSheet> {
  final _reason = TextEditingController();
  bool _missing = false;

  @override
  void dispose() {
    _reason.dispose();
    super.dispose();
  }

  void _confirm() {
    final reason = _reason.text.trim();
    if (reason.isEmpty) {
      setState(() => _missing = true);
    } else {
      Navigator.of(context).pop(reason);
    }
  }

  @override
  Widget build(BuildContext context) {
    final l = AppLocalizations.of(context);
    return SafeArea(
      child: SingleChildScrollView(
        padding: EdgeInsets.fromLTRB(
          Space.l,
          0,
          Space.l,
          Space.l + MediaQuery.viewInsetsOf(context).bottom,
        ),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.stretch,
          spacing: Space.m,
          children: [
            Text(
              l.withdrawTitle,
              style: const TextStyle(fontSize: 18, fontWeight: FontWeight.w700),
            ),
            Text(l.withdrawHint),
            FieldNode(
              child: TextField(
                controller: _reason,
                maxLength: 300,
                maxLines: 3,
                minLines: 1,
                buildCounter: (
                  _, {
                  required currentLength,
                  required isFocused,
                  required maxLength,
                }) => null,
                decoration: InputDecoration(
                  labelText: l.withdrawReason,
                  errorText: _missing ? l.withdrawReasonRequired : null,
                ),
              ),
            ),
            PrimaryButton(label: l.withdrawConfirm, onPressed: _confirm),
            OutlineButton(
              label: l.goBack,
              onPressed: () => Navigator.of(context).pop(),
            ),
          ],
        ),
      ),
    );
  }
}
