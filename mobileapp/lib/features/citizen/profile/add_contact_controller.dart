import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/api/api_error.dart';
import '../../../core/config/preferences.dart';
import '../../../core/util/bn_digits.dart';
import '../../../core/widgets/code_step.dart';
import 'profile_repository.dart';

class AddContactState {
  const AddContactState({
    this.contact = '',
    this.sentTo,
    this.busy = false,
    this.error,
  });

  final String contact;

  /// Where the code went; null until one is sent.
  final String? sentTo;
  final bool busy;
  final ApiError? error;
}

/// The second contact of the account: a code goes to it and is typed back.
class AddContactController extends Notifier<AddContactState> {
  CitizenProfileRepository get _repository =>
      ref.read(citizenProfileRepositoryProvider);

  @override
  AddContactState build() => const AddContactState();

  Future<void> sendCode(String contact, {required int resendSeconds}) async {
    if (state.busy) return;
    final typed = contact.trim();
    final before = state.sentTo;
    state = AddContactState(contact: typed, sentTo: before, busy: true);
    try {
      final sentTo = await _repository.sendContactCode(
        typed,
        ref.read(localeProvider).languageCode,
      );
      if (!ref.mounted) return;
      ref.read(resendClockProvider.notifier).start(resendSeconds);
      state = AddContactState(contact: typed, sentTo: sentTo);
    } on ApiError catch (e) {
      if (!ref.mounted) return;
      state = AddContactState(contact: typed, sentTo: before, error: e);
    }
  }

  /// Type another contact.
  void restart() => state = const AddContactState();

  /// True when the contact was added; the profile is read again.
  Future<bool> confirm(String code) async {
    if (state.busy) return false;
    final AddContactState(:contact, :sentTo) = state;
    state = AddContactState(contact: contact, sentTo: sentTo, busy: true);
    try {
      await _repository.confirmContact(contact, toAsciiDigits(code));
      if (!ref.mounted) return false;
      state = const AddContactState();
      ref.invalidate(citizenProfileProvider);
      return true;
    } on ApiError catch (e) {
      if (!ref.mounted) return false;
      state = AddContactState(contact: contact, sentTo: sentTo, error: e);
      return false;
    }
  }
}

final addContactProvider =
    NotifierProvider.autoDispose<AddContactController, AddContactState>(
      AddContactController.new,
    );
