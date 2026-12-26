import 'package:dio/dio.dart';

import '../../core/api/fake_server.dart';

/// Server answers of M3.1, shaped as `mobileapp/API.md` says.
const rules = {
  'code_length': 6,
  'resend_seconds': 42,
  'valid_minutes': 10,
  'password_rule_bn': 'অন্তত ১২ অক্ষর',
  'password_rule_en': 'At least 12 characters',
};

Map<String, Object?> todo({
  String code = 'PAY_FEE',
  Object? button = payButton,
  Object? appointment,
}) => {
  'code': code,
  'title_bn': 'ফি পরিশোধ করুন',
  'title_en': 'Pay the fee',
  'text_bn': 'ফিটনেস ফি পরিশোধ করুন।',
  'text_en': 'Pay the fitness fee.',
  'reference': 'APP-2026-000123',
  'service_bn': 'নতুন নিবন্ধন',
  'service_en': 'New registration',
  'amount': '1150.00',
  'due_at': '2026-12-30',
  'appointment': appointment,
  'button': button,
};

const payButton = {
  'label_bn': 'এখনই পরিশোধ করুন',
  'label_en': 'Pay now',
  'target': '/dues/inv-1/pay',
};

Map<String, Object?> home({
  bool complete = true,
  int unread = 2,
  List<Object?>? items,
}) => {
  'profile_complete': complete,
  'unread': unread,
  'hotline': '16100',
  'todo': items ?? [todo()],
  'current': [
    {
      'id': 'app-1',
      'application_no': 'APP-2026-000123',
      'service_bn': 'নতুন নিবন্ধন',
      'service_en': 'New registration',
      'title_bn': 'ফি পরিশোধ করুন',
      'title_en': 'Pay the fee',
      'step': 4,
      'steps': 8,
      'target': '/applications/app-1',
    },
  ],
};

Map<String, Object?> message(int n, {bool read = false, String link = ''}) => {
  'id': 'm-$n',
  'event_code': 'application.returned',
  'subject': 'বিষয় $n',
  'body': 'বার্তার কথা $n',
  'link': link,
  'created_at': '2026-12-25T04:02:00Z',
  'read_at': read ? '2026-12-25T05:00:00Z' : null,
};

Map<String, Object?> citizenMeBody({bool complete = true}) => {
  'id': 'c-1',
  'profile_complete': complete,
  'link_verified': true,
  'identity_locked': true,
  'profile': complete
      ? {
          'name_bn': 'মোঃ আব্দুল করিম',
          'name_en': 'Md Abdul Karim',
          'father_name': 'মোঃ রহিম',
          'mother_name': 'আমেনা বেগম',
          'date_of_birth': '1985-03-14',
          'gender': 'MALE',
          'mobile': '01712345678',
          'email': '',
          'occupation': 'চালক',
          'present_address': '১২ লালবাগ রোড, ঢাকা',
          'permanent_address': '',
          'nid': '4692881035',
        }
      : null,
};

/// Every citizen address with a plain answer; `over` replaces some of them.
FakeServer citizenServer([
  Map<String, FakeReply Function(RequestOptions)> over = const {},
]) {
  final answers = <String, FakeReply Function(RequestOptions)>{
    'citizen/home/': (_) => FakeReply(200, home()),
    'citizen/notifications/': (_) =>
        FakeReply(200, {'unread': 0, 'results': <Object>[]}),
    'citizen/me/': (_) => FakeReply(200, citizenMeBody()),
    'iam/me/': (_) => FakeReply(200, {
      'contacts': {'email': false, 'mobile': true},
    }),
    'public/citizen/code/': (o) => o.method == 'GET'
        ? FakeReply(200, rules)
        : FakeReply(202, {
            'contact_hint': (o.data as Map)['channel'] == 'EMAIL'
                ? 'karim2@example.com'
                : '+8801712345678',
          }),
    'public/citizen/signup/': (_) => FakeReply(201, {'login': '01712345678'}),
    'iam/me/contact/code/': (_) =>
        FakeReply(202, {'contact_hint': 'karim@example.com'}),
    'iam/me/contact/confirm/': (_) => FakeReply(200, <String, Object?>{}),
    ...over,
  };
  return FakeServer((options) {
    final answer = answers[options.path];
    return answer == null
        ? FakeReply(404, <String, Object?>{})
        : answer(options);
  });
}

FakeReply refusal(int status, String code, String bn) =>
    FakeReply(status, {'code': code, 'message_bn': bn, 'message_en': code});
