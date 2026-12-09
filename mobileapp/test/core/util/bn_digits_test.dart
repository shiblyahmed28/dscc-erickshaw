import 'package:dscc_erickshaw/core/util/bn_digits.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  test('Bangla digits there and back', () {
    expect(toBnDigits('AP-2026-0045'), 'AP-২০২৬-০০৪৫');
    expect(toAsciiDigits('০১৭১২'), '01712');
  });

  test('money groups by lakh and keeps only real paisa', () {
    expect(formatMoney('1150.00', 'bn'), '৳ ১,১৫০');
    expect(formatMoney('1150.00', 'en'), 'Tk 1,150');
    expect(formatMoney('12345678.5', 'en'), 'Tk 1,23,45,678.50');
    expect(formatMoney('-500', 'en'), 'Tk -500');
    expect(formatNumber(100000, 'en'), '1,00,000');
  });

  test('dates in both languages, timestamps in Dhaka time', () {
    expect(formatDate('2026-12-04', 'bn'), '৪ ডিসেম্বর ২০২৬');
    expect(formatDate('2026-12-04', 'en'), '4 Dec 2026');
    expect(formatDate('2026-12-04T20:30:00Z', 'en'), '5 Dec 2026');
    expect(formatDateTime('2026-12-04T04:02:00Z', 'en'), '4 Dec 2026, 10:02');
  });
}
