import 'package:dscc_erickshaw/features/officer/scan/qr_token.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  const token = 'Test-QR_0000-1111_AAAA';

  test('finds the token in every form a QR takes', () {
    for (final text in [
      token,
      '  $token\n',
      'http://localhost:8080/q/$token',
      'http://192.168.1.5:8090/officer/q/$token',
      'https://spectrumbd.net/erickshaw/officer/q/$token',
      'https://spectrumbd.net/erickshaw/officer/q/$token/?from=print',
    ]) {
      expect(qrToken(text), token, reason: text);
    }
  });

  test('other codes are not tokens', () {
    for (final text in [
      '',
      'https://example.com/menu',
      'hello world',
      'x/q/',
      'a' * 33,
      '/q/ab;cd1234',
    ]) {
      expect(qrToken(text), isNull, reason: text);
    }
  });
}
