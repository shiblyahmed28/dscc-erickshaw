import '../../core/models/next_action.dart';
import '../../core/util/bn_digits.dart';
import '../../l10n/app_localizations.dart';

/// The lines under a next step: the server's sentence, what it is about, how
/// much, when and where.
String nextActionDetails(NextAction action, AppLocalizations l, String lang) {
  final visit = action.appointment;
  final time = visit?.startTime;
  return [
    action.text(lang),
    [
      action.reference,
      action.service(lang),
    ].where((part) => part.isNotEmpty).join(' · '),
    if (action.amount != null) formatMoney(action.amount!, lang),
    if (visit != null)
      [
        l.appointmentAt(
          [
            formatDate(visit.date, lang),
            if (time != null) formatClock(time, lang),
          ].join(', '),
        ),
        if (visit.place(lang).isNotEmpty) visit.place(lang),
      ].join(' · ')
    else if (action.dueAt != null)
      l.payBy(formatDate(action.dueAt!, lang)),
  ].where((line) => line.isNotEmpty).join('\n');
}
