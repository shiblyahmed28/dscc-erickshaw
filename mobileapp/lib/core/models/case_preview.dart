/// Who pays and how much, before filing; and the numbers after it.
library;

String _name(Object? person, String lang) {
  if (person is! Map) return '';
  final bn = person['name_bn'] as String? ?? '';
  final en = person['name_en'] as String? ?? '';
  final (first, second) = lang == 'bn' ? (bn, en) : (en, bn);
  return first.isNotEmpty ? first : second;
}

class CaseLine {
  const CaseLine({
    required this.titleBn,
    required this.titleEn,
    required this.amount,
    this.isRepeat = false,
    this.caseNumber = '',
  });

  final String titleBn;
  final String titleEn;
  final String amount;
  final bool isRepeat;
  final String caseNumber;

  String title(String lang) => lang == 'bn' ? titleBn : titleEn;
}

class CasePreview {
  const CasePreview({
    required this.lines,
    required this.total,
    this.payer,
    this.payerRole = '',
    this.informedOwner,
  });

  final List<CaseLine> lines;
  final String total;
  final Map<String, dynamic>? payer;

  /// `OWNER` or `DRIVER`.
  final String payerRole;
  final Map<String, dynamic>? informedOwner;

  String payerName(String lang) => _name(payer, lang);
  String informedOwnerName(String lang) => _name(informedOwner, lang);

  factory CasePreview.fromJson(Map<String, dynamic> json) => CasePreview(
    lines: [
      for (final l in json['lines'] as List)
        CaseLine(
          titleBn: (l as Map)['title_bn'] as String,
          titleEn: l['title_en'] as String,
          amount: l['payable'] as String,
          isRepeat: l['is_repeat'] == true,
        ),
    ],
    total: json['total'] as String,
    payer: (json['payer'] as Map?)?.cast<String, dynamic>(),
    payerRole: json['payer_role'] as String? ?? '',
    informedOwner: (json['informed_owner'] as Map?)?.cast<String, dynamic>(),
  );
}

class CaseResult {
  const CaseResult({required this.cases, required this.total});

  final List<CaseLine> cases;
  final String total;

  factory CaseResult.fromJson(Map<String, dynamic> json) => CaseResult(
    cases: [
      for (final c in json['cases'] as List)
        CaseLine(
          titleBn: (c as Map)['title_bn'] as String,
          titleEn: c['title_en'] as String,
          amount: c['amount'] as String,
          caseNumber: c['case_number'] as String,
        ),
    ],
    total: json['total'] as String,
  );
}
