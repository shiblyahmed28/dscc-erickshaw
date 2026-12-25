/// Numbers, money and dates the app formats itself: the same rules as the web
/// (`frontend/src/shared/i18n/format.ts`): Bangla digits in Bangla, lakh and
/// crore grouping, money as text so that it never becomes a float.
library;

const _bnDigits = ['০', '১', '২', '৩', '৪', '৫', '৬', '৭', '৮', '৯'];

const _bnMonths = [
  'জানুয়ারি',
  'ফেব্রুয়ারি',
  'মার্চ',
  'এপ্রিল',
  'মে',
  'জুন',
  'জুলাই',
  'আগস্ট',
  'সেপ্টেম্বর',
  'অক্টোবর',
  'নভেম্বর',
  'ডিসেম্বর',
];

const _enMonths = [
  'Jan',
  'Feb',
  'Mar',
  'Apr',
  'May',
  'Jun',
  'Jul',
  'Aug',
  'Sep',
  'Oct',
  'Nov',
  'Dec',
];

String toBnDigits(String text) => text.replaceAllMapped(
  RegExp(r'\d'),
  (m) => _bnDigits[int.parse(m.group(0)!)],
);

/// Typed Bangla digits as ASCII digits, for what is sent to the server.
String toAsciiDigits(String text) => text.replaceAllMapped(
  RegExp('[০-৯]'),
  (m) => (m.group(0)!.codeUnitAt(0) - '০'.codeUnitAt(0)).toString(),
);

/// Digits of the current language, without grouping (numbers inside a text).
String localDigits(String text, String lang) =>
    lang == 'bn' ? toBnDigits(text) : text;

String _group(String whole) {
  if (whole.length <= 3) return whole;
  final last = whole.substring(whole.length - 3);
  final rest = whole
      .substring(0, whole.length - 3)
      .replaceAll(RegExp(r'\B(?=(\d{2})+(?!\d))'), ',');
  return '$rest,$last';
}

/// A count or amount given as digits ("1234567.50"): grouped, localised.
String formatNumber(Object value, String lang) {
  var text = value.toString().trim();
  final negative = text.startsWith('-');
  if (negative) text = text.substring(1);
  final parts = text.split('.');
  var out = _group(parts.first);
  if (parts.length > 1 && parts[1].replaceAll('0', '').isNotEmpty) {
    out = '$out.${parts[1].padRight(2, '0')}';
  }
  return localDigits(negative ? '-$out' : out, lang);
}

/// Money from the server's decimal text: `৳ ১,১৫০` / `Tk 1,150`.
String formatMoney(Object amount, String lang) =>
    '${lang == 'bn' ? '৳' : 'Tk'} ${formatNumber(amount, lang)}';

/// Asia/Dhaka is UTC+6 all year.
DateTime toDhaka(DateTime time) => time.toUtc().add(const Duration(hours: 6));

/// `৪ ডিসেম্বর ২০২৬` / `4 Dec 2026`. A plain date ("2026-12-04") is taken as
/// it is; a timestamp is shown in Dhaka time.
String formatDate(String iso, String lang) {
  final parsed = DateTime.tryParse(iso);
  if (parsed == null) return iso;
  final date = iso.length > 10 ? toDhaka(parsed) : parsed;
  final month = (lang == 'bn' ? _bnMonths : _enMonths)[date.month - 1];
  return localDigits('${date.day} $month ${date.year}', lang);
}

/// A server time of day, `10:30:00`, as `১০:৩০`.
String formatClock(String time, String lang) =>
    localDigits(time.length > 5 ? time.substring(0, 5) : time, lang);

/// A date with the time of day: `৪ ডিসেম্বর ২০২৬, ১০:০২`.
String formatDateTime(String iso, String lang) {
  final parsed = DateTime.tryParse(iso);
  if (parsed == null) return iso;
  final local = toDhaka(parsed);
  final clock =
      '${local.hour.toString().padLeft(2, '0')}:'
      '${local.minute.toString().padLeft(2, '0')}';
  return '${formatDate(iso, lang)}, ${localDigits(clock, lang)}';
}
