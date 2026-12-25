/// The draft as `GET /citizen/my-applications/<id>/form/` sends it, kept by a
/// small server that accepts the web wizard's calls.
library;

import 'package:dio/dio.dart';

import '../../../core/api/fake_server.dart';

const formId = '0f0e0d0c-0b0a-4000-8000-000000000001';
const formPath = 'citizen/my-applications/$formId/form/';
String stepPath(String step) => 'citizen/applications/$formId/steps/$step/';

const _stepNames = {
  'vehicle': ('গাড়ির তথ্য', 'Vehicle'),
  'zone_garage': ('অঞ্চল ও গ্যারেজ', 'Zone and garage'),
  'drivers': ('চালক', 'Drivers'),
  'documents': ('কাগজপত্র', 'Documents'),
  'declaration': ('দেখে নিন ও জমা দিন', 'Check and submit'),
};

Map<String, Object?> problem(String field, String text) => {
  'field': field,
  'message_bn': text,
  'message_en': 'en: $text',
};

/// A draft on the "server": the test sets what is saved, the app only reads.
class Draft {
  String? billId;
  Set<String> done = {};
  Map<String, List<Object?>> errors = {};
  List<Object?> ownerErrors = [];
  bool saleCode = true;
  bool manual = false;
  bool zoneFixed = false;
  Map<String, Object?>? vehicle;
  Map<String, Object?>? garage;
  String? zoneId;
  List<Object?> drivers = [];
  Map<String, List<String>> files = {};
  bool submitted = false;

  static const papers = {
    'nid_copy': ('এনআইডি কপি', 1, true),
    'photo': ('ছবি (২টি)', 2, true),
    'insurance': ('বিমা', 1, false),
  };

  Map<String, Object?> body() => {
    'id': formId,
    'application_no': billId == null ? 'APP-2026-000123' : '',
    'service_bn': 'নতুন নিবন্ধন',
    'service_en': 'New registration',
    'bill_id': billId,
    'step': _stepNames.keys.firstWhere(
      (s) => !done.contains(s),
      orElse: () => 'declaration',
    ),
    'steps': [
      for (final MapEntry(:key, :value) in _stepNames.entries)
        {
          'code': key,
          'name_bn': value.$1,
          'name_en': value.$2,
          'done': done.contains(key),
          'errors': errors[key] ?? <Object?>[],
          'warnings': <Object?>[],
        },
    ],
    'owner_errors': ownerErrors,
    'sale_code_required': saleCode,
    'manual_allowed': manual,
    'vehicle': vehicle,
    'zone_id': zoneId,
    'zone_fixed': zoneFixed,
    'zone_name_bn': zoneId == null ? '' : 'সবুজ অঞ্চল',
    'zone_name_en': zoneId == null ? '' : 'Green zone',
    'garage': garage,
    'drivers': drivers,
    'max_drivers': 2,
    'shifts': [
      {'code': 'DAY', 'label_bn': 'দিন', 'label_en': 'Day'},
      {'code': 'NIGHT', 'label_bn': 'রাত', 'label_en': 'Night'},
    ],
    'documents': [
      for (final MapEntry(:key, :value) in papers.entries)
        {
          'key': key,
          'name_bn': value.$1,
          'name_en': key,
          'count': value.$2,
          'required': value.$3,
          'file_ids': files[key] ?? <String>[],
        },
    ],
    'upload': {
      'max_mb': 5,
      'extensions': ['pdf', 'jpg', 'jpeg', 'png'],
    },
    'declaration_bn': 'আমি ঘোষণা করছি যে সব সঠিক।',
    'declaration_en': 'I declare that all is correct.',
    'can_submit': done.length == _stepNames.length,
  };

  Map<String, FakeReply Function(RequestOptions)> answers() => {
    formPath: (_) => submitted
        ? FakeReply(404, <String, Object?>{})
        : FakeReply(200, body()),
    for (final step in _stepNames.keys)
      stepPath(step): (o) {
        save(step, (o.data as Map).cast());
        return FakeReply(200, {'valid': done.contains(step)});
      },
  };

  void save(String step, Map<String, Object?> data) {
    errors.remove(step);
    switch (step) {
      case 'vehicle':
        vehicle = data.isEmpty ? null : chosenVehicle(data);
      case 'zone_garage':
        final chosen = data['garage']! as Map;
        garage = chosen.isEmpty
            ? null
            : {
                'id': chosen['garage_id'],
                'garage_no': 'GAR-1',
                'name_bn': 'রহিম গ্যারেজ',
                'name_en': 'Rahim Garage',
              };
        zoneId = data['op_zone_id'] as String?;
        if (garage == null || zoneId == null) {
          done.remove(step);
          return;
        }
      case 'drivers':
        drivers = data['drivers']! as List;
        for (final (i, d) in drivers.indexed) {
          final driver = d! as Map;
          final person = driver['person'] as Map?;
          if (driver['who'] == 'new' && person?['nid'] == null) {
            errors[step] = [problem('drivers.$i.person.nid', 'এনআইডি দিন।')];
            done.remove(step);
            return;
          }
        }
      case 'documents':
        files = {};
        for (final item in data['items']! as List) {
          final row = item! as Map;
          (files[row['key'] as String] ??= []).add(row['file_id'] as String);
        }
        final complete = papers.entries.every(
          (p) => !p.value.$3 || (files[p.key]?.length ?? 0) >= p.value.$2,
        );
        if (!complete) {
          done.remove(step);
          errors[step] = [problem('items.photo', 'ছবি বাকি আছে।')];
          return;
        }
    }
    done.add(step);
    if (step == 'vehicle' && vehicle == null) done.remove(step);
  }

  static Map<String, Object?> chosenVehicle(Map<String, Object?> body) => {
    'chassis_no': 'DSE-24-00871',
    'typed': body.containsKey('manual'),
    'maker_bn': 'নমুনা মোটরস',
    'maker_en': 'Sample Motors',
    'model': 'X2',
    'battery_serial': (body['applicant_battery'] as Map?)?['serial_no'] ?? '',
    'battery_capacity': body.containsKey('applicant_battery') ? '120.00' : '',
    'body': {...body}..remove('applicant_battery'),
  };

  /// Everything saved but the declaration.
  void fill() {
    save('vehicle', {'mode': 'new', 'chassis_master_id': 'ch-1'});
    save('zone_garage', {
      'op_zone_id': 'z-1',
      'garage': {'mode': 'existing', 'garage_id': 'g-1'},
    });
    save('drivers', {'drivers': <Object?>[]});
    save('documents', {
      'items': [
        {'key': 'nid_copy', 'file_id': 'f-1'},
        {'key': 'photo', 'file_id': 'f-2'},
        {'key': 'photo', 'file_id': 'f-3'},
      ],
    });
  }
}

const match = {
  'found': true,
  'chassis_master_id': 'ch-1',
  'claim_token': 'proof',
  'manufacturer_name_bn': 'নমুনা মোটরস',
  'manufacturer_name_en': 'Sample Motors',
  'model': 'X2',
};

const chassisRefusal = {
  'found': false,
  'message_bn': 'তথ্য মেলেনি। আঞ্চলিক কার্যালয়ে যোগাযোগ করুন।',
  'message_en': 'No match. Contact the zonal office.',
};

const garages = [
  {
    'id': 'g-1',
    'garage_no': 'GAR-1',
    'name_bn': 'রহিম গ্যারেজ',
    'name_en': 'Rahim Garage',
    'ward_number': 3,
    'licence_no': 'L-1',
    'free_places': 4,
  },
  {
    'id': 'g-2',
    'garage_no': 'GAR-2',
    'name_bn': 'করিম গ্যারেজ',
    'name_en': 'Karim Garage',
    'ward_number': 5,
    'licence_no': 'L-2',
    'free_places': null,
  },
];

const zones = [
  {'id': 'z-1', 'name_bn': 'সবুজ অঞ্চল', 'name_en': 'Green zone'},
  {'id': 'z-2', 'name_bn': 'নীল অঞ্চল', 'name_en': 'Blue zone'},
];
