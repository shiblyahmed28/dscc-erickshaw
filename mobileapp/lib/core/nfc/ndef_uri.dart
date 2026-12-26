import 'dart:convert';
import 'dart:typed_data';

/// The first byte of an NDEF address stands for its beginning.
const _beginnings = ['', 'http://www.', 'https://www.', 'http://', 'https://'];

/// The address in an NDEF record, or null when the record is something else.
String? ndefUri({
  required bool wellKnown,
  required Uint8List type,
  required Uint8List payload,
}) {
  if (!wellKnown || type.length != 1 || type.single != 0x55) return null;
  if (payload.length < 2 || payload.first >= _beginnings.length) return null;
  try {
    return _beginnings[payload.first] + utf8.decode(payload.sublist(1));
  } on FormatException {
    return null;
  }
}
