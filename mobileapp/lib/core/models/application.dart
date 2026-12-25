import 'bilingual.dart';
import 'next_action.dart';
import 'timeline.dart';
import 'tracker.dart';

/// One application in the citizen's list.
class MyApplication {
  const MyApplication({
    required this.id,
    required this.applicationNo,
    required this.service,
    required this.status,
    required this.colour,
    required this.finished,
    required this.subject,
    required this.next,
    required this.target,
  });

  final String id;
  final String applicationNo;
  final Words service;
  final Words status;
  final String colour;
  final bool finished;

  /// What it is about: the chassis number, or nothing.
  final String subject;
  final NextAction next;

  /// Its page in the citizen portal.
  final String target;

  factory MyApplication.fromJson(Map<String, dynamic> json) => MyApplication(
    id: json['id'] as String,
    applicationNo: textOf(json, 'application_no'),
    service: Words.fromJson(json, 'service'),
    status: Words.fromJson(json, 'status'),
    colour: textOf(json, 'colour'),
    finished: json['finished'] as bool,
    subject: textOf(json, 'subject'),
    next: NextAction.fromJson((json['next_step'] as Map).cast()),
    target: json['target'] as String,
  );
}

class ApplicationDocument {
  const ApplicationDocument({
    required this.fileId,
    required this.name,
    required this.status,
    required this.colour,
  });

  final String fileId;
  final Words name;
  final Words status;
  final String colour;

  factory ApplicationDocument.fromJson(Map<String, dynamic> json) =>
      ApplicationDocument(
        fileId: json['file_id'] as String,
        name: Words.fromJson(json, 'name'),
        status: Words.fromJson(json, 'status'),
        colour: textOf(json, 'colour'),
      );
}

/// A question of the office that is not answered yet.
class OpenQuestion {
  const OpenQuestion({required this.id, required this.question});

  final String id;
  final String question;

  factory OpenQuestion.fromJson(Map<String, dynamic> json) => OpenQuestion(
    id: json['id'] as String,
    question: json['question'] as String,
  );
}

class DocumentType {
  const DocumentType({required this.code, required this.label});

  final String code;
  final Words label;

  factory DocumentType.fromJson(Map<String, dynamic> json) => DocumentType(
    code: json['code'] as String,
    label: Words.fromJson(json, 'label'),
  );
}

/// What the server takes as a file.
class UploadRules {
  const UploadRules({required this.maxMb, required this.extensions});

  final int maxMb;
  final List<String> extensions;

  factory UploadRules.fromJson(Map<String, dynamic> json) => UploadRules(
    maxMb: json['max_mb'] as int,
    extensions: (json['extensions'] as List).cast<String>(),
  );
}

/// `GET /citizen/my-applications/<id>/`: the whole screen, with what the
/// citizen may do now. The app never works that out itself.
class ApplicationDetail {
  const ApplicationDetail({
    required this.row,
    required this.waitingFor,
    required this.steps,
    required this.events,
    required this.documents,
    required this.questions,
    required this.returnReason,
    required this.canResubmit,
    required this.canWithdraw,
    required this.hasBooking,
    required this.documentTypes,
    required this.upload,
    this.isLicence = false,
    this.form = '',
    this.waitingSince,
  });

  final MyApplication row;
  final Words waitingFor;
  final String? waitingSince;
  final List<TrackerStep> steps;
  final List<TimelineEvent> events;
  final List<ApplicationDocument> documents;
  final List<OpenQuestion> questions;
  final String returnReason;
  final bool canResubmit;
  final bool canWithdraw;
  final bool hasBooking;
  final List<DocumentType> documentTypes;
  final UploadRules upload;

  /// Its calls are those of the licence applications.
  final bool isLicence;

  /// Where the form still to fill is: `APP`, `PORTAL`, or empty.
  final String form;

  factory ApplicationDetail.fromJson(Map<String, dynamic> json) =>
      ApplicationDetail(
        row: MyApplication.fromJson(json),
        waitingFor: Words.fromJson(json, 'waiting_for'),
        waitingSince: json['waiting_since'] as String?,
        steps: listOf(json['steps'], TrackerStep.fromJson),
        events: listOf(json['events'], TimelineEvent.fromJson),
        documents: listOf(json['documents'], ApplicationDocument.fromJson),
        questions: listOf(json['questions'], OpenQuestion.fromJson),
        returnReason: textOf(json, 'return_reason'),
        canResubmit: json['can_resubmit'] as bool,
        canWithdraw: json['can_withdraw'] as bool,
        hasBooking: json['has_booking'] as bool,
        documentTypes: listOf(json['document_types'], DocumentType.fromJson),
        upload: UploadRules.fromJson((json['upload'] as Map).cast()),
        isLicence: json['licence'] as bool? ?? false,
        form: textOf(json, 'form'),
      );
}
