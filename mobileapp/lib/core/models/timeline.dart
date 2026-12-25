import 'bilingual.dart';

/// Something that happened to an application; never an officer's name.
class TimelineEvent {
  const TimelineEvent({
    required this.at,
    required this.title,
    required this.by,
  });

  final String at;
  final Words title;
  final Words by;

  factory TimelineEvent.fromJson(Map<String, dynamic> json) => TimelineEvent(
    at: json['at'] as String,
    title: Words.fromJson(json, 'title'),
    by: Words.fromJson(json, 'by'),
  );
}
