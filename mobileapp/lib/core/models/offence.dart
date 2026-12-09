/// `GET /mobile/offences/`: what an officer may file, and for which police
/// division. Amounts are the server's decimal text.
library;

class Offence {
  const Offence({
    required this.code,
    required this.titleBn,
    required this.titleEn,
    required this.fineAmount,
  });

  final String code;
  final String titleBn;
  final String titleEn;
  final String fineAmount;

  String title(String lang) => lang == 'bn' ? titleBn : titleEn;
}

class Division {
  const Division({
    required this.id,
    required this.nameBn,
    required this.nameEn,
  });

  final String id;
  final String nameBn;
  final String nameEn;

  String name(String lang) => lang == 'bn' ? nameBn : nameEn;
}

class CaseOptions {
  const CaseOptions({required this.offences, required this.divisions});

  final List<Offence> offences;
  final List<Division> divisions;

  factory CaseOptions.fromJson(Map<String, dynamic> json) => CaseOptions(
    offences: [
      for (final o in json['offences'] as List)
        Offence(
          code: (o as Map)['offence_code'] as String,
          titleBn: o['title_bn'] as String,
          titleEn: o['title_en'] as String,
          fineAmount: o['fine_amount'] as String,
        ),
    ],
    divisions: [
      for (final d in json['divisions'] as List)
        Division(
          id: (d as Map)['id'] as String,
          nameBn: d['name_bn'] as String,
          nameEn: d['name_en'] as String,
        ),
    ],
  );
}
