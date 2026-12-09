import 'server_status.dart';

/// What a QR leads to (`POST /mobile/scan/`).
enum ProfileType {
  vehicle,
  person,
  licence;

  static ProfileType fromTarget(String target) => switch (target) {
    'VEHICLE' => vehicle,
    'OWNER' || 'PERSON' => person,
    'LICENCE' => licence,
    _ => throw FormatException('unknown target: $target'),
  };
}

class ScanSummary {
  const ScanSummary({
    required this.titleBn,
    required this.titleEn,
    this.subtitleBn = '',
    this.subtitleEn = '',
    this.status,
  });

  final String titleBn;
  final String titleEn;
  final String subtitleBn;
  final String subtitleEn;
  final ServerStatus? status;

  String title(String lang) => lang == 'bn' ? titleBn : titleEn;
  String subtitle(String lang) => lang == 'bn' ? subtitleBn : subtitleEn;

  factory ScanSummary.fromJson(Map<String, dynamic> json) => ScanSummary(
    titleBn: json['title_bn'] as String? ?? '',
    titleEn: json['title_en'] as String? ?? '',
    subtitleBn: json['subtitle_bn'] as String? ?? '',
    subtitleEn: json['subtitle_en'] as String? ?? '',
    status: ServerStatus.fromJson(json['status']),
  );
}

class ScanResult {
  const ScanResult({
    required this.type,
    required this.id,
    required this.summary,
  });

  final ProfileType type;
  final String id;
  final ScanSummary summary;

  String get route => '/o/profile/${type.name}/$id';

  factory ScanResult.fromJson(Map<String, dynamic> json) => ScanResult(
    type: ProfileType.fromTarget(json['target_type'] as String),
    id: json['target_id'] as String,
    summary: ScanSummary.fromJson(
      (json['summary'] as Map).cast<String, dynamic>(),
    ),
  );
}
