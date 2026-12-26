import 'dart:convert';
import 'dart:typed_data';

import 'package:dscc_erickshaw/core/nfc/ndef_uri.dart';
import 'package:flutter_test/flutter_test.dart';

String? _read(List<int> payload, {String type = 'U', bool wellKnown = true}) =>
    ndefUri(
      wellKnown: wellKnown,
      type: utf8.encode(type),
      payload: Uint8List.fromList(payload),
    );

void main() {
  test('an address keeps its beginning and its one-time part', () {
    final rest = utf8.encode('x.test/t/plate?k=1&p=AB&s=CC&m=01');

    expect(_read([4, ...rest]), 'https://x.test/t/plate?k=1&p=AB&s=CC&m=01');
    expect(_read([3, ...rest]), startsWith('http://x.test/'));
    expect(_read([0, ...utf8.encode('https://x.test')]), 'https://x.test');
  });

  test('anything else is no address', () {
    expect(_read([2, 98, 110], type: 'T'), isNull); // text
    expect(_read([4, 120], wellKnown: false), isNull);
    expect(_read([5, 48, 49]), isNull); // tel:
    expect(_read([4]), isNull);
    expect(_read([4, 0xFF, 0xFE]), isNull); // not UTF-8
  });
}
