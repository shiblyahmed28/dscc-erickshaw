import 'package:dscc_erickshaw/core/api/api_client.dart';
import 'package:dscc_erickshaw/core/api/signed_in_client.dart';
import 'package:flutter_riverpod/misc.dart';

import '../../../core/api/fake_server.dart';

const token = 'Test-QR_0000-1111_AAAA';

Map<String, Object?> plate({Object? status = _active}) => {
  'target_type': 'VEHICLE',
  'target_id': 'v-1',
  'summary': {
    'title_bn': 'ঢাকা দক্ষিণ-ক ১২-৩৪৫৬',
    'title_en': 'DSCC-KA 12-3456',
    'subtitle_bn': 'DSCC-ER-000123',
    'subtitle_en': 'DSCC-ER-000123',
    'status': status,
  },
};

const _active = {
  'code': 'ACTIVE',
  'label_bn': 'সচল',
  'label_en': 'Active',
  'colour': 'green',
};

Override serverOverride(FakeServer server) =>
    apiClientProvider.overrideWithValue(
      ApiClient(
        baseUrl: 'http://x.test/api/v1',
        language: () => 'bn',
        dio: server.dio,
      ),
    );
