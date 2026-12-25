import 'dart:convert';

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'app_config.dart';

/// Sign-out removes every key that starts with this.
const savedAnswersPrefix = 'saved_answers.';

/// The last answer of a page, kept for one person on this phone, to look at
/// without internet.
class SavedAnswers {
  const SavedAnswers(this._preferences);

  final SharedPreferences _preferences;

  static String _key(String userId, String page) =>
      '$savedAnswersPrefix$userId.$page';

  Future<void> write(
    String userId,
    String page,
    Map<String, dynamic> answer, {
    required DateTime now,
  }) => _preferences.setString(
    _key(userId, page),
    jsonEncode({'at': now.toIso8601String(), 'answer': answer}),
  );

  /// Null when nothing (readable) was kept.
  ({DateTime at, Map<String, dynamic> answer})? read(
    String userId,
    String page,
  ) {
    final text = _preferences.getString(_key(userId, page));
    if (text == null) return null;
    try {
      final kept = jsonDecode(text) as Map<String, dynamic>;
      return (
        at: DateTime.parse(kept['at'] as String),
        answer: kept['answer'] as Map<String, dynamic>,
      );
    } on FormatException {
      return null;
    }
  }
}

final savedAnswersProvider = Provider<SavedAnswers>(
  (ref) => SavedAnswers(ref.watch(sharedPreferencesProvider)),
);
