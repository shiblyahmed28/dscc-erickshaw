import 'server_status.dart';

String _pick(String lang, String bn, String en) {
  final (first, second) = lang == 'bn' ? (bn, en) : (en, bn);
  return first.isNotEmpty ? first : second;
}

String _text(Map<String, dynamic> json, String key) =>
    json[key] as String? ?? '';

/// One thing to tap: the plate or the chassis chip.
class TagStep {
  const TagStep({
    required this.key,
    required this.titleBn,
    required this.titleEn,
    required this.status,
    required this.canTap,
    this.textBn = '',
    this.textEn = '',
  });

  final String key;
  final String titleBn;
  final String titleEn;
  final ServerStatus status;

  /// False when this vehicle has no such tag.
  final bool canTap;

  /// Why it failed, or what to do.
  final String textBn;
  final String textEn;

  String title(String lang) => _pick(lang, titleBn, titleEn);
  String text(String lang) => _pick(lang, textBn, textEn);
}

/// `GET` and `POST /mobile/vehicles/<id>/tags/`: how far the check got. Every
/// word and every judgement is the server's.
class TagCheck {
  const TagCheck({
    required this.titleBn,
    required this.titleEn,
    required this.level,
    required this.steps,
    this.simulator = false,
    this.canFileCase = false,
  });

  final String titleBn;
  final String titleEn;
  final ServerStatus level;
  final List<TagStep> steps;

  /// The server can make a test tap (never on the live server).
  final bool simulator;
  final bool canFileCase;

  String title(String lang) => _pick(lang, titleBn, titleEn);

  factory TagCheck.fromJson(Map<String, dynamic> json) => TagCheck(
    titleBn: _text(json, 'title_bn'),
    titleEn: _text(json, 'title_en'),
    level: ServerStatus.fromJson(json['level'])!,
    steps: [
      for (final item in json['steps'] as List)
        if ((item as Map).cast<String, dynamic>() case final s)
          TagStep(
            key: s['key'] as String,
            titleBn: _text(s, 'title_bn'),
            titleEn: _text(s, 'title_en'),
            status: ServerStatus.fromJson(s['status'])!,
            canTap: s['can_tap'] == true,
            textBn: _text(s, 'text_bn'),
            textEn: _text(s, 'text_en'),
          ),
    ],
    simulator: json['simulator'] == true,
    canFileCase: json['can_file_case'] == true,
  );
}
