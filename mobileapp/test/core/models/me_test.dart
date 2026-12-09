import 'package:dscc_erickshaw/core/models/me.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  test('reads the server answer and falls back to the other language', () {
    final me = Me.fromJson({
      'user_type': 'STAFF',
      'id': 'u-1',
      'name_bn': '',
      'name_en': 'Rafiq',
      'designation_bn': 'সার্জেন্ট',
      'organisation': null,
      'roles': [
        {'code': 'police_inspector'},
      ],
      'flags': {'can_file_case': true},
    });

    expect(me.name('bn'), 'Rafiq');
    expect(me.designation('en'), 'সার্জেন্ট');
    expect(me.organisation('bn'), '');
    expect(me.roles, ['police_inspector']);
    expect(me.flags.canFileCase, isTrue);
    expect(me.flags.canSearch, isFalse);
  });
}
