import 'package:dscc_erickshaw/core/theme/app_theme.dart';
import 'package:dscc_erickshaw/core/widgets/alert_banner.dart';
import 'package:dscc_erickshaw/core/widgets/buttons.dart';
import 'package:dscc_erickshaw/core/widgets/info_card.dart';
import 'package:dscc_erickshaw/core/widgets/progress_dashes.dart';
import 'package:dscc_erickshaw/core/widgets/status_chip.dart';
import 'package:dscc_erickshaw/core/widgets/step_tracker.dart';
import 'package:dscc_erickshaw/core/widgets/todo_card.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import '../../helpers.dart';

void main() {
  testWidgets('the shared widgets fit a small phone with long Bangla texts', (
    tester,
  ) async {
    smallPhone(tester);
    var tapped = 0;
    const long =
        'গাড়ি ও আসল কাগজ নিয়ে ট্রাফিক অফিসে যেতে হবে। আগে তারিখ বাছুন।';
    await tester.pumpWidget(
      MaterialApp(
        theme: buildAppTheme(),
        home: Scaffold(
          body: SingleChildScrollView(
            child: Column(
              children: [
                TodoCard(
                  title: 'আপনার করণীয় (১)',
                  items: [
                    TodoItem(
                      title: long,
                      subtitle: 'AP-২০২৬-০০৪৫১২',
                      actionLabel: 'তারিখ বাছুন',
                      onTap: () => tapped++,
                    ),
                  ],
                ),
                const StepTracker(
                  steps: [
                    TrackStep(title: long, state: TrackState.done),
                    TrackStep(
                      title: long,
                      subtitle: long,
                      state: TrackState.current,
                    ),
                    TrackStep(title: long, state: TrackState.pending),
                  ],
                ),
                const ProgressDashes(total: 8, current: 4),
                const StatusChip(label: 'সক্রিয়', colour: 'green'),
                InfoCard(
                  title: 'মালিক',
                  rows: [
                    const InfoRow('ঠিকানা', long),
                    InfoRow('নাম', long, onTap: () => tapped++),
                  ],
                ),
                const AlertBanner(message: long, tone: AlertTone.danger),
                PrimaryButton(label: long, onPressed: () {}),
                const GoldButton(label: long, onPressed: null),
                const OutlineButton(
                  label: long,
                  loading: true,
                  onPressed: null,
                ),
              ],
            ),
          ),
        ),
      ),
    );

    await tester.tap(find.text('তারিখ বাছুন'));

    expect(tapped, 1);
    expect(tester.takeException(), isNull);
  });
}
