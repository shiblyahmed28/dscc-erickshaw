import 'package:dscc_erickshaw/core/theme/app_theme.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

double _contrast(Color a, Color b) {
  final x = a.computeLuminance() + 0.05;
  final y = b.computeLuminance() + 0.05;
  return x > y ? x / y : y / x;
}

void main() {
  test('the tabs on the green bar are readable', () {
    final theme = buildAppTheme();
    final bar = theme.appBarTheme.backgroundColor!;
    for (final label in [
      theme.tabBarTheme.labelColor!,
      theme.tabBarTheme.unselectedLabelColor!,
    ]) {
      // WCAG AA for text; the colour as it looks on the bar
      expect(
        _contrast(Color.alphaBlend(label, bar), bar),
        greaterThanOrEqualTo(4.5),
      );
    }
  });
}
