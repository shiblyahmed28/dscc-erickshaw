import 'package:material_ui/material_ui.dart';

/// The tokens of `UI_GUIDE.md`. Screens take colours from here only.
abstract final class AppColors {
  static const green = Color(0xFF0F5C46);
  static const greenInk = Color(0xFF0A4535);
  static const greenSoft = Color(0xFFE6F0EA);
  static const gold = Color(0xFFD99A1C);
  static const goldSoft = Color(0xFFFBF1DC);
  static const goldInk = Color(0xFF2B1D02);
  static const red = Color(0xFFB3322A);
  static const redSoft = Color(0xFFF8E6E3);
  static const blue = Color(0xFF1F5A9E);
  static const blueSoft = Color(0xFFE5EEF8);
  static const brown = Color(0xFF8A5418);
  static const brownSoft = Color(0xFFF5EBDF);
  static const plum = Color(0xFF6A3F8F);
  static const plumSoft = Color(0xFFEFE8F5);
  static const grey = Color(0xFF607D8B);
  static const greySoft = Color(0xFFECEFF1);
  static const paper = Color(0xFFF7F8F6);
  static const card = Color(0xFFFFFFFF);
  static const line = Color(0xFFE4E0D6);
  static const ink = Color(0xFF1C2420);
  static const ink2 = Color(0xFF56625C);

  /// A server `colour` value (green, amber, red, grey, blue) as (text, background).
  static (Color, Color) server(String? colour) => switch (colour) {
    'green' => (green, greenSoft),
    'amber' => (const Color(0xFF7A5200), goldSoft),
    'red' => (red, redSoft),
    'blue' => (blue, blueSoft),
    _ => (grey, greySoft),
  };
}
