import 'package:dscc_erickshaw/core/models/next_action.dart';
import 'package:flutter_test/flutter_test.dart';

import '../../features/citizen/fakes.dart';

/// `mobileapp/API.md`, "Next-action codes".
const _codes = [
  'PAY_FEE',
  'PAY_BILL',
  'FILL_FORM',
  'UPLOAD_DOCUMENT',
  'ANSWER_RETURN',
  'ANSWER_QUESTION',
  'BOOK_APPOINTMENT',
  'ATTEND_APPOINTMENT',
  'ATTEND_EXAM',
  'RETAKE_EXAM',
  'COLLECT',
  'DOWNLOAD_LICENCE',
  'RENEW',
  'WAIT_DSCC',
  'WAIT_POLICE',
  'WAIT_COMMITTEE',
  'DONE',
  'REJECTED_APPEAL',
  'WITHDRAWN',
  'A_CODE_OF_TOMORROW',
];

void main() {
  test('every code is read the same way; the button is the server\'s', () {
    for (final code in _codes) {
      final action = NextAction.fromJson(todo(code: code).cast());
      expect(action.code, code);
      expect(action.title('bn'), 'ফি পরিশোধ করুন');
      expect(action.title('en'), 'Pay the fee');
      expect(action.button!.target, '/dues/inv-1/pay');
      expect(action.button!.label('en'), 'Pay now');
      expect(action.amount, '1150.00');
    }
  });

  test('an appointment, and an item without a button', () {
    final action = NextAction.fromJson(
      todo(
        button: null,
        appointment: {
          'date': '2026-12-28',
          'start_time': '10:30:00',
          'place_bn': 'লালবাগ ট্রাফিক অফিস',
          'place_en': '',
        },
      ).cast(),
    );
    expect(action.button, isNull);
    expect(action.appointment!.startTime, '10:30:00');
    // the other language stands in for a missing one
    expect(action.appointment!.place('en'), 'লালবাগ ট্রাফিক অফিস');
  });
}
