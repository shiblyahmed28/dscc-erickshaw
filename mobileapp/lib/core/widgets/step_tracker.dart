import 'package:material_ui/material_ui.dart';

import '../theme/app_colors.dart';
import '../theme/spacing.dart';

enum TrackState { done, current, failed, pending }

class TrackStep {
  const TrackStep({required this.title, required this.state, this.subtitle});

  final String title;
  final String? subtitle;
  final TrackState state;
}

/// The vertical steps of an application: done, current, failed and pending.
class StepTracker extends StatelessWidget {
  const StepTracker({super.key, required this.steps});

  final List<TrackStep> steps;

  @override
  Widget build(BuildContext context) => Column(
    children: [
      for (final step in steps)
        Padding(
          padding: const EdgeInsets.only(bottom: Space.m),
          child: Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Icon(
                switch (step.state) {
                  TrackState.done => Icons.check_circle,
                  TrackState.current => Icons.radio_button_checked,
                  TrackState.failed => Icons.cancel,
                  TrackState.pending => Icons.circle_outlined,
                },
                color: switch (step.state) {
                  TrackState.done => AppColors.green,
                  TrackState.current => AppColors.gold,
                  TrackState.failed => AppColors.red,
                  TrackState.pending => AppColors.grey,
                },
              ),
              const SizedBox(width: Space.m),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      step.title,
                      style: TextStyle(
                        fontWeight: step.state == TrackState.current
                            ? FontWeight.w700
                            : FontWeight.w500,
                      ),
                    ),
                    if (step.subtitle != null)
                      Text(
                        step.subtitle!,
                        style: const TextStyle(
                          fontSize: 12,
                          color: AppColors.ink2,
                        ),
                      ),
                  ],
                ),
              ),
            ],
          ),
        ),
    ],
  );
}
