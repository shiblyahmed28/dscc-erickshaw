import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../../core/files/pdf_download.dart';
import '../../../core/models/application.dart';
import '../../../core/models/next_action.dart';
import '../../../core/models/tracker.dart';
import '../../../core/router/citizen_links.dart';
import '../../../core/theme/app_colors.dart';
import '../../../core/theme/spacing.dart';
import '../../../core/util/bn_digits.dart';
import '../../../core/widgets/alert_banner.dart';
import '../../../core/widgets/buttons.dart';
import '../../../core/widgets/load_error.dart';
import '../../../core/widgets/loading_view.dart';
import '../../../core/widgets/status_chip.dart';
import '../../../core/widgets/step_tracker.dart';
import '../../../core/widgets/todo_card.dart';
import '../../../l10n/app_localizations.dart';
import '../next_action_words.dart';
import 'application_actions.dart';
import 'applications_repository.dart';
import 'booking_card.dart';
import 'question_card.dart';
import 'returned_card.dart';
import 'section_card.dart';
import 'withdraw_sheet.dart';

/// Mockup 5: the next step with its button, what can be done here, the steps,
/// the documents and what happened so far.
class ApplicationDetailScreen extends ConsumerWidget {
  const ApplicationDetailScreen({super.key, required this.id});

  final String id;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final lang = Localizations.localeOf(context).languageCode;
    final found = ref.watch(applicationDetailProvider(id));
    final detail = found.value;
    return Scaffold(
      appBar: AppBar(title: Text(detail?.row.service.of(lang) ?? '')),
      body: SafeArea(
        child: RefreshIndicator(
          onRefresh: () {
            ref.invalidate(bookingOptionsProvider(id));
            return refreshOrSay(
              context,
              ref.refresh(applicationDetailProvider(id).future),
            );
          },
          child: SingleChildScrollView(
            // one column, so nothing typed is lost by scrolling
            physics: const AlwaysScrollableScrollPhysics(),
            padding: const EdgeInsets.all(Space.m),
            child: detail == null
                ? found.hasError && !found.isLoading
                      ? LoadError(
                          error: found.error,
                          onRetry: () =>
                              ref.invalidate(applicationDetailProvider(id)),
                        )
                      : const LoadingView()
                : _Body(detail: detail),
          ),
        ),
      ),
    );
  }
}

class _Body extends ConsumerStatefulWidget {
  const _Body({required this.detail});

  final ApplicationDetail detail;

  @override
  ConsumerState<_Body> createState() => _BodyState();
}

class _BodyState extends ConsumerState<_Body> {
  final _workKey = GlobalKey();

  ApplicationDetail get detail => widget.detail;
  String get id => detail.row.id;

  /// The button leads to this very page when the work is done here.
  void _next(NextButton button) {
    if (button.target == detail.row.target && detail.form.isNotEmpty) {
      _openForm();
      return;
    }
    final work = _workKey.currentContext;
    if (button.target == detail.row.target && work != null) {
      Scrollable.ensureVisible(
        work,
        duration: const Duration(milliseconds: 300),
      );
    } else {
      openCitizenTarget(context, ref, button.target);
    }
  }

  Future<void> _openForm() async {
    if (detail.form == 'PORTAL') {
      return openPortalPage(context, ref, detail.row.target);
    }
    await context.push('/c/licence-forms/$id');
    ref.invalidate(applicationDetailProvider(id));
  }

  Future<void> _withdraw() async {
    final l = AppLocalizations.of(context);
    final messenger = ScaffoldMessenger.of(context);
    final reason = await showModalBottomSheet<String>(
      context: context,
      isScrollControlled: true,
      showDragHandle: true,
      builder: (_) => const WithdrawSheet(),
    );
    if (reason == null || !mounted) return;
    final done = await ref
        .read(applicationActionsProvider(id).notifier)
        .withdraw(reason, licence: detail.isLicence);
    if (done) {
      messenger.showSnackBar(SnackBar(content: Text(l.withdrawDone)));
    }
  }

  @override
  Widget build(BuildContext context) {
    final l = AppLocalizations.of(context);
    final lang = Localizations.localeOf(context).languageCode;
    final actions = ref.watch(applicationActionsProvider(id));
    final row = detail.row;
    final next = row.next;
    final button = next.button;
    final withdrawError = actions.errorOf(ApplicationActions.withdrawing);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      spacing: Space.m,
      children: [
        Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          spacing: Space.xs,
          children: [
            Text(
              row.applicationNo.isEmpty
                  ? l.applicationNoNumber
                  : row.applicationNo,
              style: const TextStyle(fontSize: 18, fontWeight: FontWeight.w700),
            ),
            if (row.subject.isNotEmpty)
              Text(row.subject, style: const TextStyle(color: AppColors.ink2)),
            StatusChip(label: row.status.of(lang), colour: row.colour),
          ],
        ),
        if (button != null)
          TodoCard(
            title: l.todoNow,
            items: [
              TodoItem(
                title: next.title(lang),
                subtitle: nextActionDetails(next, l, lang),
                actionLabel: button.label(lang),
                onTap: () => _next(button),
              ),
            ],
          )
        else
          SectionCard(
            title: next.title(lang),
            children: [Text(nextActionDetails(next, l, lang))],
          ),
        if (detail.form.isNotEmpty && detail.returnReason.isNotEmpty)
          SectionCard(
            title: l.returnedTitle,
            children: [Text(detail.returnReason)],
          ),
        if (detail.questions.isNotEmpty ||
            detail.canResubmit ||
            detail.hasBooking)
          Column(
            key: _workKey,
            crossAxisAlignment: CrossAxisAlignment.stretch,
            spacing: Space.m,
            children: [
              for (final question in detail.questions)
                QuestionCard(
                  key: ValueKey(question.id),
                  applicationId: id,
                  question: question,
                  rules: detail.upload,
                ),
              if (detail.canResubmit) ReturnedCard(detail: detail),
              if (detail.hasBooking) BookingCard(applicationId: id),
            ],
          ),
        if (detail.steps.isNotEmpty)
          SectionCard(
            title: l.trackerTitle,
            children: [
              StepTracker(
                steps: [
                  for (final step in detail.steps)
                    TrackStep(
                      title: step.name.of(lang),
                      state: switch (step.progress) {
                        StepProgress.done => TrackState.done,
                        StepProgress.current => TrackState.current,
                        StepProgress.failed => TrackState.failed,
                        StepProgress.pending => TrackState.pending,
                      },
                      subtitle: _stepDetails(step, l, lang),
                    ),
                ],
              ),
            ],
          ),
        if (detail.documents.isNotEmpty)
          SectionCard(
            title: l.documentsTitle,
            children: [
              for (final document in detail.documents)
                ListTile(
                  contentPadding: EdgeInsets.zero,
                  title: Text(document.name.of(lang)),
                  subtitle: Align(
                    alignment: Alignment.centerLeft,
                    child: StatusChip(
                      label: document.status.of(lang),
                      colour: document.colour,
                    ),
                  ),
                  trailing: const Icon(Icons.open_in_new),
                  onTap: () => downloadAndOpen(
                    context,
                    ref,
                    'citizen/my-files/${document.fileId}/',
                    'document-${document.fileId}',
                  ),
                ),
            ],
          ),
        if (detail.events.isNotEmpty)
          SectionCard(
            title: l.timelineTitle,
            children: [
              for (final event in detail.events)
                Padding(
                  padding: const EdgeInsets.only(bottom: Space.s),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        event.title.of(lang),
                        style: const TextStyle(fontWeight: FontWeight.w600),
                      ),
                      Text(
                        '${formatDateTime(event.at, lang)} · '
                        '${event.by.of(lang)}',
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
        if (withdrawError != null)
          AlertBanner(
            message: withdrawError.text(l, lang),
            tone: AlertTone.danger,
          ),
        if (detail.canWithdraw)
          OutlineButton(
            label: l.withdraw,
            icon: Icons.undo,
            loading: actions.running == ApplicationActions.withdrawing,
            onPressed: actions.busy ? null : _withdraw,
          ),
      ],
    );
  }

  String? _stepDetails(TrackerStep step, AppLocalizations l, String lang) {
    final waiting = detail.waitingFor.of(lang);
    final since = detail.waitingSince;
    final parts = [
      if (step.date != null) formatDate(step.date!, lang),
      if (step.progress == StepProgress.current && waiting.isNotEmpty)
        since == null
            ? l.waitingFor(waiting)
            : l.waitingForSince(waiting, formatDate(since, lang)),
    ];
    return parts.isEmpty ? null : parts.join(' · ');
  }
}
