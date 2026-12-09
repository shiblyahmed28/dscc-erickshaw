/// `GET /mobile/me/` (M0.3).
class Me {
  const Me({
    required this.userType,
    required this.id,
    this.nameBn = '',
    this.nameEn = '',
    this.designationBn = '',
    this.designationEn = '',
    this.organisationKind,
    this.organisationBn = '',
    this.organisationEn = '',
    this.roles = const [],
    this.flags = const MeFlags(),
  });

  final String userType;
  final String id;
  final String nameBn;
  final String nameEn;
  final String designationBn;
  final String designationEn;
  final String? organisationKind;
  final String organisationBn;
  final String organisationEn;
  final List<String> roles;
  final MeFlags flags;

  bool get isStaff => userType == 'STAFF';

  /// The name in the chosen language, else the other one.
  String name(String lang) => _pick(lang, nameBn, nameEn);

  String designation(String lang) => _pick(lang, designationBn, designationEn);

  String organisation(String lang) =>
      _pick(lang, organisationBn, organisationEn);

  static String _pick(String lang, String bn, String en) {
    final (first, second) = lang == 'bn' ? (bn, en) : (en, bn);
    return first.isNotEmpty ? first : second;
  }

  factory Me.fromJson(Map<String, dynamic> json) {
    final organisation = json['organisation'] as Map<String, dynamic>?;
    return Me(
      userType: json['user_type'] as String,
      id: json['id'] as String,
      nameBn: json['name_bn'] as String? ?? '',
      nameEn: json['name_en'] as String? ?? '',
      designationBn: json['designation_bn'] as String? ?? '',
      designationEn: json['designation_en'] as String? ?? '',
      organisationKind: organisation?['kind'] as String?,
      organisationBn: organisation?['name_bn'] as String? ?? '',
      organisationEn: organisation?['name_en'] as String? ?? '',
      roles: [
        for (final role in (json['roles'] as List? ?? const []))
          (role as Map)['code'] as String,
      ],
      flags: MeFlags.fromJson(
        json['flags'] as Map<String, dynamic>? ?? const {},
      ),
    );
  }
}

/// What the app may offer; the server checks again on every call.
class MeFlags {
  const MeFlags({
    this.canScan = false,
    this.canFileCase = false,
    this.canSearch = false,
    this.canViewTasks = false,
  });

  final bool canScan;
  final bool canFileCase;
  final bool canSearch;
  final bool canViewTasks;

  factory MeFlags.fromJson(Map<String, dynamic> json) => MeFlags(
    canScan: json['can_scan'] == true,
    canFileCase: json['can_file_case'] == true,
    canSearch: json['can_search'] == true,
    canViewTasks: json['can_view_tasks'] == true,
  );
}
