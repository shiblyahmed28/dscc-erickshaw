import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../../core/api/api_error.dart';
import '../../../../core/widgets/document_picker.dart';
import '../../applications/application_actions.dart';
import '../../applications/applications_repository.dart';
import '../../home/home_repository.dart';
import 'licence_repository.dart';

/// Saves the parts of one licence form; after each save the server says what
/// is asked for and what is complete.
class LicenceController extends Notifier<ActionState> {
  LicenceController(this.id);

  static const submitting = 'submit';
  static String saving(String section) => 'save:$section';
  static String uploading(String key) => 'upload:$key';

  final String id;

  LicenceRepository get _repository => ref.read(licenceRepositoryProvider);

  @override
  ActionState build() => const ActionState();

  /// True when the server took the part, complete or not.
  Future<bool> save(String section, Map<String, Object> values) =>
      _run(saving(section), () => _repository.save(id, section, values));

  Future<bool> upload(String key, PickedDocument document) =>
      _run(uploading(key), () async {
        final fileId = await ref
            .read(applicationsRepositoryProvider)
            .upload(document);
        await _repository.attach(id, key, fileId);
      });

  Future<bool> submit() => _run(submitting, () => _repository.submit(id));

  Future<bool> _run(String action, Future<void> Function() call) async {
    if (state.busy) return false;
    state = ActionState(running: action);
    ApiError? error;
    try {
      await call();
      // submitted: there is no form any more
      if (action != submitting && ref.mounted) {
        ref.invalidate(licenceFormProvider(id));
        await ref.read(licenceFormProvider(id).future);
      }
    } on ApiError catch (e) {
      error = e;
    }
    if (!ref.mounted) return error == null;
    state = ActionState(failed: error == null ? null : action, error: error);
    ref.invalidate(myApplicationsProvider);
    ref.invalidate(citizenHomeProvider);
    return error == null;
  }
}

final licenceControllerProvider = NotifierProvider.autoDispose
    .family<LicenceController, ActionState, String>(LicenceController.new);
