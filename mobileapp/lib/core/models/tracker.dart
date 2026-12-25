import 'bilingual.dart';

/// Where a step stands, as the server says it; an unknown word is "to come".
enum StepProgress { done, current, failed, pending }

/// One step of an application.
class TrackerStep {
  const TrackerStep({required this.name, required this.progress, this.date});

  final Words name;
  final StepProgress progress;

  /// The day it was done, or began.
  final String? date;

  factory TrackerStep.fromJson(Map<String, dynamic> json) => TrackerStep(
    name: Words.fromJson(json, 'name'),
    progress: StepProgress.values.firstWhere(
      (p) => p.name.toUpperCase() == json['progress'],
      orElse: () => StepProgress.pending,
    ),
    date: json['date'] as String?,
  );
}
