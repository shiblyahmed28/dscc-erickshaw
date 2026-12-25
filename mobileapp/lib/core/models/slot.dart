import 'bilingual.dart';

/// A free inspection time.
class Slot {
  const Slot({
    required this.id,
    required this.date,
    required this.start,
    required this.end,
    required this.place,
  });

  final String id;
  final String date;

  /// `10:00:00`.
  final String start;
  final String end;
  final Words place;

  factory Slot.fromJson(Map<String, dynamic> json) => Slot(
    id: json['id'] as String,
    date: json['date'] as String,
    start: json['start_time'] as String,
    end: json['end_time'] as String,
    place: Words.fromJson(json, 'place_name'),
  );
}

/// The time asked for or confirmed.
class Booking {
  const Booking({
    required this.status,
    required this.text,
    required this.place,
    this.date,
    this.start,
    this.proposedDates = const [],
  });

  final Words status;
  final Words text;
  final Words place;
  final String? date;
  final String? start;
  final List<String> proposedDates;

  factory Booking.fromJson(Map<String, dynamic> json) => Booking(
    status: Words.fromJson(json, 'status'),
    text: Words.fromJson(json, 'text'),
    place: Words.fromJson(json, 'place_name'),
    date: json['scheduled_on'] as String?,
    start: json['start_time'] as String?,
    proposedDates: (json['proposed_dates'] as List? ?? const []).cast<String>(),
  );
}

/// What the citizen may do about the inspection time now.
class BookingOptions {
  const BookingOptions({
    required this.division,
    required this.canPick,
    required this.canPropose,
    required this.canCancel,
    required this.maxDates,
    required this.slots,
    required this.notice,
    this.booking,
  });

  final Words division;
  final bool canPick;
  final bool canPropose;
  final bool canCancel;
  final int maxDates;
  final List<Slot> slots;

  /// Anything else to know: how many inspections are left, no division yet.
  final Words notice;
  final Booking? booking;

  factory BookingOptions.fromJson(Map<String, dynamic> json) {
    final booking = json['booking'] as Map<String, dynamic>?;
    return BookingOptions(
      division: Words.fromJson(json, 'division_name'),
      canPick: json['can_pick'] as bool,
      canPropose: json['can_propose'] as bool,
      canCancel: json['can_cancel'] as bool,
      maxDates: json['max_dates'] as int,
      slots: listOf(json['slots'], Slot.fromJson),
      notice: Words.fromJson(json, 'notice'),
      booking: booking == null ? null : Booking.fromJson(booking),
    );
  }
}
