/// A status the server names and colours; the app only shows it.
class ServerStatus {
  const ServerStatus({
    required this.code,
    required this.labelBn,
    required this.labelEn,
    this.colour,
  });

  final String code;
  final String labelBn;
  final String labelEn;
  final String? colour;

  String label(String lang) => lang == 'bn' ? labelBn : labelEn;

  static ServerStatus? fromJson(Object? json) => json is! Map
      ? null
      : ServerStatus(
          code: json['code'] as String,
          labelBn: json['label_bn'] as String? ?? '',
          labelEn: json['label_en'] as String? ?? '',
          colour: json['colour'] as String?,
        );
}
