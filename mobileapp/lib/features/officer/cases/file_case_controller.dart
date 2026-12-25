import 'dart:math';

import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:image_picker/image_picker.dart';

import '../../../core/api/api_error.dart';
import '../../../core/models/case_preview.dart';
import '../../../core/models/scan_result.dart';
import '../home/dashboard_repository.dart';
import 'case_list_controller.dart';
import 'cases_repository.dart';

const maxCasePhotos = 3;

/// Takes one photo with the camera; null when the officer backs out.
final photoTakerProvider = Provider<Future<CasePhoto?> Function()>(
  (ref) => () async {
    final taken = await ImagePicker().pickImage(
      source: ImageSource.camera,
      imageQuality: 70,
      maxWidth: 2000,
    );
    if (taken == null) return null;
    return CasePhoto(taken.name, await taken.readAsBytes());
  },
);

/// One key per form: sending the same form again cannot file twice.
String newFilingKey() {
  final random = Random.secure();
  return List.generate(
    16,
    (_) => random.nextInt(256).toRadixString(16).padLeft(2, '0'),
  ).join();
}

class FileCaseState {
  const FileCaseState({
    required this.key,
    this.codes = const {},
    this.divisionId,
    this.photos = const [],
    this.busy = false,
    this.missing = const {},
    this.error,
    this.cameraFailure,
  });

  final String key;
  final Set<String> codes;
  final String? divisionId;
  final List<CasePhoto> photos;
  final bool busy;

  /// Fields to point at: `offence`, `division`, `place`.
  final Set<String> missing;
  final ApiError? error;

  /// The camera plugin's code when the last photo could not be taken.
  final String? cameraFailure;

  FileCaseState copyWith({
    Set<String>? codes,
    String? divisionId,
    List<CasePhoto>? photos,
    bool? busy,
    Set<String>? missing,
    ApiError? error,
    String? cameraFailure,
  }) => FileCaseState(
    key: key,
    codes: codes ?? this.codes,
    divisionId: divisionId ?? this.divisionId,
    photos: photos ?? this.photos,
    busy: busy ?? this.busy,
    missing: missing ?? this.missing,
    // an error lasts until the next change
    error: error,
    cameraFailure: cameraFailure,
  );
}

typedef CaseTarget = (ProfileType, String);

class FileCaseController extends Notifier<FileCaseState> {
  FileCaseController(this.target);

  final CaseTarget target;
  String place = '';
  String note = '';

  @override
  FileCaseState build() => FileCaseState(key: newFilingKey());

  void toggle(String code) {
    final codes = {...state.codes};
    if (!codes.remove(code)) codes.add(code);
    state = state.copyWith(codes: codes, missing: const {});
  }

  void setDivision(String id) =>
      state = state.copyWith(divisionId: id, missing: const {});

  Future<void> addPhoto() async {
    if (state.photos.length >= maxCasePhotos) return;
    final CasePhoto? photo;
    try {
      photo = await ref.read(photoTakerProvider)();
    } on PlatformException catch (e) {
      if (ref.mounted) state = state.copyWith(cameraFailure: e.code);
      return;
    }
    if (photo == null || !ref.mounted) return;
    state = state.copyWith(photos: [...state.photos, photo]);
  }

  void removePhoto(int index) =>
      state = state.copyWith(photos: [...state.photos]..removeAt(index));

  /// The preview to confirm, or null: something is missing or was refused.
  Future<CasePreview?> preview() async {
    if (state.busy) return null;
    final missing = {
      if (state.codes.isEmpty) 'offence',
      if (state.divisionId == null) 'division',
      if (place.trim().isEmpty) 'place',
    };
    if (missing.isNotEmpty) {
      state = state.copyWith(missing: missing);
      return null;
    }
    return _run(
      () => ref
          .read(casesRepositoryProvider)
          .preview(target.$1, target.$2, state.codes.toList()),
    );
  }

  Future<CaseResult?> submit() async {
    if (state.busy || state.divisionId == null) return null;
    final result = await _run(
      () => ref
          .read(casesRepositoryProvider)
          .file(
            type: target.$1,
            id: target.$2,
            codes: state.codes.toList(),
            divisionId: state.divisionId!,
            place: place.trim(),
            note: note.trim(),
            photos: state.photos,
            key: state.key,
          ),
    );
    if (result != null && ref.mounted) {
      // the home numbers and the case list now miss this case
      ref.invalidate(dashboardProvider);
      ref.invalidate(caseListProvider);
    }
    return result;
  }

  Future<T?> _run<T>(Future<T> Function() call) async {
    state = state.copyWith(busy: true, missing: const {});
    try {
      final value = await call();
      if (ref.mounted) state = state.copyWith(busy: false);
      return value;
    } on ApiError catch (e) {
      if (ref.mounted) state = state.copyWith(busy: false, error: e);
      return null;
    }
  }
}

final fileCaseProvider = NotifierProvider.autoDispose
    .family<FileCaseController, FileCaseState, CaseTarget>(
      FileCaseController.new,
    );
