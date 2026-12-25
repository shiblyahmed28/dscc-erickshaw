import 'bilingual.dart';

/// The button of a next action; `target` is a page of the citizen portal.
class NextButton {
  const NextButton({
    required this.labelBn,
    required this.labelEn,
    required this.target,
  });

  final String labelBn;
  final String labelEn;
  final String target;

  String label(String lang) => inLanguage(lang, labelBn, labelEn);

  factory NextButton.fromJson(Map<String, dynamic> json) => NextButton(
    labelBn: textOf(json, 'label_bn'),
    labelEn: textOf(json, 'label_en'),
    target: json['target'] as String,
  );
}

/// A booked visit or exam.
class NextAppointment {
  const NextAppointment({
    required this.date,
    this.startTime,
    this.placeBn = '',
    this.placeEn = '',
  });

  final String date;

  /// `10:30:00`, or null when only the day is fixed.
  final String? startTime;
  final String placeBn;
  final String placeEn;

  String place(String lang) => inLanguage(lang, placeBn, placeEn);

  factory NextAppointment.fromJson(Map<String, dynamic> json) =>
      NextAppointment(
        date: json['date'] as String,
        startTime: json['start_time'] as String?,
        placeBn: textOf(json, 'place_bn'),
        placeEn: textOf(json, 'place_en'),
      );
}

/// One thing that waits for the citizen, in the server's words. The app never
/// reads anything into `code`: what to do is the button's target.
class NextAction {
  const NextAction({
    required this.code,
    required this.titleBn,
    required this.titleEn,
    this.textBn = '',
    this.textEn = '',
    this.reference = '',
    this.serviceBn = '',
    this.serviceEn = '',
    this.amount,
    this.dueAt,
    this.appointment,
    this.button,
  });

  final String code;
  final String titleBn;
  final String titleEn;
  final String textBn;
  final String textEn;

  /// The application, invoice or case number.
  final String reference;
  final String serviceBn;
  final String serviceEn;
  final String? amount;
  final String? dueAt;
  final NextAppointment? appointment;
  final NextButton? button;

  String title(String lang) => inLanguage(lang, titleBn, titleEn);
  String text(String lang) => inLanguage(lang, textBn, textEn);
  String service(String lang) => inLanguage(lang, serviceBn, serviceEn);

  factory NextAction.fromJson(Map<String, dynamic> json) {
    final button = json['button'] as Map<String, dynamic>?;
    final appointment = json['appointment'] as Map<String, dynamic>?;
    return NextAction(
      code: json['code'] as String,
      titleBn: textOf(json, 'title_bn'),
      titleEn: textOf(json, 'title_en'),
      textBn: textOf(json, 'text_bn'),
      textEn: textOf(json, 'text_en'),
      reference: textOf(json, 'reference'),
      serviceBn: textOf(json, 'service_bn'),
      serviceEn: textOf(json, 'service_en'),
      amount: json['amount'] as String?,
      dueAt: json['due_at'] as String?,
      appointment: appointment == null
          ? null
          : NextAppointment.fromJson(appointment),
      button: button == null ? null : NextButton.fromJson(button),
    );
  }
}

/// An application that is still under way, with how far it is.
class CurrentApplication {
  const CurrentApplication({
    required this.id,
    required this.applicationNo,
    required this.serviceBn,
    required this.serviceEn,
    required this.titleBn,
    required this.titleEn,
    required this.step,
    required this.steps,
    required this.target,
  });

  final String id;
  final String applicationNo;
  final String serviceBn;
  final String serviceEn;
  final String titleBn;
  final String titleEn;

  /// The step it is at, counted from 1; both are 0 before the steps exist.
  final int step;
  final int steps;
  final String target;

  String service(String lang) => inLanguage(lang, serviceBn, serviceEn);
  String title(String lang) => inLanguage(lang, titleBn, titleEn);

  factory CurrentApplication.fromJson(Map<String, dynamic> json) =>
      CurrentApplication(
        id: json['id'] as String,
        applicationNo: textOf(json, 'application_no'),
        serviceBn: textOf(json, 'service_bn'),
        serviceEn: textOf(json, 'service_en'),
        titleBn: textOf(json, 'title_bn'),
        titleEn: textOf(json, 'title_en'),
        step: json['step'] as int,
        steps: json['steps'] as int,
        target: json['target'] as String,
      );
}

/// `GET /citizen/home/` (M3.1).
class CitizenHome {
  const CitizenHome({
    required this.profileComplete,
    required this.unread,
    required this.hotline,
    required this.todo,
    required this.current,
  });

  final bool profileComplete;
  final int unread;
  final String hotline;
  final List<NextAction> todo;
  final List<CurrentApplication> current;

  factory CitizenHome.fromJson(Map<String, dynamic> json) => CitizenHome(
    profileComplete: json['profile_complete'] as bool,
    unread: json['unread'] as int,
    hotline: textOf(json, 'hotline'),
    todo: [
      for (final item in json['todo'] as List)
        NextAction.fromJson((item as Map).cast<String, dynamic>()),
    ],
    current: [
      for (final item in json['current'] as List)
        CurrentApplication.fromJson((item as Map).cast<String, dynamic>()),
    ],
  );
}
