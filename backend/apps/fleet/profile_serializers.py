"""Response shapes of the 360° profiles. These are the contract P3-P6 fill in: keys are never
renamed or removed, only parts that are ``null`` today get data (a test guards the keys)."""

from typing import Any

from rest_framework import serializers as s


class ProfileZoneRef(s.Serializer[Any]):
    id = s.UUIDField()
    code = s.CharField()
    name_bn = s.CharField()
    name_en = s.CharField()
    colour_hex = s.CharField()


class ProfileVehicleRow(s.Serializer[Any]):
    id = s.UUIDField()
    chassis_no = s.CharField()
    motor_no = s.CharField()
    model_name = s.CharField(allow_blank=True)
    manufacturer_name_text = s.CharField(allow_blank=True)
    passenger_capacity = s.IntegerField()
    status = s.CharField()
    op_zone = ProfileZoneRef(allow_null=True)


class ProfileVehicleDetail(ProfileVehicleRow):
    controller_no = s.CharField(allow_blank=True)
    body_colour = s.CharField(allow_blank=True)
    manufacture_year = s.IntegerField(allow_null=True)
    insurance_policy_no = s.CharField(allow_blank=True)
    battery_type = s.CharField(allow_blank=True)
    battery_count = s.IntegerField(allow_null=True)
    created_at = s.DateTimeField()


class ProfileChassisPhoto(s.Serializer[Any]):
    id = s.CharField()
    view = s.CharField()
    file = s.UUIDField()


class ProfileChassis(s.Serializer[Any]):
    origin = s.CharField()  # MASTER or MANUAL
    chassis_master_id = s.UUIDField(allow_null=True)
    manufacturer_name_bn = s.CharField(allow_blank=True)
    manufacturer_name_en = s.CharField(allow_blank=True)
    model = s.CharField(allow_blank=True)
    edits = s.ListField(child=s.DictField())
    photos = ProfileChassisPhoto(many=True)


class ProfileDocument(s.Serializer[Any]):
    id = s.CharField()
    file = s.UUIDField()
    name = s.CharField(allow_blank=True)
    kind = s.CharField()  # PHOTO, NID_COPY, ... (document type)
    origin = s.CharField()  # APPLICATION / PERSON
    application_no = s.CharField(allow_blank=True)
    status = s.CharField(allow_blank=True)
    created_at = s.DateTimeField()


class ProfilePersonBlock(s.Serializer[Any]):
    person_id = s.UUIDField()
    photo_file = s.UUIDField(allow_null=True)
    photo_source = s.CharField(allow_blank=True)
    name_bn = s.CharField()
    name_en = s.CharField(allow_blank=True)
    nid = s.CharField(allow_blank=True)
    mobile = s.CharField(allow_blank=True)
    age = s.IntegerField()
    occupation = s.CharField(allow_blank=True)
    education = s.CharField(allow_blank=True)
    marital_status = s.CharField(allow_blank=True)
    dependants_count = s.IntegerField(allow_null=True)
    present_address = s.CharField(allow_blank=True)
    permanent_address = s.CharField(allow_blank=True)
    present_ward_overridden = s.BooleanField()
    permanent_is_outside_dscc = s.BooleanField()
    owner_no = s.CharField(allow_null=True)
    driver_no = s.CharField(allow_null=True)


class VehicleOwnerBlock(ProfilePersonBlock):
    since = s.DateField()
    vehicle_count = s.IntegerField()


class VehicleDriverBlock(ProfilePersonBlock):
    assignment_id = s.UUIDField()
    shift = s.CharField()
    brta_licence_no = s.CharField(allow_blank=True)
    brta_licence_expiry = s.DateField(allow_null=True)
    since = s.DateField()
    driver_is_owner = s.BooleanField()


class ProfilePoint(s.Serializer[Any]):
    lon = s.FloatField()
    lat = s.FloatField()


class VehicleGarageBlock(s.Serializer[Any]):
    id = s.UUIDField()
    link_id = s.UUIDField()
    garage_no = s.CharField()
    name_bn = s.CharField()
    name_en = s.CharField(allow_blank=True)
    ward_number = s.IntegerField()
    op_zone_code = s.CharField()
    owner_person_id = s.UUIDField(allow_null=True)
    owner_is_vehicle_owner = s.BooleanField()
    location = ProfilePoint()
    capacity = s.IntegerField()
    has_charging = s.BooleanField()
    charging_licence_no = s.CharField(allow_blank=True)
    charging_licence_valid_to = s.DateField(allow_null=True)
    since = s.DateField()


class ProfilePhotoBlock(s.Serializer[Any]):
    id = s.UUIDField()
    view = s.CharField()
    file = s.UUIDField()
    taken_at = s.DateTimeField(allow_null=True)
    is_current = s.BooleanField()


class ProfileApplicationRow(s.Serializer[Any]):
    id = s.UUIDField()
    application_no = s.CharField()
    type = s.CharField()
    state = s.CharField()
    created_at = s.DateTimeField()
    link = s.CharField()


class ProfileEligibility(s.Serializer[Any]):
    status = s.CharField()
    reasons = s.ListField(child=s.CharField())


class VehicleProfile(s.Serializer[Any]):
    vehicle = ProfileVehicleDetail()
    chassis = ProfileChassis(allow_null=True)
    registration = s.JSONField(allow_null=True)  # P3.4
    fitness = s.JSONField(allow_null=True)  # P3.3
    dues = s.JSONField(allow_null=True)  # P4
    owner = VehicleOwnerBlock(allow_null=True)
    garage = VehicleGarageBlock(allow_null=True)
    drivers = VehicleDriverBlock(many=True)
    photos = ProfilePhotoBlock(many=True)
    documents = ProfileDocument(many=True)
    applications = ProfileApplicationRow(many=True)
    eligibility = ProfileEligibility()
    violation_count = s.IntegerField(default=0)
    accident_count = s.IntegerField(default=0)


class NidMeter(s.Serializer[Any]):
    count = s.IntegerField()
    limit = s.IntegerField()
    mode = s.CharField()
    level = s.ChoiceField(choices=["OK", "AT_LIMIT", "OVER"])


class ProfileGarageRow(s.Serializer[Any]):
    id = s.UUIDField()
    garage_no = s.CharField()
    name_bn = s.CharField()
    name_en = s.CharField(allow_blank=True)
    ward_number = s.IntegerField()
    op_zone_code = s.CharField()


class ProfileEmployedDriver(s.Serializer[Any]):
    person_id = s.UUIDField()
    name_bn = s.CharField()
    name_en = s.CharField(allow_blank=True)
    shift = s.CharField()
    vehicle_id = s.UUIDField()


class ProfileRenewalRow(s.Serializer[Any]):
    request_no = s.CharField()
    registration_no = s.CharField()
    vehicle_id = s.UUIDField()
    status = s.CharField()
    period_start = s.DateField()
    period_end = s.DateField()


class OwnerSummary(s.Serializer[Any]):
    person = ProfilePersonBlock()
    over_limit_flag = s.BooleanField()
    nid_meter = NidMeter(allow_null=True)  # null for a person without a NID
    vehicles = ProfileVehicleRow(many=True)
    hidden_vehicle_count = s.IntegerField()
    garages = ProfileGarageRow(many=True)
    drivers = ProfileEmployedDriver(many=True)
    is_driver = s.BooleanField()
    documents = ProfileDocument(many=True)
    applications = ProfileApplicationRow(many=True)
    renewals = ProfileRenewalRow(many=True)  # W8.2
    totals = s.JSONField(allow_null=True)  # P4


class ProfileLicence(s.Serializer[Any]):
    brta_licence_no = s.CharField(allow_blank=True)
    brta_licence_expiry = s.DateField(allow_null=True)
    expired = s.BooleanField()


class ProfileDrivingLicence(s.Serializer[Any]):
    """The DSCC driving licence of the driver (X6.3)."""

    id = s.UUIDField()
    licence_no = s.CharField()
    status = s.CharField()
    valid_from = s.CharField()
    valid_until = s.CharField(allow_blank=True)
    expired = s.BooleanField()
    active = s.BooleanField()


class ProfileTrainingRow(s.Serializer[Any]):
    id = s.UUIDField()
    course = s.CharField()
    provider = s.CharField()
    completed_on = s.DateField()
    certificate_no = s.CharField(allow_blank=True)


class CardHistoryRow(s.Serializer[Any]):
    version = s.IntegerField()
    card_no = s.CharField()
    issued_on = s.DateField()
    status = s.CharField()
    status_reason = s.CharField(allow_blank=True)


class CardBlock(s.Serializer[Any]):
    card_no = s.CharField(allow_null=True)
    status = s.CharField()
    issued_on = s.DateField(allow_null=True)
    history = CardHistoryRow(many=True)
    can_reissue = s.BooleanField()


class DriverVehicleRow(ProfileVehicleRow):
    shift = s.CharField()
    since = s.DateField()
    driver_is_owner = s.BooleanField()


class DriverSummary(s.Serializer[Any]):
    person = ProfilePersonBlock()
    driver_no = s.CharField()
    driver_profile_id = s.UUIDField()
    blood_group = s.CharField(allow_blank=True)
    licence = ProfileLicence()
    driving_licence = ProfileDrivingLicence(allow_null=True)  # X6.3
    training_status = s.CharField()
    trainings = ProfileTrainingRow(many=True)
    card = CardBlock()
    vehicles = DriverVehicleRow(many=True)
    hidden_vehicle_count = s.IntegerField()
    is_owner = s.BooleanField()
    documents = ProfileDocument(many=True)
    applications = ProfileApplicationRow(many=True)


class TimelineActor(s.Serializer[Any]):
    id = s.UUIDField()
    name_bn = s.CharField()
    name_en = s.CharField()


class TimelineItemOut(s.Serializer[Any]):
    at = s.DateTimeField()
    kind = s.CharField()
    title_bn = s.CharField()
    title_en = s.CharField()
    actor = TimelineActor(allow_null=True)
    link = s.CharField(allow_null=True)


class TimelinePage(s.Serializer[Any]):
    items = TimelineItemOut(many=True)
    next_before = s.DateTimeField(allow_null=True)
