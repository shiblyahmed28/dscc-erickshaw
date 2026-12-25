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

/// One case of a list: number, subject, offence, amount and payment.
class CaseRow {
  const CaseRow({
    required this.id,
    required this.caseNumber,
    this.subjectBn = '',
    this.subjectEn = '',
    this.offenceBn = '',
    this.offenceEn = '',
    required this.amount,
    this.payment,
    required this.filedAt,
  });

  final String id;
  final String caseNumber;
  final String subjectBn;
  final String subjectEn;
  final String offenceBn;
  final String offenceEn;

  /// The server's decimal text.
  final String amount;
  final ServerStatus? payment;
  final String filedAt;

  String subject(String lang) => _pick(lang, subjectBn, subjectEn);
  String offence(String lang) => _pick(lang, offenceBn, offenceEn);

  factory CaseRow.fromJson(Map<String, dynamic> json) => CaseRow(
    id: json['id'] as String,
    caseNumber: json['case_number'] as String,
    subjectBn: _text(json, 'subject_bn'),
    subjectEn: _text(json, 'subject_en'),
    offenceBn: _text(json, 'offence_bn'),
    offenceEn: _text(json, 'offence_en'),
    amount: json['amount'] as String,
    payment: ServerStatus.fromJson(json['payment']),
    filedAt: json['filed_at'] as String,
  );
}

/// `GET /mobile/cases/`: one page.
class CasePage {
  const CasePage({required this.rows, required this.hasMore});

  final List<CaseRow> rows;
  final bool hasMore;

  factory CasePage.fromJson(Map<String, dynamic> json) => CasePage(
    rows: [for (final r in _list(json['results'])) CaseRow.fromJson(r)],
    hasMore: json['next'] != null,
  );
}

/// `GET /mobile/cases/<id>/`.
class CaseDetail {
  const CaseDetail({
    required this.row,
    this.statusBn = '',
    this.statusEn = '',
    this.place = '',
    this.note = '',
    this.isRepeat = false,
    this.divisionBn = '',
    this.divisionEn = '',
    this.payerBn = '',
    this.payerEn = '',
    this.dueDate,
    this.photoIds = const [],
  });

  final CaseRow row;
  final String statusBn;
  final String statusEn;
  final String place;
  final String note;
  final bool isRepeat;
  final String divisionBn;
  final String divisionEn;
  final String payerBn;
  final String payerEn;
  final String? dueDate;
  final List<String> photoIds;

  String status(String lang) => _pick(lang, statusBn, statusEn);
  String division(String lang) => _pick(lang, divisionBn, divisionEn);
  String payer(String lang) => _pick(lang, payerBn, payerEn);

  factory CaseDetail.fromJson(Map<String, dynamic> json) => CaseDetail(
    row: CaseRow.fromJson(json),
    statusBn: _text(json, 'status_bn'),
    statusEn: _text(json, 'status_en'),
    place: _text(json, 'place'),
    note: _text(json, 'note'),
    isRepeat: json['is_repeat'] == true,
    divisionBn: _text(json, 'division_bn'),
    divisionEn: _text(json, 'division_en'),
    payerBn: _text(json, 'payer_bn'),
    payerEn: _text(json, 'payer_en'),
    dueDate: json['due_date'] as String?,
    photoIds: [for (final id in (json['photo_ids'] as List? ?? [])) '$id'],
  );
}

/// `GET /mobile/dashboard/`: the officer's own day.
class OfficerDay {
  const OfficerDay({
    required this.scans,
    required this.cases,
    required this.fines,
    this.recentCases = const [],
  });

  final int scans;
  final int cases;
  final String fines;
  final List<CaseRow> recentCases;

  factory OfficerDay.fromJson(Map<String, dynamic> json) => OfficerDay(
    scans: json['scans_today'] as int,
    cases: json['cases_today'] as int,
    fines: json['fines_today'] as String,
    recentCases: [
      for (final r in _list(json['recent_cases'])) CaseRow.fromJson(r),
    ],
  );
}

class SearchHit {
  const SearchHit({
    required this.type,
    required this.id,
    required this.titleBn,
    required this.titleEn,
    this.subtitle = '',
  });

  final ProfileType type;
  final String id;
  final String titleBn;
  final String titleEn;
  final String subtitle;

  String get route => '/o/profile/${type.name}/$id';
  String title(String lang) => _pick(lang, titleBn, titleEn);

  factory SearchHit.fromJson(Map<String, dynamic> json) => SearchHit(
    type: ProfileType.values.byName(json['type'] as String),
    id: json['id'] as String,
    titleBn: _text(json, 'title_bn'),
    titleEn: _text(json, 'title_en'),
    subtitle: _text(json, 'subtitle'),
  );
}

/// `POST /mobile/search/`: what the server took the text for, and the finds.
class SearchAnswer {
  const SearchAnswer({required this.kind, required this.hits});

  /// `nid`, `mobile`, `registration`, `licence` or `text`.
  final String kind;
  final List<SearchHit> hits;

  factory SearchAnswer.fromJson(Map<String, dynamic> json) => SearchAnswer(
    kind: _text(json, 'kind'),
    hits: [for (final r in _list(json['results'])) SearchHit.fromJson(r)],
  );
}

/// An open task of `GET /mobile/tasks/`; it is done in the web portal.
class OfficerTask {
  const OfficerTask({
    required this.id,
    required this.titleBn,
    required this.titleEn,
    required this.applicationNo,
    this.dueOn,
    this.overdue = false,
    this.mine = false,
    required this.webUrl,
  });

  final String id;
  final String titleBn;
  final String titleEn;
  final String applicationNo;
  final String? dueOn;
  final bool overdue;
  final bool mine;
  final String webUrl;

  String title(String lang) => _pick(lang, titleBn, titleEn);

  factory OfficerTask.fromJson(Map<String, dynamic> json) => OfficerTask(
    id: json['id'] as String,
    titleBn: _text(json, 'title_bn'),
    titleEn: _text(json, 'title_en'),
    applicationNo: _text(json, 'application_no'),
    dueOn: json['due_on'] as String?,
    overdue: json['overdue'] == true,
    mine: json['mine'] == true,
    webUrl: _text(json, 'web_url'),
  );
}
