import 'package:dscc_erickshaw/core/models/application.dart';
import 'package:dscc_erickshaw/core/models/slot.dart';
import 'package:dscc_erickshaw/core/models/tracker.dart';
import 'package:flutter_test/flutter_test.dart';

import '../../features/citizen/applications/answers.dart';

void main() {
  test('the application page is read from the server answer', () {
    final read = ApplicationDetail.fromJson(
      detail(questions: [question], resubmit: true, reason: 'ছবি অস্পষ্ট'),
    );
    expect(read.row.applicationNo, 'APP-2026-000123');
    expect(read.row.service.of('en'), 'New registration');
    expect(read.row.next.button?.target, '/dues/inv-1/pay');
    expect(read.steps.map((s) => s.progress), [
      StepProgress.done,
      StepProgress.failed,
      StepProgress.current,
      StepProgress.pending,
    ]);
    expect(read.events.single.by.of('bn'), 'আপনি');
    expect(read.documents.single.fileId, 'f-1');
    expect(read.questions.single.question, 'গ্যারেজের ঠিকানা কী?');
    expect(read.canResubmit, isTrue);
    expect(read.canWithdraw, isFalse);
    expect(read.upload.maxMb, 10);
  });

  test('a progress word of a newer server is a step to come', () {
    final read = TrackerStep.fromJson(step('নতুন', 'PAUSED', null));
    expect(read.progress, StepProgress.pending);
  });

  test('the booking is read from the server answer', () {
    final read = BookingOptions.fromJson(
      booking(
        pick: true,
        slots: [slot('s-1', '2026-12-29', '10:00')],
        made: requested,
      ),
    );
    expect(read.slots.single.place.of('en'), 'Lalbagh field');
    expect(read.booking?.date, '2026-12-29');
    expect(read.maxDates, 2);
    expect(BookingOptions.fromJson(booking()).booking, isNull);
  });
}
