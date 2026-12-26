import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../../core/widgets/field_node.dart';
import '../../../core/models/slot.dart';
import '../../../core/theme/spacing.dart';
import '../../../core/util/bn_digits.dart';
import '../../../core/widgets/alert_banner.dart';
import '../../../core/widgets/buttons.dart';
import '../../../core/widgets/load_error.dart';
import '../../../core/widgets/loading_view.dart';
import '../../../l10n/app_localizations.dart';
import 'application_actions.dart';
import 'applications_repository.dart';
import 'section_card.dart';

/// Asks for a day; a test answers without the calendar.
final datePickerProvider = Provider<Future<DateTime?> Function(BuildContext)>(
  (ref) => (context) {
    final now = toDhaka(DateTime.now());
    final today = DateTime(now.year, now.month, now.day);
    return showDatePicker(
      context: context,
      firstDate: today,
      lastDate: DateTime(today.year + 1, today.month, today.day),
    );
  },
);

/// The inspection time: a free slot, or proposed days, and the booking made.
class BookingCard extends ConsumerWidget {
  const BookingCard({super.key, required this.applicationId});

  final String applicationId;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l = AppLocalizations.of(context);
    final provider = bookingOptionsProvider(applicationId);
    final found = ref.watch(provider);
    final options = found.value;
    return SectionCard(
      title: l.bookingTitle,
      children: [
        if (options != null)
          _Booking(applicationId: applicationId, options: options)
        else if (found.hasError && !found.isLoading)
          LoadError(error: found.error, onRetry: () => ref.invalidate(provider))
        else
          const LoadingView(),
      ],
    );
  }
}

class _Booking extends ConsumerStatefulWidget {
  const _Booking({required this.applicationId, required this.options});

  final String applicationId;
  final BookingOptions options;

  @override
  ConsumerState<_Booking> createState() => _BookingState();
}

class _BookingState extends ConsumerState<_Booking> {
  final _note = TextEditingController();
  final _dates = <String>[];
  String? _day;

  late final _provider = applicationActionsProvider(widget.applicationId);

  ApplicationActions get _actions => ref.read(_provider.notifier);

  @override
  void dispose() {
    _note.dispose();
    super.dispose();
  }

  Future<void> _addDate() async {
    final day = await ref.read(datePickerProvider)(context);
    if (day == null || !mounted) return;
    final iso =
        '${day.year}-${day.month.toString().padLeft(2, '0')}-'
        '${day.day.toString().padLeft(2, '0')}';
    if (!_dates.contains(iso)) setState(() => _dates.add(iso));
  }

  /// Says what will be sent, and sends it only after "yes".
  Future<void> _confirm(
    String question,
    Future<bool> Function() call,
    String done,
  ) async {
    final l = AppLocalizations.of(context);
    final messenger = ScaffoldMessenger.of(context);
    final yes = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        content: Text(question),
        actions: [
          TextButton(
            onPressed: () => Navigator.of(context).pop(false),
            child: Text(l.goBack),
          ),
          TextButton(
            onPressed: () => Navigator.of(context).pop(true),
            child: Text(l.confirm),
          ),
        ],
      ),
    );
    if (yes != true || !mounted) return;
    if (await call()) {
      messenger.showSnackBar(SnackBar(content: Text(done)));
      if (mounted) setState(_dates.clear);
    }
  }

  String _hours(Slot slot, String lang) =>
      '${formatClock(slot.start, lang)}–${formatClock(slot.end, lang)}';

  @override
  Widget build(BuildContext context) {
    final l = AppLocalizations.of(context);
    final lang = Localizations.localeOf(context).languageCode;
    final options = widget.options;
    final state = ref.watch(_provider);
    final error = state.errorOf(ApplicationActions.booking);
    final booking = options.booking;
    final days = {for (final slot in options.slots) slot.date}.toList();
    final day = days.contains(_day) ? _day : days.firstOrNull;
    final notice = options.notice.of(lang);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      spacing: Space.s,
      children: [
        if (options.division.of(lang).isNotEmpty)
          Text(l.policeDivision(options.division.of(lang))),
        if (notice.isNotEmpty) AlertBanner(message: notice),
        if (booking != null) _made(booking, l, lang),
        if (options.canCancel)
          OutlineButton(
            label: l.bookingCancel,
            loading: state.busy,
            onPressed: () => _confirm(
              l.bookingCancelQuestion,
              _actions.cancelBooking,
              l.bookingCancelled,
            ),
          ),
        if (options.canPick) ...[
          Text(
            l.bookingPick,
            style: const TextStyle(fontWeight: FontWeight.w600),
          ),
          if (days.isEmpty)
            Text(l.bookingNoSlots)
          else ...[
            Wrap(
              spacing: Space.s,
              children: [
                for (final date in days)
                  ChoiceChip(
                    label: Text(formatDate(date, lang)),
                    selected: date == day,
                    onSelected: (_) => setState(() => _day = date),
                  ),
              ],
            ),
            for (final slot in options.slots.where((s) => s.date == day))
              OutlineButton(
                label: '${_hours(slot, lang)} · ${slot.place.of(lang)}',
                icon: Icons.schedule,
                onPressed: state.busy
                    ? null
                    : () => _confirm(
                        l.bookingQuestion(
                          '${formatDate(slot.date, lang)}, '
                          '${_hours(slot, lang)}, ${slot.place.of(lang)}',
                        ),
                        () => _actions.bookSlot(slot.id),
                        l.bookingSent,
                      ),
              ),
          ],
        ],
        if (options.canPropose) ...[
          Text(
            l.bookingPropose(formatNumber(options.maxDates, lang)),
            style: const TextStyle(fontWeight: FontWeight.w600),
          ),
          Wrap(
            spacing: Space.s,
            children: [
              for (final date in _dates)
                InputChip(
                  label: Text(formatDate(date, lang)),
                  deleteButtonTooltipMessage: l.remove,
                  onDeleted: state.busy
                      ? null
                      : () => setState(() => _dates.remove(date)),
                ),
              if (_dates.length < options.maxDates)
                ActionChip(
                  avatar: const Icon(Icons.add),
                  label: Text(l.bookingAddDate),
                  onPressed: state.busy ? null : _addDate,
                ),
            ],
          ),
          if (_dates.isNotEmpty) ...[
            FieldNode(
              child: TextField(
                controller: _note,
                maxLength: 300,
                decoration: InputDecoration(
                  labelText: l.bookingNote,
                  counterText: '',
                ),
              ),
            ),
            PrimaryButton(
              label: l.bookingSendDates,
              loading: state.busy,
              onPressed: () => _confirm(
                l.bookingQuestion(
                  _dates.map((d) => formatDate(d, lang)).join(', '),
                ),
                () => _actions.proposeDates([..._dates], _note.text),
                l.bookingSent,
              ),
            ),
          ],
        ],
        if (error != null)
          AlertBanner(message: error.text(l, lang), tone: AlertTone.danger),
      ],
    );
  }

  Widget _made(Booking booking, AppLocalizations l, String lang) {
    final start = booking.start;
    final when = [
      if (booking.date != null) formatDate(booking.date!, lang),
      if (start != null) formatClock(start, lang),
      if (booking.place.of(lang).isNotEmpty) booking.place.of(lang),
    ].join(', ');
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Text(
          booking.status.of(lang),
          style: const TextStyle(fontWeight: FontWeight.w700),
        ),
        if (when.isNotEmpty) Text(l.appointmentAt(when)),
        if (booking.proposedDates.isNotEmpty)
          Text(
            l.bookingProposed(
              booking.proposedDates.map((d) => formatDate(d, lang)).join(', '),
            ),
          ),
        if (booking.text.of(lang).isNotEmpty) Text(booking.text.of(lang)),
      ],
    );
  }
}
