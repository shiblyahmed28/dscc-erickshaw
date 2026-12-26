import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../../core/widgets/field_node.dart';
import '../../../core/theme/spacing.dart';
import '../../../core/widgets/alert_banner.dart';
import '../../../core/widgets/buttons.dart';
import '../../../core/widgets/code_step.dart';
import '../../../core/widgets/load_error.dart';
import '../../../core/widgets/loading_view.dart';
import '../../../l10n/app_localizations.dart';
import '../signup/signup_repository.dart';
import 'add_contact_controller.dart';

/// "Add your mobile number" or "add your e-mail": the one the account lacks.
class AddContactCard extends ConsumerStatefulWidget {
  const AddContactCard({super.key, required this.mobile});

  /// The mobile number is missing; otherwise the e-mail.
  final bool mobile;

  @override
  ConsumerState<AddContactCard> createState() => _AddContactCardState();
}

class _AddContactCardState extends ConsumerState<AddContactCard> {
  final _contact = TextEditingController();
  final _code = TextEditingController();

  @override
  void dispose() {
    _contact.dispose();
    _code.dispose();
    super.dispose();
  }

  Future<void> _confirm() async {
    final messenger = ScaffoldMessenger.of(context);
    final added = AppLocalizations.of(context).contactAdded;
    final done = await ref
        .read(addContactProvider.notifier)
        .confirm(_code.text);
    if (done) messenger.showSnackBar(SnackBar(content: Text(added)));
    if (mounted) setState(_code.clear);
  }

  @override
  Widget build(BuildContext context) {
    final l = AppLocalizations.of(context);
    final lang = Localizations.localeOf(context).languageCode;
    final state = ref.watch(addContactProvider);
    ref.watch(resendClockProvider.select((_) => 0)); // keeps the wait running
    final loaded = ref.watch(codeRulesProvider);
    final rules = loaded.value;
    final sentTo = state.sentTo;
    final mobile = widget.mobile;
    final controller = ref.read(addContactProvider.notifier);
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(Space.m),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          spacing: Space.m,
          children: [
            Text(
              mobile ? l.addMobileTitle : l.addEmailTitle,
              style: const TextStyle(fontSize: 15, fontWeight: FontWeight.w700),
            ),
            if (state.error != null)
              AlertBanner(
                message: state.error!.text(l, lang),
                tone: AlertTone.danger,
              ),
            if (rules == null)
              if (loaded.hasError && !loaded.isLoading)
                LoadError(
                  error: loaded.error,
                  onRetry: () => ref.invalidate(codeRulesProvider),
                )
              else
                const LoadingView()
            else if (sentTo == null) ...[
              Text(mobile ? l.addMobileHint : l.addEmailHint),
              FieldNode(
                child: TextField(
                  controller: _contact,
                  keyboardType: mobile
                      ? TextInputType.phone
                      : TextInputType.emailAddress,
                  autocorrect: false,
                  inputFormatters: [LengthLimitingTextInputFormatter(254)],
                  decoration: InputDecoration(
                    labelText: mobile ? l.mobileLabel : l.emailLabel,
                    helperText: mobile ? l.mobileExample : l.emailExample,
                  ),
                  onChanged: (_) => setState(() {}),
                ),
              ),
              OutlineButton(
                label: l.sendCode,
                loading: state.busy,
                onPressed: _contact.text.trim().isEmpty
                    ? null
                    : () => controller.sendCode(
                        _contact.text,
                        resendSeconds: rules.resendSeconds,
                      ),
              ),
            ] else ...[
              CodeStep(
                sentTo: sentTo,
                rules: rules,
                controller: _code,
                onChanged: () => setState(() {}),
                onResend: state.busy
                    ? null
                    : () {
                        setState(_code.clear);
                        controller.sendCode(
                          state.contact,
                          resendSeconds: rules.resendSeconds,
                        );
                      },
              ),
              PrimaryButton(
                label: l.confirm,
                loading: state.busy,
                onPressed: _code.text.length == rules.codeLength
                    ? _confirm
                    : null,
              ),
              TextButton(
                onPressed: state.busy
                    ? null
                    : () {
                        setState(_code.clear);
                        controller.restart();
                      },
                child: Text(l.goBack),
              ),
            ],
          ],
        ),
      ),
    );
  }
}
