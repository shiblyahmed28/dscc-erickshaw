import 'application.dart';
import 'bilingual.dart';

/// A message of the server about one field (`drivers.0.person.nid`).
class FieldMessage {
  const FieldMessage(this.field, this.message);

  final String field;
  final Words message;

  factory FieldMessage.fromJson(Map<String, dynamic> json) =>
      FieldMessage(textOf(json, 'field'), Words.fromJson(json, 'message'));
}

class FormStep {
  const FormStep({
    required this.code,
    required this.name,
    required this.done,
    required this.errors,
    required this.warnings,
  });

  final String code;
  final Words name;
  final bool done;
  final List<FieldMessage> errors;
  final List<FieldMessage> warnings;

  factory FormStep.fromJson(Map<String, dynamic> json) => FormStep(
    code: json['code'] as String,
    name: Words.fromJson(json, 'name'),
    done: json['done'] as bool,
    errors: listOf(json['errors'], FieldMessage.fromJson),
    warnings: listOf(json['warnings'], FieldMessage.fromJson),
  );
}

class ChosenVehicle {
  const ChosenVehicle({
    required this.chassisNo,
    required this.typed,
    required this.maker,
    required this.model,
    required this.batterySerial,
    required this.batteryCapacity,
    required this.body,
  });

  final String chassisNo;

  /// Not in the system: the citizen typed it.
  final bool typed;
  final Words maker;
  final String model;
  final String batterySerial;
  final String batteryCapacity;

  /// Sent back as it came when the step is saved again.
  final Map<String, dynamic> body;

  factory ChosenVehicle.fromJson(Map<String, dynamic> json) => ChosenVehicle(
    chassisNo: json['chassis_no'] as String,
    typed: json['typed'] as bool,
    maker: Words.fromJson(json, 'maker'),
    model: textOf(json, 'model'),
    batterySerial: textOf(json, 'battery_serial'),
    batteryCapacity: textOf(json, 'battery_capacity'),
    body: (json['body'] as Map).cast(),
  );
}

/// One paper of the application and what was sent for it.
class DocumentSlot {
  const DocumentSlot({
    required this.key,
    required this.name,
    required this.count,
    required this.required,
    required this.fileIds,
  });

  final String key;
  final Words name;
  final int count;
  final bool required;
  final List<String> fileIds;

  bool get full => fileIds.length >= count;

  factory DocumentSlot.fromJson(Map<String, dynamic> json) => DocumentSlot(
    key: json['key'] as String,
    name: Words.fromJson(json, 'name'),
    count: json['count'] as int,
    required: json['required'] as bool,
    fileIds: (json['file_ids'] as List).cast<String>(),
  );
}

/// `GET /citizen/my-applications/<id>/form/`: the draft as the server has it.
class RegistrationForm {
  const RegistrationForm({
    required this.id,
    required this.applicationNo,
    required this.service,
    required this.step,
    required this.steps,
    required this.ownerErrors,
    required this.saleCodeRequired,
    required this.manualAllowed,
    required this.zoneFixed,
    required this.zoneName,
    required this.drivers,
    required this.maxDrivers,
    required this.shifts,
    required this.documents,
    required this.upload,
    required this.declaration,
    required this.canSubmit,
    this.billId,
    this.vehicle,
    this.zoneId,
    this.garageId,
    this.garage,
  });

  final String id;
  final String applicationNo;
  final Words service;

  /// The form fee is still to be paid.
  final String? billId;

  /// The first step still to do.
  final String step;
  final List<FormStep> steps;
  final List<FieldMessage> ownerErrors;
  final bool saleCodeRequired;
  final bool manualAllowed;
  final ChosenVehicle? vehicle;
  final String? zoneId;

  /// The server chose the zone; it is not asked.
  final bool zoneFixed;
  final Words zoneName;
  final String? garageId;
  final Words? garage;

  /// As saved; each is sent back with its changes.
  final List<Map<String, dynamic>> drivers;
  final int maxDrivers;
  final List<DocumentType> shifts;
  final List<DocumentSlot> documents;
  final UploadRules upload;
  final Words declaration;
  final bool canSubmit;

  FormStep stepOf(String code) => steps.firstWhere((s) => s.code == code);

  factory RegistrationForm.fromJson(Map<String, dynamic> json) {
    final garage = (json['garage'] as Map?)?.cast<String, dynamic>();
    final vehicle = (json['vehicle'] as Map?)?.cast<String, dynamic>();
    return RegistrationForm(
      id: json['id'] as String,
      applicationNo: textOf(json, 'application_no'),
      service: Words.fromJson(json, 'service'),
      billId: json['bill_id'] as String?,
      step: json['step'] as String,
      steps: listOf(json['steps'], FormStep.fromJson),
      ownerErrors: listOf(json['owner_errors'], FieldMessage.fromJson),
      saleCodeRequired: json['sale_code_required'] as bool,
      manualAllowed: json['manual_allowed'] as bool,
      vehicle: vehicle == null ? null : ChosenVehicle.fromJson(vehicle),
      zoneId: json['zone_id'] as String?,
      zoneFixed: json['zone_fixed'] as bool,
      zoneName: Words.fromJson(json, 'zone_name'),
      garageId: garage?['id'] as String?,
      garage: garage == null ? null : Words.fromJson(garage, 'name'),
      drivers: [
        for (final driver in json['drivers'] as List)
          (driver as Map).cast<String, dynamic>(),
      ],
      maxDrivers: json['max_drivers'] as int,
      shifts: listOf(json['shifts'], DocumentType.fromJson),
      documents: listOf(json['documents'], DocumentSlot.fromJson),
      upload: UploadRules.fromJson((json['upload'] as Map).cast()),
      declaration: Words.fromJson(json, 'declaration'),
      canSubmit: json['can_submit'] as bool,
    );
  }
}

/// The answer of the silent chassis check: a match says only the maker and
/// the model; everything else is one neutral message.
class ChassisAnswer {
  const ChassisAnswer({
    required this.found,
    required this.message,
    required this.id,
    required this.claimToken,
    required this.maker,
    required this.model,
  });

  final bool found;
  final Words message;
  final String id;
  final String claimToken;
  final Words maker;
  final String model;

  factory ChassisAnswer.fromJson(Map<String, dynamic> json) => ChassisAnswer(
    found: json['found'] as bool,
    message: Words.fromJson(json, 'message'),
    id: textOf(json, 'chassis_master_id'),
    claimToken: textOf(json, 'claim_token'),
    maker: Words.fromJson(json, 'manufacturer_name'),
    model: textOf(json, 'model'),
  );
}

/// A garage the server offers: licensed and with a free place.
class GarageChoice {
  const GarageChoice({
    required this.id,
    required this.garageNo,
    required this.name,
    required this.ward,
    required this.licenceNo,
    this.freePlaces,
  });

  final String id;
  final String garageNo;
  final Words name;
  final int ward;
  final String licenceNo;

  /// Null: the garage has no limit.
  final int? freePlaces;

  factory GarageChoice.fromJson(Map<String, dynamic> json) => GarageChoice(
    id: json['id'] as String,
    garageNo: textOf(json, 'garage_no'),
    name: Words.fromJson(json, 'name'),
    ward: json['ward_number'] as int,
    licenceNo: textOf(json, 'licence_no'),
    freePlaces: json['free_places'] as int?,
  );
}

class ZoneChoice {
  const ZoneChoice({required this.id, required this.name});

  final String id;
  final Words name;

  factory ZoneChoice.fromJson(Map<String, dynamic> json) =>
      ZoneChoice(id: json['id'] as String, name: Words.fromJson(json, 'name'));
}
