import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/api/api_error.dart';
import '../../../core/config/preferences.dart';
import '../../../core/util/bn_digits.dart';
import '../../../core/widgets/code_step.dart';
import 'signup_repository.dart';

enum SignUpStep { contact, code, account, done }

class SignUpState {
  const SignUpState({
    this.step = SignUpStep.contact,
    this.channel = CodeChannel.sms,
    this.contact = '',
    this.sentTo = '',
    this.code = '',
    this.busy = false,
    this.error,
  });

  final SignUpStep step;
  final CodeChannel channel;
  final String contact;
  final String sentTo;
  final String code;
  final bool busy;
  final ApiError? error;

  /// The error is about one try: every change drops it.
  SignUpState copyWith({
    SignUpStep? step,
    CodeChannel? channel,
    String? contact,
    String? sentTo,
    String? code,
    bool busy = false,
    ApiError? error,
  }) => SignUpState(
    step: step ?? this.step,
    channel: channel ?? this.channel,
    contact: contact ?? this.contact,
    sentTo: sentTo ?? this.sentTo,
    code: code ?? this.code,
    busy: busy,
    error: error,
  );
}

/// Contact, code, name and password. The server checks the code together with
/// the password, at the last step.
class SignUpController extends Notifier<SignUpState> {
  SignUpRepository get _repository => ref.read(signUpRepositoryProvider);

  @override
  SignUpState build() => const SignUpState();

  void choose(CodeChannel channel) => state = state.copyWith(channel: channel);

  /// Also "send again": the new code replaces the old one.
  Future<void> sendCode(String contact, {required int resendSeconds}) async {
    if (state.busy) return;
    state = state.copyWith(contact: contact.trim(), busy: true);
    try {
      final sentTo = await _repository.sendCode(
        contact: state.contact,
        channel: state.channel,
        lang: ref.read(localeProvider).languageCode,
      );
      if (!ref.mounted) return;
      ref.read(resendClockProvider.notifier).start(resendSeconds);
      state = state.copyWith(step: SignUpStep.code, sentTo: sentTo, code: '');
    } on ApiError catch (e) {
      if (ref.mounted) state = state.copyWith(error: e);
    }
  }

  void useCode(String code) => state = state.copyWith(
    step: SignUpStep.account,
    code: toAsciiDigits(code),
  );

  /// True when the account was made.
  Future<bool> signUp({
    required String nameBn,
    required String nameEn,
    required String password,
  }) async {
    if (state.busy) return false;
    state = state.copyWith(busy: true);
    try {
      await _repository.signUp(
        contact: state.contact,
        channel: state.channel,
        code: state.code,
        password: password,
        nameBn: nameBn.trim(),
        nameEn: nameEn.trim(),
      );
      if (!ref.mounted) return false;
      state = state.copyWith(step: SignUpStep.done, code: '');
      return true;
    } on ApiError catch (e) {
      if (!ref.mounted) return false;
      // a refused code is typed again, or a new one is asked for
      state = e.code == 'OTP_INVALID'
          ? state.copyWith(step: SignUpStep.code, code: '', error: e)
          : state.copyWith(error: e);
      return false;
    }
  }

  /// One step back; false on the first step and after the account is made.
  bool back() {
    if (state.busy) return true;
    switch (state.step) {
      case SignUpStep.code:
        state = state.copyWith(step: SignUpStep.contact);
        return true;
      case SignUpStep.account:
        state = state.copyWith(step: SignUpStep.code);
        return true;
      case SignUpStep.contact || SignUpStep.done:
        return false;
    }
  }
}

final signUpProvider =
    NotifierProvider.autoDispose<SignUpController, SignUpState>(
      SignUpController.new,
    );
