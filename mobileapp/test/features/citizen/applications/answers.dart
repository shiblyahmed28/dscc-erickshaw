import '../fakes.dart';

/// Server answers of M3.2, shaped as `mobileapp/API.md` says.
const app = 'citizen/my-applications/app-1/';
const actions = 'citizen/applications/app-1/';

Map<String, Object?> row({
  String id = 'app-1',
  bool finished = false,
  Object? next,
  String colour = 'amber',
  String target = '/applications/app-1',
}) => {
  'id': id,
  'application_no': 'APP-2026-000123',
  'service_bn': 'নতুন নিবন্ধন',
  'service_en': 'New registration',
  'status_bn': finished ? 'সংগৃহীত' : 'ফিটনেস ফি বাকি',
  'status_en': finished ? 'Collected' : 'Fitness fee due',
  'colour': colour,
  'finished': finished,
  'subject': 'DSCC-CH-0001',
  'next_step': next ?? todo(),
  'target': target,
};

/// A next step the office works on: words, and no button.
Map<String, Object?> get waiting => {
  ...todo(code: 'WAIT_DSCC', button: null),
  'title_bn': 'কার্যালয় যাচাই করছে',
  'amount': null,
  'due_at': null,
};

Map<String, Object?> detail({
  Object? next,
  bool resubmit = false,
  bool withdraw = false,
  bool booking = false,
  List<Object?> questions = const [],
  String reason = '',
  int maxMb = 10,
}) => {
  ...row(next: next),
  'waiting_for_bn': 'পুলিশ',
  'waiting_for_en': 'the police',
  'waiting_since': '2026-12-24T04:00:00Z',
  'steps': [
    step('আবেদন ফরম', 'DONE', '2026-12-20T04:00:00Z'),
    step('ফিটনেস পরিদর্শন', 'FAILED', '2026-12-22'),
    step('নথি যাচাই', 'CURRENT', '2026-12-24'),
    step('নিবন্ধন', 'PENDING', null),
  ],
  'events': [
    {
      'at': '2026-12-20T04:00:00Z',
      'title_bn': 'আবেদন শুরু হয়েছে',
      'title_en': 'Application started',
      'by_bn': 'আপনি',
      'by_en': 'You',
    },
  ],
  'documents': [
    {
      'file_id': 'f-1',
      'name_bn': 'এনআইডি কপি',
      'name_en': 'NID copy',
      'status_bn': 'যাচাইকৃত',
      'status_en': 'Checked',
      'colour': 'green',
    },
  ],
  'questions': questions,
  'return_reason': reason,
  'can_resubmit': resubmit,
  'can_withdraw': withdraw,
  'has_booking': booking,
  'document_types': [
    {'code': 'NID_COPY', 'label_bn': 'এনআইডি কপি', 'label_en': 'NID copy'},
    {'code': 'PHOTO', 'label_bn': 'ছবি', 'label_en': 'Photo'},
  ],
  'upload': {
    'max_mb': maxMb,
    'extensions': ['pdf', 'jpg'],
  },
};

Map<String, Object?> step(String name, String progress, String? date) => {
  'name_bn': name,
  'name_en': name,
  'progress': progress,
  'date': date,
};

const question = {'id': 'q-1', 'question': 'গ্যারেজের ঠিকানা কী?'};

Map<String, Object?> slot(String id, String date, String start) => {
  'id': id,
  'date': date,
  'start_time': '$start:00',
  'end_time': '12:00:00',
  'place_name_bn': 'লালবাগ মাঠ',
  'place_name_en': 'Lalbagh field',
};

Map<String, Object?> booking({
  bool pick = false,
  bool propose = false,
  bool cancel = false,
  List<Object?> slots = const [],
  Object? made,
  String notice = '',
}) => {
  'division_name_bn': 'লালবাগ',
  'division_name_en': 'Lalbagh',
  'can_pick': pick,
  'can_propose': propose,
  'can_cancel': cancel,
  'max_dates': 2,
  'slots': slots,
  'notice_bn': notice,
  'notice_en': notice,
  'booking': made,
};

const requested = {
  'status_bn': 'পুলিশের অপেক্ষায়',
  'status_en': 'Waiting for the police',
  'text_bn': 'পুলিশ সময় নিশ্চিত করবে।',
  'text_en': 'The police will confirm the time.',
  'place_name_bn': 'লালবাগ মাঠ',
  'place_name_en': 'Lalbagh field',
  'scheduled_on': '2026-12-29',
  'start_time': '10:00:00',
  'proposed_dates': <String>[],
};
