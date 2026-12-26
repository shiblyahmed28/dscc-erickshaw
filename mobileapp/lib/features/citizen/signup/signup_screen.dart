import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../../core/widgets/field_node.dart';
import '../../../core/api/api_error.dart';
import '../../../core/models/code_rules.dart';
import '../../../core/theme/app_colors.dart';
import '../../../core/theme/app_theme.dart';
import '../../../core/theme/spacing.dart';
import '../../../core/util/bn_digits.dart';
import '../../../core/widgets/alert_banner.dart';
import '../../../core/widgets/app_scaffold.dart';
import '../../../core/widgets/buttons.dart';
import '../../../core/widgets/code_step.dart';
import '../../../core/widgets/load_error.dart';
import '../../../core/widgets/loading_view.dart';
import '../../../core/widgets/progress_dashes.dart';
import '../../../l10n/app_localizations.dart';
import '../../auth/auth_controller.dart';
import '../../auth/auth_notice.dart';
import 'signup_controller.dart';
import 'signup_repository.dart';

/// Mockup 3: a new account in three short steps, then the normal sign-in.
class SignUpScreen extends ConsumerStatefulWidget {
  const SignUpScreen({super.key});

  @override
  ConsumerState<SignUpScreen> createState() => _SignUpScreenState();
}

class _SignUpScreenState extends ConsumerState<SignUpScreen> {
  final _contact = TextEditingController();
  final _code = TextEditingController();
  final _nameBn = TextEditingController();
  final _nameEn = TextEditingController();
  final _password = TextEditingController();
  final _again = TextEditingController();
  bool _checked = false;
  bool _visible = false;

  @override
  void dispose() {
    for (final c in [_contact, _code, _nameBn, _nameEn, _password, _again]) {
      c.dispose();
    }
    super.dispose();
  }

  void _back() {
    if (!ref.read(signUpProvider.notifier).back()) context.go('/role');
  }

  Future<void> _create() async {
    setState(() => _checked = true);
    if (_nameBn.text.trim().isEmpty ||
        _password.text.isEmpty ||
        _password.text != _again.text) {
      return;
    }
    final made = await ref
        .read(signUpProvider.notifier)
        .signUp(
          nameBn: _nameBn.text,
          nameEn: _nameEn.text,
          password: _password.text,
        );
    if (!made || !mounted) return;
    _password.clear();
    _again.clear();
    TextInput.finishAutofillContext();
    await ref.read(authProvider.notifier).signIn();
  }

  @override
  Widget build(BuildContext context) {
    final l = AppLocalizations.of(context);
    final lang = Localizations.localeOf(context).languageCode;
    final state = ref.watch(signUpProvider);
    ref.watch(resendClockProvider.select((_) => 0)); // keeps the wait running
    ref.listen(signUpProvider.select((s) => s.code), (_, code) {
      if (code.isEmpty) _code.clear();
    });
    final loaded = ref.watch(codeRulesProvider);
    final rules = loaded.value;
    final Widget body;
    if (rules == null) {
      body = loaded.hasError && !loaded.isLoading
          ? LoadError(
              error: loaded.error,
              onRetry: () => ref.invalidate(codeRulesProvider),
            )
          : const LoadingView();
    } else {
      body = Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        spacing: Space.m,
        children: [
          if (state.step != SignUpStep.done) ...[
            ProgressDashes(total: 3, current: state.step.index + 1),
            Text(
              l.stepOf(
                localDigits('${state.step.index + 1}', lang),
                localDigits('3', lang),
              ),
              style: const TextStyle(color: AppColors.ink2),
            ),
          ],
          if (state.error != null)
            AlertBanner(
              message: _errorText(state.error!, l, lang),
              tone: AlertTone.danger,
            ),
          ...switch (state.step) {
            SignUpStep.contact => _contactStep(l, state, rules),
            SignUpStep.code => _codeStep(l, state, rules),
            SignUpStep.account => _accountStep(l, lang, state, rules),
            SignUpStep.done => _doneStep(l, lang),
          },
        ],
      );
    }
    return PopScope(
      canPop: false,
      onPopInvokedWithResult: (popped, _) {
        if (!popped) _back();
      },
      child: AppScaffold(title: l.signUpTitle, children: [body]),
    );
  }

  /// The server's sentence, and what it says about single fields.
  static String _errorText(ApiError error, AppLocalizations l, String lang) =>
      [error.text(l, lang), ...error.fields.values.expand((v) => v)].join('\n');

  List<Widget> _contactStep(
    AppLocalizations l,
    SignUpState state,
    CodeRules rules,
  ) {
    final sms = state.channel == CodeChannel.sms;
    final send = _contact.text.trim().isEmpty
        ? null
        : () => ref
              .read(signUpProvider.notifier)
              .sendCode(_contact.text, resendSeconds: rules.resendSeconds);
    return [
      Text(l.channelQuestion, style: screenTitleStyle),
      SegmentedButton<CodeChannel>(
        segments: [
          ButtonSegment(
            value: CodeChannel.sms,
            icon: const Icon(Icons.sms_outlined),
            label: Text(l.channelSms),
          ),
          ButtonSegment(
            value: CodeChannel.email,
            icon: const Icon(Icons.mail_outline),
            label: Text(l.channelEmail),
          ),
        ],
        selected: {state.channel},
        onSelectionChanged: (v) {
          _contact.clear();
          ref.read(signUpProvider.notifier).choose(v.first);
        },
      ),
      FieldNode(
        child: TextField(
          key: ValueKey(state.channel),
          controller: _contact,
          keyboardType: sms ? TextInputType.phone : TextInputType.emailAddress,
          autofillHints: [
            sms ? AutofillHints.telephoneNumber : AutofillHints.email,
          ],
          autocorrect: false,
          inputFormatters: [LengthLimitingTextInputFormatter(254)],
          decoration: InputDecoration(
            labelText: sms ? l.mobileLabel : l.emailLabel,
            helperText: sms ? l.mobileExample : l.emailExample,
          ),
          onChanged: (_) => setState(() {}),
          onSubmitted: (_) => send?.call(),
        ),
      ),
      PrimaryButton(label: l.sendCode, loading: state.busy, onPressed: send),
    ];
  }

  List<Widget> _codeStep(
    AppLocalizations l,
    SignUpState state,
    CodeRules rules,
  ) => [
    Text(l.codeTitle, style: screenTitleStyle),
    CodeStep(
      sentTo: state.sentTo,
      rules: rules,
      controller: _code,
      onChanged: () => setState(() {}),
      onResend: state.busy
          ? null
          : () {
              setState(_code.clear); // the new code replaces this one
              ref
                  .read(signUpProvider.notifier)
                  .sendCode(state.contact, resendSeconds: rules.resendSeconds);
            },
    ),
    PrimaryButton(
      label: l.confirm,
      loading: state.busy,
      onPressed: _code.text.length == rules.codeLength
          ? () => ref.read(signUpProvider.notifier).useCode(_code.text)
          : null,
    ),
  ];

  List<Widget> _accountStep(
    AppLocalizations l,
    String lang,
    SignUpState state,
    CodeRules rules,
  ) => [
    Text(l.accountTitle, style: screenTitleStyle),
    TextField(
      controller: _nameBn,
      autofillHints: const [AutofillHints.name],
      inputFormatters: [LengthLimitingTextInputFormatter(150)],
      decoration: InputDecoration(
        labelText: l.nameBnLabel,
        errorText: _checked && _nameBn.text.trim().isEmpty
            ? l.nameRequired
            : null,
      ),
      onChanged: (_) => setState(() {}),
    ),
    TextField(
      controller: _nameEn,
      inputFormatters: [LengthLimitingTextInputFormatter(150)],
      decoration: InputDecoration(labelText: l.nameEnLabel),
    ),
    _passwordField(
      l,
      _password,
      l.passwordLabel,
      helper: rules.passwordRule(lang),
    ),
    _passwordField(
      l,
      _again,
      l.passwordAgain,
      error: _checked && _again.text != _password.text
          ? l.passwordMismatch
          : null,
    ),
    PrimaryButton(
      label: l.createAccount,
      loading: state.busy,
      onPressed: _create,
    ),
  ];

  Widget _passwordField(
    AppLocalizations l,
    TextEditingController controller,
    String label, {
    String? helper,
    String? error,
  }) => TextField(
    controller: controller,
    obscureText: !_visible,
    autocorrect: false,
    enableSuggestions: false,
    autofillHints: const [AutofillHints.newPassword],
    inputFormatters: [LengthLimitingTextInputFormatter(128)],
    decoration: InputDecoration(
      labelText: label,
      helperText: helper,
      helperMaxLines: 6,
      errorText: error,
      suffixIcon: IconButton(
        tooltip: l.showPassword,
        icon: Icon(_visible ? Icons.visibility_off : Icons.visibility),
        onPressed: () => setState(() => _visible = !_visible),
      ),
    ),
    onChanged: (_) => setState(() {}),
  );

  List<Widget> _doneStep(AppLocalizations l, String lang) {
    final auth = ref.watch(authProvider);
    final notice = authNotice(auth, l, lang);
    return [
      const Icon(Icons.check_circle, size: 72, color: AppColors.green),
      Text(
        l.accountReady,
        textAlign: TextAlign.center,
        style: screenTitleStyle,
      ),
      Text(l.accountReadyHint, textAlign: TextAlign.center),
      if (notice != null) AlertBanner(message: notice),
      PrimaryButton(
        label: l.login,
        icon: Icons.login,
        loading: auth is AuthSigningIn,
        onPressed: ref.read(authProvider.notifier).signIn,
      ),
    ];
  }
}
