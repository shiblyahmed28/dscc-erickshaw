import 'scan_result.dart';
import 'server_status.dart';

String _pick(String lang, String bn, String en) {
  final (first, second) = lang == 'bn' ? (bn, en) : (en, bn);
  return first.isNotEmpty ? first : second;
}

String _text(Map<String, dynamic> json, String key) =>
    json[key] as String? ?? '';

List<Map<String, dynamic>> _list(Object? json) => [
  for (final item in (json as List? ?? const []))
    (item as Map).cast<String, dynamic>(),
];

class ProfileAlert {
  const ProfileAlert({
    required this.level,
    required this.textBn,
    required this.textEn,
  });

  /// `red` or `amber`.
  final String level;
  final String textBn;
  final String textEn;

  String text(String lang) => _pick(lang, textBn, textEn);
}

class ProfileLink {
  const ProfileLink(this.type, this.id);

  final ProfileType type;
  final String id;

  String get route => '/o/profile/${type.name}/$id';
}

class ProfileRow {
  const ProfileRow({
    required this.labelBn,
    required this.labelEn,
    required this.valueBn,
    required this.valueEn,
    this.link,
  });

  final String labelBn;
  final String labelEn;
  final String valueBn;
  final String valueEn;
  final ProfileLink? link;

  String label(String lang) => _pick(lang, labelBn, labelEn);
  String value(String lang) => _pick(lang, valueBn, valueEn);
}

class ProfileSection {
  const ProfileSection({
    required this.key,
    required this.titleBn,
    required this.titleEn,
    required this.rows,
  });

  final String key;
  final String titleBn;
  final String titleEn;
  final List<ProfileRow> rows;

  String title(String lang) => _pick(lang, titleBn, titleEn);
}

/// `GET /mobile/profile/<type>/<id>/`: the server decides what is in it.
class Profile {
  const Profile({
    required this.type,
    required this.id,
    required this.titleBn,
    required this.titleEn,
    this.subtitleBn = '',
    this.subtitleEn = '',
    this.photoFileId,
    this.status,
    this.alerts = const [],
    this.sections = const [],
    this.canFileCase = false,
    this.canCheckTags = false,
  });

  final ProfileType type;
  final String id;
  final String titleBn;
  final String titleEn;
  final String subtitleBn;
  final String subtitleEn;
  final String? photoFileId;
  final ServerStatus? status;
  final List<ProfileAlert> alerts;
  final List<ProfileSection> sections;
  final bool canFileCase;

  /// The plate or the chassis has a tag this officer may check.
  final bool canCheckTags;

  String title(String lang) => _pick(lang, titleBn, titleEn);
  String subtitle(String lang) => _pick(lang, subtitleBn, subtitleEn);

  factory Profile.fromJson(Map<String, dynamic> json) => Profile(
    type: ProfileType.values.byName(json['type'] as String),
    id: json['id'] as String,
    titleBn: _text(json, 'title_bn'),
    titleEn: _text(json, 'title_en'),
    subtitleBn: _text(json, 'subtitle_bn'),
    subtitleEn: _text(json, 'subtitle_en'),
    photoFileId: json['photo_file_id'] as String?,
    status: ServerStatus.fromJson(json['status']),
    alerts: [
      for (final a in _list(json['alerts']))
        ProfileAlert(
          level: _text(a, 'level'),
          textBn: _text(a, 'text_bn'),
          textEn: _text(a, 'text_en'),
        ),
    ],
    sections: [
      for (final s in _list(json['sections']))
        ProfileSection(
          key: _text(s, 'key'),
          titleBn: _text(s, 'title_bn'),
          titleEn: _text(s, 'title_en'),
          rows: [
            for (final r in _list(s['rows']))
              ProfileRow(
                labelBn: _text(r, 'label_bn'),
                labelEn: _text(r, 'label_en'),
                valueBn: _text(r, 'value_bn'),
                valueEn: _text(r, 'value_en'),
                link: switch (r['link']) {
                  {'type': final String type, 'id': final String id} =>
                    ProfileLink(ProfileType.values.byName(type), id),
                  _ => null,
                },
              ),
          ],
        ),
    ],
    canFileCase: (json['actions'] as Map?)?['file_case'] == true,
    canCheckTags: (json['actions'] as Map?)?['check_tags'] == true,
  );
}
