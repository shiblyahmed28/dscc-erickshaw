/// A garage licence form as `GET /citizen/my-licence-forms/<id>/` sends it, on
/// a small server that keeps what the app saves.
library;

import 'package:dio/dio.dart';

import '../../../core/api/fake_server.dart';

const licenceId = '0f0e0d0c-0b0a-4000-8000-000000000002';
const licencePath = 'citizen/licence-applications/$licenceId/';

Map<String, Object?> input(
  String code,
  String label, {
  String kind = 'text',
  bool optional = false,
  String requiredWith = '',
  List<Object?> options = const [],
  Object? value = '',
}) => {
  'code': code,
  'label_bn': label,
  'label_en': 'en $code',
  'kind': kind,
  'optional': optional,
  'required_with': requiredWith,
  'options': options,
  'value': value,
};

class LicenceDraft {
  String? billId;
  Map<String, Object?>? problem;
  Map<String, Map<String, Object?>> saved = {};
  List<String> files = [];
  String remarks = '';
  bool submitted = false;

  Map<String, Object?> _section(
    String code,
    String name,
    List<Map<String, Object?>> inputs,
  ) {
    final data = saved[code];
    for (final i in inputs) {
      if (i['kind'] == 'location') {
        if (data?['lat'] != null) {
          i['value'] = {
            'lat': data!['lat'],
            'lon': data['lon'],
            'ward_bn': 'ওয়ার্ড ০৯',
            'ward_en': 'Ward 09',
          };
        }
      } else if (data?[i['code']] != null) {
        i['value'] = data![i['code']];
      }
    }
    return {
      'code': code,
      'name_bn': name,
      'name_en': 'en $code',
      'help_bn': code == 'request' ? 'কী চান তা টিক দিন।' : '',
      'help_en': '',
      'done':
          data != null &&
          inputs.every(
            (i) =>
                i['optional'] == true ||
                (i['required_with'] != '' &&
                    data[i['required_with']] != true) ||
                (i['value'] != '' && i['value'] != null),
          ),
      'inputs': inputs,
    };
  }

  List<Map<String, Object?>> get sections => [
    _section('request', 'যা আবেদন করছেন', [
      input('wants_garage', 'গ্যারেজ চাই', kind: 'tick', value: false),
      input('wants_charging', 'চার্জিং চাই', kind: 'tick', value: false),
      input(
        'ownership',
        'মালিকানা',
        kind: 'choice',
        options: [
          {'code': 'OWN', 'label_bn': 'নিজের', 'label_en': 'Own'},
          {'code': 'RENT', 'label_bn': 'ভাড়া', 'label_en': 'Rented'},
        ],
      ),
    ]),
    if (saved['request'] case final asked?) ...[
      _section('premises', 'প্রতিষ্ঠান', [
        input('name_bn', 'প্রতিষ্ঠানের নাম'),
        input('location', 'অবস্থান', kind: 'location', value: null),
        input('area', 'এলাকা', optional: true),
      ]),
      if (asked['wants_charging'] == true)
        _section('charging', 'চার্জিং পয়েন্ট', [
          input('charger_count', 'কতটি চার্জার', kind: 'number'),
          input('has_connection', 'বৈধ সংযোগ আছে', kind: 'tick', value: false),
          input('meter_no', 'মিটারের নম্বর', requiredWith: 'has_connection'),
        ]),
    ],
  ];

  Map<String, Object?> body() => {
    'id': licenceId,
    'application_no': 'APP-2026-000200',
    'service_bn': 'গ্যারেজ লাইসেন্স',
    'service_en': 'Garage licence',
    'bill_id': billId,
    'problem': problem,
    'sections': sections,
    'documents': [
      {
        'key': 'premises_deed',
        'name_bn': 'দলিল',
        'name_en': 'Deed',
        'count': 1,
        'required': true,
        'missing': files.isEmpty,
        'file_ids': files,
        'remarks': remarks,
      },
    ],
    'upload': {
      'max_mb': 5,
      'extensions': ['pdf', 'jpg'],
    },
    'can_submit': files.isNotEmpty && sections.every((s) => s['done'] == true),
  };

  Map<String, FakeReply Function(RequestOptions)> answers() => {
    'citizen/my-licence-forms/$licenceId/': (_) => submitted
        ? FakeReply(404, <String, Object?>{})
        : FakeReply(200, body()),
    '${licencePath}form/': (o) {
      for (final MapEntry(:key, :value)
          in ((o.data as Map)['sections'] as Map).entries) {
        saved[key as String] = (value as Map).cast();
      }
      return FakeReply(200, <String, Object?>{});
    },
    '${licencePath}documents/': (o) {
      files = (((o.data as Map)['documents'] as Map)['premises_deed'] as List)
          .cast();
      return FakeReply(200, <String, Object?>{});
    },
    '${licencePath}submit/': (_) {
      submitted = true;
      return FakeReply(200, <String, Object?>{});
    },
  };

  void fill() {
    saved = {
      'request': {'wants_garage': true, 'ownership': 'OWN'},
      'premises': {'name_bn': 'রহিম গ্যারেজ', 'lat': 23.7, 'lon': 90.4},
    };
    files = ['f-1'];
  }
}
