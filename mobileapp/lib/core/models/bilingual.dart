/// The server sends `*_bn` and `*_en`; the other language stands in for an
/// empty one.
String inLanguage(String lang, String bn, String en) {
  final (first, second) = lang == 'bn' ? (bn, en) : (en, bn);
  return first.isNotEmpty ? first : second;
}

String textOf(Map<String, dynamic> json, String key) =>
    json[key] as String? ?? '';

/// One text in both languages, read from `<key>_bn` and `<key>_en`.
class Words {
  const Words(this.bn, this.en);

  factory Words.fromJson(Map<String, dynamic> json, String key) =>
      Words(textOf(json, '${key}_bn'), textOf(json, '${key}_en'));

  final String bn;
  final String en;

  String of(String lang) => inLanguage(lang, bn, en);
}

/// A JSON list of objects as models.
List<T> listOf<T>(Object? json, T Function(Map<String, dynamic>) read) => [
  for (final item in json as List? ?? const [])
    read((item as Map).cast<String, dynamic>()),
];
