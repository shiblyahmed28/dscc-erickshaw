import 'package:dscc_erickshaw/core/api/api_error.dart';
import 'package:dscc_erickshaw/l10n/app_localizations_bn.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  test('the server\'s words are shown as they are', () {
    final error = ApiError.fromResponse(422, {
      'code': 'X',
      'message_bn': 'বাংলা বার্তা',
      'message_en': 'English message',
      'errors': {
        'mobile': ['bad'],
      },
    });

    expect(error.kind, ApiErrorKind.refused);
    expect(error.fields['mobile'], ['bad']);
    expect(error.text(AppLocalizationsBn(), 'bn'), 'বাংলা বার্তা');
    expect(error.text(AppLocalizationsBn(), 'en'), 'English message');
  });

  test('without a message a plain sentence is used', () {
    final error = ApiError.fromResponse(502, '<html>');

    expect(
      error.text(AppLocalizationsBn(), 'bn'),
      AppLocalizationsBn().errorServer,
    );
  });
}
