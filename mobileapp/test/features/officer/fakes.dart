/// Server answers of M2.2, shaped as `mobileapp/API.md` says.
Map<String, Object?> caseRow(int n, {String payment = 'UNPAID'}) => {
  'id': 'case-$n',
  'case_number': 'CASE-2026-00000$n',
  'subject_bn': 'ঢাকা দক্ষিণ-খ-০১-০০০$n',
  'subject_en': 'Dhaka South-KHA-01-000$n',
  'offence_bn': 'ফিটনেস ছাড়া চালানো',
  'offence_en': 'Driving without fitness',
  'amount': '500.00',
  'payment': {
    'code': payment,
    'label_bn': payment == 'PAID' ? 'পরিশোধিত' : 'অপরিশোধিত',
    'label_en': payment == 'PAID' ? 'Paid' : 'Unpaid',
    'colour': payment == 'PAID' ? 'green' : 'red',
  },
  'filed_at': '2026-12-25T04:02:00Z',
};

Map<String, Object?> page(List<int> cases, {bool more = false}) => {
  'count': 9,
  'next': more ? 'http://x.test/next' : null,
  'previous': null,
  'results': [for (final n in cases) caseRow(n)],
};

Map<String, Object?> day({int cases = 3}) => {
  'scans_today': 12,
  'cases_today': cases,
  'fines_today': '1500.00',
  'recent_cases': [caseRow(1)],
};
