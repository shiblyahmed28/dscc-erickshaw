import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../../core/api/api_error.dart';
import '../../../../core/models/registration_form.dart';
import '../../../../core/widgets/document_picker.dart';
import '../../applications/application_actions.dart';
import '../../applications/applications_repository.dart';
import '../../home/home_repository.dart';
import 'registration_repository.dart';

/// Saves the steps of one draft. After each save the form is read again: the
/// server says what is complete and what is wrong.
class RegistrationController extends Notifier<ActionState> {
  RegistrationController(this.id);

  static const saving = 'save';
  static const submitting = 'submit';
  static String uploading(String key) => 'upload:$key';

  final String id;

  RegistrationRepository get _repository =>
      ref.read(registrationRepositoryProvider);

  @override
  ActionState build() => const ActionState();

  /// True when the server finds the step complete.
  Future<bool> save(String step, Map<String, dynamic> body) async {
    var complete = false;
    final saved = await _run(saving, () async {
      complete = await _repository.save(id, step, body);
    });
    return saved && complete;
  }

  Future<bool> upload(
    RegistrationForm form,
    DocumentSlot slot,
    PickedDocument document,
  ) => _run(uploading(slot.key), () async {
    final fileId = await ref
        .read(applicationsRepositoryProvider)
        .upload(document);
    // a slot for one paper takes the new file in place of the old one
    final kept = [
      for (final item in _items(form))
        if (slot.count > 1 || item['key'] != slot.key) item,
    ];
    await _repository.save(id, 'documents', {
      'receipt_no': '',
      'items': [
        ...kept,
        {'key': slot.key, 'file_id': fileId},
      ],
    });
  });

  Future<bool> removeFile(RegistrationForm form, String fileId) =>
      save('documents', {
        'receipt_no': '',
        'items': [
          for (final item in _items(form))
            if (item['file_id'] != fileId) item,
        ],
      });

  /// Signs the declaration and submits.
  Future<bool> submit() => _run(submitting, () async {
    await _repository.save(id, 'declaration', {'signed': true});
    await _repository.submit(id);
  });

  static List<Map<String, String>> _items(RegistrationForm form) => [
    for (final slot in form.documents)
      for (final fileId in slot.fileIds) {'key': slot.key, 'file_id': fileId},
  ];

  Future<bool> _run(String action, Future<void> Function() call) async {
    if (state.busy) return false;
    state = ActionState(running: action);
    ApiError? error;
    try {
      await call();
      // submitted: there is no form any more
      if (action != submitting && ref.mounted) {
        ref.invalidate(registrationFormProvider(id));
        await ref.read(registrationFormProvider(id).future);
      }
    } on ApiError catch (e) {
      error = e;
    }
    if (!ref.mounted) return error == null;
    state = ActionState(failed: error == null ? null : action, error: error);
    if (error != null) ref.invalidate(registrationFormProvider(id));
    ref.invalidate(myApplicationsProvider);
    ref.invalidate(citizenHomeProvider);
    return error == null;
  }
}

final registrationControllerProvider = NotifierProvider.autoDispose
    .family<RegistrationController, ActionState, String>(
      RegistrationController.new,
    );

/// The silent check of one chassis number.
class ChassisCheck extends AsyncNotifier<ChassisAnswer?> {
  @override
  Future<ChassisAnswer?> build() async => null;

  Future<void> check(String number, String saleCode) async {
    if (state.isLoading) return;
    state = const AsyncLoading();
    final answer = await AsyncValue.guard<ChassisAnswer?>(
      () => ref
          .read(registrationRepositoryProvider)
          .chassis(number.trim(), saleCode.trim()),
    );
    if (ref.mounted) state = answer;
  }

  /// An answer belongs to what was checked: it goes when that changes.
  void clear() {
    if (state.value != null || state.hasError) state = const AsyncData(null);
  }
}

final chassisCheckProvider =
    AsyncNotifierProvider.autoDispose<ChassisCheck, ChassisAnswer?>(
      ChassisCheck.new,
    );
