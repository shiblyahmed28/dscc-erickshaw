final _token = RegExp(r'^[A-Za-z0-9_-]{8,32}$');

/// The token inside what a QR holds: any `…/q/<token>` address, or the bare
/// token. Null for other codes, which are not worth a call to the server.
String? qrToken(String text) {
  var value = text.trim();
  final at = value.lastIndexOf('/q/');
  if (at >= 0) value = value.substring(at + 3);
  value = value.split('?').first.split('#').first;
  value = value.replaceAll(RegExp(r'^/+|/+$'), '');
  return _token.hasMatch(value) ? value : null;
}
