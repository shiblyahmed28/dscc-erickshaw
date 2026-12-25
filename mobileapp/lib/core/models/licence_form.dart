import 'application.dart';
import 'bilingual.dart';
import 'registration_form.dart';

enum InputKind {
  text,
  long,
  tel,
  email,
  number,
  decimal,
  choice,
  tick,
  location;

  static InputKind of(String name) => InputKind.values.firstWhere(
    (kind) => kind.name == name,
    orElse: () => InputKind.text,
  );
}

class InputOption {
  const InputOption(this.code, this.label);

  final String code;
  final Words label;

  factory InputOption.fromJson(Map<String, dynamic> json) =>
      InputOption(json['code'] as String, Words.fromJson(json, 'label'));
}

/// Where a place is, as the server keeps it.
class PlacePoint {
  const PlacePoint(this.lat, this.lon, {this.ward = const Words('', '')});

  final double lat;
  final double lon;

  /// Filled by the server from the point.
  final Words ward;

  factory PlacePoint.fromJson(Map<String, dynamic> json) => PlacePoint(
    (json['lat'] as num).toDouble(),
    (json['lon'] as num).toDouble(),
    ward: Words.fromJson(json, 'ward'),
  );
}

/// One field of a licence form, as the server describes it.
class FormInput {
  const FormInput({
    required this.code,
    required this.label,
    required this.kind,
    required this.optional,
    required this.requiredWith,
    required this.options,
    required this.value,
  });

  final String code;
  final Words label;
  final InputKind kind;
  final bool optional;

  /// The tick of the same part that makes this field wanted; often empty.
  final String requiredWith;
  final List<InputOption> options;

  /// Text, true or false for a tick, a [PlacePoint] for a location, or null.
  final Object? value;

  factory FormInput.fromJson(Map<String, dynamic> json) {
    final kind = InputKind.of(json['kind'] as String);
    final value = json['value'];
    return FormInput(
      code: json['code'] as String,
      label: Words.fromJson(json, 'label'),
      kind: kind,
      optional: json['optional'] as bool,
      requiredWith: textOf(json, 'required_with'),
      options: listOf(json['options'], InputOption.fromJson),
      value: kind == InputKind.location && value is Map
          ? PlacePoint.fromJson(value.cast())
          : value,
    );
  }
}

class FormSection {
  const FormSection({
    required this.code,
    required this.name,
    required this.help,
    required this.done,
    required this.inputs,
  });

  final String code;
  final Words name;
  final Words help;
  final bool done;
  final List<FormInput> inputs;

  factory FormSection.fromJson(Map<String, dynamic> json) => FormSection(
    code: json['code'] as String,
    name: Words.fromJson(json, 'name'),
    help: Words.fromJson(json, 'help'),
    done: json['done'] as bool,
    inputs: listOf(json['inputs'], FormInput.fromJson),
  );
}

class LicenceDocument {
  const LicenceDocument({
    required this.slot,
    required this.missing,
    required this.remarks,
  });

  final DocumentSlot slot;
  final bool missing;

  /// Why the office did not accept the last file; often empty.
  final String remarks;

  factory LicenceDocument.fromJson(Map<String, dynamic> json) =>
      LicenceDocument(
        slot: DocumentSlot.fromJson(json),
        missing: json['missing'] as bool,
        remarks: textOf(json, 'remarks'),
      );
}

/// `GET /citizen/my-licence-forms/<id>/`: a driving or garage licence form.
class LicenceForm {
  const LicenceForm({
    required this.id,
    required this.service,
    required this.sections,
    required this.documents,
    required this.upload,
    required this.canSubmit,
    this.billId,
    this.problem,
  });

  final String id;
  final Words service;

  /// The fee to pay before the form opens.
  final String? billId;

  /// Why this person cannot apply at all (too young).
  final Words? problem;
  final List<FormSection> sections;
  final List<LicenceDocument> documents;
  final UploadRules upload;
  final bool canSubmit;

  factory LicenceForm.fromJson(Map<String, dynamic> json) => LicenceForm(
    id: json['id'] as String,
    service: Words.fromJson(json, 'service'),
    billId: json['bill_id'] as String?,
    problem: json['problem'] == null
        ? null
        : Words.fromJson((json['problem'] as Map).cast(), 'message'),
    sections: listOf(json['sections'], FormSection.fromJson),
    documents: listOf(json['documents'], LicenceDocument.fromJson),
    upload: UploadRules.fromJson((json['upload'] as Map).cast()),
    canSubmit: json['can_submit'] as bool,
  );
}
