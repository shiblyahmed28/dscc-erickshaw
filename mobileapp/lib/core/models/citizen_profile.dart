/// The citizen's own person record, as the server sends it.
class PersonDetails {
  const PersonDetails({
    required this.nameBn,
    this.nameEn = '',
    this.fatherName = '',
    this.motherName = '',
    this.dateOfBirth = '',
    this.gender = '',
    this.nid = '',
    this.mobile = '',
    this.email = '',
    this.occupation = '',
    this.presentAddress = '',
    this.permanentAddress = '',
  });

  final String nameBn;
  final String nameEn;
  final String fatherName;
  final String motherName;
  final String dateOfBirth;
  final String gender;
  final String nid;
  final String mobile;
  final String email;
  final String occupation;
  final String presentAddress;
  final String permanentAddress;

  factory PersonDetails.fromJson(Map<String, dynamic> json) {
    String text(String key) => json[key] as String? ?? '';
    return PersonDetails(
      nameBn: text('name_bn'),
      nameEn: text('name_en'),
      fatherName: text('father_name'),
      motherName: text('mother_name'),
      dateOfBirth: text('date_of_birth'),
      gender: text('gender'),
      nid: text('nid'),
      mobile: text('mobile'),
      email: text('email'),
      occupation: text('occupation'),
      presentAddress: text('present_address'),
      permanentAddress: text('permanent_address'),
    );
  }
}

/// `GET /citizen/me/` with the contacts of `GET /iam/me/`.
class CitizenProfile {
  const CitizenProfile({
    required this.verified,
    required this.identityLocked,
    required this.hasEmail,
    required this.hasMobile,
    this.person,
  });

  final bool verified;

  /// An application was submitted: only the office can change the identity.
  final bool identityLocked;
  final bool hasEmail;
  final bool hasMobile;

  /// Null until the citizen has given their NID and details.
  final PersonDetails? person;

  factory CitizenProfile.fromJson(
    Map<String, dynamic> me,
    Map<String, dynamic> account,
  ) {
    final contacts = account['contacts'] as Map<String, dynamic>? ?? const {};
    final person = me['profile'] as Map<String, dynamic>?;
    return CitizenProfile(
      verified: me['link_verified'] == true,
      identityLocked: me['identity_locked'] == true,
      hasEmail: contacts['email'] == true,
      hasMobile: contacts['mobile'] == true,
      person: person == null ? null : PersonDetails.fromJson(person),
    );
  }
}
