/// Server answers of M3.3, shaped as `mobileapp/API.md` says.
Map<String, Object?> bill({
  bool canPay = true,
  bool overdue = false,
  String note = '',
}) => {
  'id': 'inv-1',
  'invoice_no': 'INV-2026-000007',
  'title_bn': 'ফিটনেস পরিদর্শন ফি',
  'title_en': 'Fitness inspection fee',
  'reference': 'APP-2026-000123',
  'amount': '1150.00',
  'due_date': '2026-12-30',
  'is_overdue': overdue,
  'can_pay': canPay,
  'note_bn': note,
  'note_en': note,
};

Map<String, Object?> payment(
  String status, {
  bool open = false,
  bool paid = false,
}) => {
  'payment_no': 'PAY-1',
  'invoice_no': 'INV-2026-000007',
  'title_bn': 'ফিটনেস পরিদর্শন ফি',
  'title_en': 'Fitness inspection fee',
  'amount': '1150.00',
  'at': '2026-12-25T04:00:00Z',
  'channel_bn': 'বিকাশ',
  'channel_en': 'bKash',
  'status_bn': status,
  'status_en': status,
  'colour': paid ? 'green' : 'amber',
  'is_open': open,
  'is_paid': paid,
  'outcome_bn': status,
  'outcome_en': status,
  'text_bn': 'ফলের কথা',
  'text_en': 'About the result',
  'has_receipt': paid,
};

Map<String, Object?> fine({Object? invoice, String note = ''}) => {
  'case_no': 'CASE-2026-0009',
  'offence_bn': 'অতিরিক্ত গতি',
  'offence_en': 'Overspeeding',
  'about_bn': 'ঢাকা দক্ষিণ-খ-০১-০০০১০',
  'about_en': 'Dhaka South-KHA-01-00010',
  'place': 'গুলিস্তান',
  'at': '2026-12-24T04:00:00Z',
  'amount': '1000.00',
  'status_bn': 'দায়ের করা',
  'status_en': 'Filed',
  'colour': 'amber',
  'note_bn': note,
  'note_en': note,
  'bill': invoice,
  'payment_no': '',
};

Map<String, Object?> payments({
  List<Object?> due = const [],
  List<Object?> paid = const [],
  List<Object?> fines = const [],
}) => {
  // not the sum of the bills: the app must show the server's own number
  'total_due': '2222.00',
  'due': due,
  'paid': paid,
  'fines': fines,
};

Map<String, Object?> billDetail({bool canPay = true, String note = ''}) => {
  ...bill(canPay: canPay, note: note),
  'payee_bn': 'সরকারি কোষাগার',
  'payee_en': 'Government treasury',
  'lines': [
    {'label_bn': 'ফিটনেস ফি', 'label_en': 'Fitness fee', 'amount': '1000.00'},
    {'label_bn': 'ভ্যাট', 'label_en': 'VAT', 'amount': '150.00'},
  ],
  'channels': [
    if (canPay) ...[
      {
        'code': 'BKASH',
        'name_bn': 'বিকাশ',
        'name_en': 'bKash',
        'online': true,
        'how_bn': '',
        'how_en': '',
      },
      {
        'code': 'COUNTER',
        'name_bn': 'কাউন্টারে',
        'name_en': 'Over the counter',
        'online': false,
        'how_bn': 'কাউন্টারে চালান নম্বর জানান।',
        'how_en': 'Tell the counter the invoice number.',
      },
    ],
  ],
  'bank_slip': canPay ? '/dues/inv-1/pay' : '',
};
