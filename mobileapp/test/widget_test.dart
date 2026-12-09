import 'package:dscc_erickshaw/core/theme/app_colors.dart';
import 'package:dscc_erickshaw/main.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

void main() {
  testWidgets('shows the app name on green', (tester) async {
    await tester.pumpWidget(const DsccApp());

    expect(find.text('DSCC ই-রিকশা'), findsOneWidget);
    final scaffold = tester.widget<Scaffold>(find.byType(Scaffold));
    expect(scaffold.backgroundColor, AppColors.green);
  });

  testWidgets('fits a 360x640 phone with a large system font', (tester) async {
    tester.view.physicalSize = const Size(360, 640);
    tester.view.devicePixelRatio = 1;
    tester.platformDispatcher.textScaleFactorTestValue = 2;
    addTearDown(tester.view.reset);
    addTearDown(tester.platformDispatcher.clearTextScaleFactorTestValue);

    await tester.pumpWidget(const DsccApp());

    expect(tester.takeException(), isNull);
  });
}
