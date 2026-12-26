import 'dart:async';

import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import 'field_node.dart';
import '../../l10n/app_localizations.dart';
import '../models/code_rules.dart';
import '../theme/app_colors.dart';
import '../theme/spacing.dart';
import '../util/bn_digits.dart';
import 'alert_banner.dart';

/// Seconds until a new code may be asked for; the wait is the server's.
class ResendClock extends Notifier<int> {
  Timer? _timer;

  @override
  int build() {
    ref.onDispose(() => _timer?.cancel());
    return 0;
  }

  void start(int seconds) {
    _timer?.cancel();
    state = seconds;
    _timer = Timer.periodic(const Duration(seconds: 1), (timer) {
      state = state - 1;
      if (state <= 0) timer.cancel();
    });
  }
}

/// One code is asked for at a time, so sign-up and "add contact" share it.
final resendClockProvider = NotifierProvider.autoDispose<ResendClock, int>(
  ResendClock.new,
);

/// Mockup 3: where the code went, its boxes, the wait and "send again".
class CodeStep extends ConsumerWidget {
  const CodeStep({
    super.key,
    required this.sentTo,
    required this.rules,
    required this.controller,
    required this.onResend,
    this.onChanged,
  });

  final String sentTo;
  final CodeRules rules;
  final TextEditingController controller;

  /// Null while a request is on its way.
  final VoidCallback? onResend;
  final VoidCallback? onChanged;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l = AppLocalizations.of(context);
    final lang = Localizations.localeOf(context).languageCode;
    final wait = ref.watch(resendClockProvider);
    final clock = '${wait ~/ 60}:${(wait % 60).toString().padLeft(2, '0')}';
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      spacing: Space.m,
      children: [
        // an email address keeps its digits: with others it is another address
        Text(
          l.codeSentTo(
            sentTo.contains('@') ? sentTo : localDigits(sentTo, lang),
          ),
        ),
        CodeField(
          length: rules.codeLength,
          controller: controller,
          onChanged: onChanged,
        ),
        Text(
          l.codeValid(localDigits('${rules.validMinutes}', lang)),
          textAlign: TextAlign.center,
          style: const TextStyle(color: AppColors.ink2),
        ),
        TextButton(
          onPressed: wait > 0 ? null : onResend,
          child: Text(
            wait > 0 ? l.resendIn(localDigits(clock, lang)) : l.resendCode,
          ),
        ),
        AlertBanner(message: l.codeWarning),
      ],
    );
  }
}

/// A box for each digit, over one ordinary text field, so that pasting, the
/// keyboard's code suggestion and screen readers all work.
class CodeField extends StatefulWidget {
  const CodeField({
    super.key,
    required this.length,
    required this.controller,
    this.onChanged,
  });

  final int length;
  final TextEditingController controller;
  final VoidCallback? onChanged;

  @override
  State<CodeField> createState() => _CodeFieldState();
}

class _CodeFieldState extends State<CodeField> {
  @override
  Widget build(BuildContext context) {
    final l = AppLocalizations.of(context);
    final lang = Localizations.localeOf(context).languageCode;
    final code = widget.controller.text;
    return Stack(
      alignment: Alignment.center,
      children: [
        ExcludeSemantics(
          child: Row(
            spacing: Space.s,
            children: [
              for (var i = 0; i < widget.length; i++)
                Expanded(
                  child: Container(
                    height: 56,
                    alignment: Alignment.center,
                    decoration: BoxDecoration(
                      color: AppColors.card,
                      borderRadius: BorderRadius.circular(Radii.button),
                      border: Border.all(
                        color: i < code.length
                            ? AppColors.green
                            : AppColors.line,
                        width: 1.5,
                      ),
                    ),
                    child: FittedBox(
                      child: Text(
                        i < code.length
                            ? localDigits(toAsciiDigits(code[i]), lang)
                            : '',
                        style: const TextStyle(
                          fontSize: 22,
                          fontWeight: FontWeight.w700,
                        ),
                      ),
                    ),
                  ),
                ),
            ],
          ),
        ),
        Positioned.fill(
          child: Opacity(
            opacity: 0,
            alwaysIncludeSemantics: true,
            child: FieldNode(
              child: TextField(
                controller: widget.controller,
                keyboardType: TextInputType.number,
                autofocus: true,
                enableInteractiveSelection: true,
                autofillHints: const [AutofillHints.oneTimeCode],
                inputFormatters: [
                  FilteringTextInputFormatter.allow(RegExp('[0-9০-৯]')),
                  LengthLimitingTextInputFormatter(widget.length),
                ],
                decoration: InputDecoration(
                  labelText: l.codeLabel(localDigits('${widget.length}', lang)),
                ),
                onChanged: (_) {
                  setState(() {});
                  widget.onChanged?.call();
                },
              ),
            ),
          ),
        ),
      ],
    );
  }
}
