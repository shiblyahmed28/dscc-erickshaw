import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/api/api_error.dart';
import '../../../core/widgets/document_picker.dart';
import '../home/home_repository.dart';
import 'applications_repository.dart';

/// What is on its way, and why the last thing was refused.
class ActionState {
  const ActionState({this.running, this.failed, this.error});

  /// The action on its way (`answer:<id>`, `document`, `booking` …).
  final String? running;

  /// The action [error] belongs to, so that its own card shows it.
  final String? failed;
  final ApiError? error;

  bool get busy => running != null;
  ApiError? errorOf(String action) => failed == action ? error : null;
}

/// The citizen's actions on one application. After each, the server is asked
/// for the new state: the app never guesses the next step.
class ApplicationActions extends Notifier<ActionState> {
  ApplicationActions(this.id);

  static const document = 'document';
  static const resubmitting = 'resubmit';
  static const withdrawing = 'withdraw';
  static const booking = 'booking';
  static String answering(String questionId) => 'answer:$questionId';

  final String id;

  ApplicationsRepository get _repository =>
      ref.read(applicationsRepositoryProvider);

  @override
  ActionState build() => const ActionState();

  /// The id of the uploaded file, or null when it was refused.
  Future<String?> attach(String questionId, PickedDocument document) async {
    String? fileId;
    await _run(answering(questionId), () async {
      fileId = await _repository.upload(document);
    }, refresh: false);
    return fileId;
  }

  Future<bool> answer(String questionId, String text, List<String> fileIds) =>
      _run(
        answering(questionId),
        () => _repository.answer(id, questionId, text.trim(), fileIds),
      );

  Future<bool> addDocument(String type, PickedDocument picked) =>
      _run(document, () async {
        final fileId = await _repository.upload(picked);
        await _repository.addDocument(id, type, fileId);
      });

  Future<bool> resubmit(String note) =>
      _run(resubmitting, () => _repository.resubmit(id, note.trim()));

  Future<bool> withdraw(String reason, {required bool licence}) => _run(
    withdrawing,
    () => _repository.withdraw(id, reason.trim(), licence: licence),
  );

  Future<bool> bookSlot(String slotId) =>
      _run(booking, () => _repository.bookSlot(id, slotId));

  Future<bool> proposeDates(List<String> dates, String note) =>
      _run(booking, () => _repository.proposeDates(id, dates, note.trim()));

  Future<bool> cancelBooking() =>
      _run(booking, () => _repository.cancelBooking(id));

  Future<bool> _run(
    String action,
    Future<void> Function() call, {
    bool refresh = true,
  }) async {
    if (state.busy) return false;
    state = ActionState(running: action);
    ApiError? error;
    try {
      await call();
    } on ApiError catch (e) {
      error = e;
    }
    if (!ref.mounted) return error == null;
    state = ActionState(failed: error == null ? null : action, error: error);
    // also after a refusal: it usually means the page was out of date
    if (refresh) {
      ref.invalidate(applicationDetailProvider(id));
      ref.invalidate(bookingOptionsProvider(id));
      ref.invalidate(myApplicationsProvider);
      ref.invalidate(citizenHomeProvider);
    }
    return error == null;
  }
}

final applicationActionsProvider = NotifierProvider.autoDispose
    .family<ApplicationActions, ActionState, String>(ApplicationActions.new);
