"""Geography: operating zones, admin zones, wards, routes, restricted roads, slow areas, garages,
charging points and parking areas.

SAMPLE data (``boundary_source``) until DSCC provides the official shapes.
"""

from django.contrib.gis.db import models as gis
from django.contrib.postgres.fields import ArrayField
from django.db import models
from django.db.models import Q
from django.db.models.functions import Lower
from django.utils import timezone

from apps.core.models import BaseModel, File, MasterModel

from .enums import (
    AreaSource,
    BoundarySource,
    GarageStatus,
    ImportBatchStatus,
    RestrictedReason,
    RouteStatus,
    SlowAreaKind,
    UnlistedStatus,
    WardAssignmentSource,
)

SRID = 4326
WARD_COUNT = 75  # DSCC has 75 wards (docs/BUSINESS_RULES.md); a structural fact, not a rule value


class OpZone(MasterModel):
    """One of the e-rickshaw operating zones: area code on the plate, colour, quota."""

    code = models.CharField(max_length=10, unique=True)
    # 1-4 in map order (Purple, Green, Blue, Orange): used when the registration-number format
    # uses zone numbers instead of the Bangla letter (R5.1). NULL until set.
    zone_number = models.PositiveSmallIntegerField(null=True, blank=True, unique=True)
    area_code_bn = models.CharField(max_length=4, unique=True)
    area_code_en = models.CharField(max_length=4, unique=True)
    name_bn = models.CharField(max_length=100)
    name_en = models.CharField(max_length=100)
    colour_name_bn = models.CharField(max_length=50)
    colour_name_en = models.CharField(max_length=50)
    colour_hex = models.CharField(max_length=7)
    colour_print_code = models.CharField(max_length=30, blank=True)
    boundary = gis.MultiPolygonField(srid=SRID, null=True, blank=True)  # derived from the wards
    quota = models.PositiveIntegerField(null=True, blank=True)  # NULL = no limit set yet
    quota_approval_ref = models.CharField(max_length=120, blank=True)
    effective_from = models.DateField(null=True, blank=True)
    effective_to = models.DateField(null=True, blank=True)
    is_sample = models.BooleanField(default=False)  # names/colours not yet decided by DSCC

    class Meta:
        ordering = ["code"]

    def __str__(self) -> str:
        return self.code


class AdminZone(MasterModel):
    number = models.PositiveIntegerField(unique=True)
    name_bn = models.CharField(max_length=100)
    name_en = models.CharField(max_length=100)
    boundary = gis.MultiPolygonField(srid=SRID, null=True, blank=True)
    boundary_source = models.CharField(
        max_length=20, choices=BoundarySource.choices, default=BoundarySource.SAMPLE
    )

    class Meta:
        ordering = ["number"]

    def __str__(self) -> str:
        return self.name_en


class Ward(MasterModel):
    number = models.PositiveSmallIntegerField(unique=True)
    name_bn = models.CharField(max_length=100)
    name_en = models.CharField(max_length=100)
    admin_zone = models.ForeignKey(
        AdminZone, null=True, blank=True, on_delete=models.PROTECT, related_name="wards"
    )
    # the ward's DEFAULT colour zone; an area may override it (R1.2) because zone lines follow roads
    op_zone = models.ForeignKey(OpZone, on_delete=models.PROTECT, related_name="wards")
    assignment_source = models.CharField(
        max_length=20,
        choices=WardAssignmentSource.choices,
        default=WardAssignmentSource.MANUAL,
    )
    boundary = gis.MultiPolygonField(srid=SRID, null=True, blank=True)
    boundary_source = models.CharField(
        max_length=20, choices=BoundarySource.choices, default=BoundarySource.SAMPLE
    )

    class Meta:
        ordering = ["number"]
        constraints = [
            models.CheckConstraint(
                condition=Q(number__gte=1) & Q(number__lte=WARD_COUNT),
                name="geo_ward_number_range",
            )
        ]

    def __str__(self) -> str:
        return self.name_en


class Route(MasterModel):
    op_zone = models.ForeignKey(OpZone, on_delete=models.PROTECT, related_name="routes")
    code = models.CharField(max_length=30, unique=True)
    name_bn = models.CharField(max_length=150)
    name_en = models.CharField(max_length=150)
    geom = gis.MultiLineStringField(srid=SRID)
    status = models.CharField(max_length=10, choices=RouteStatus.choices, default=RouteStatus.DRAFT)
    approval_ref = models.CharField(max_length=120, blank=True)
    valid_from = models.DateField(null=True, blank=True)
    valid_to = models.DateField(null=True, blank=True)
    boundary_source = models.CharField(
        max_length=20, choices=BoundarySource.choices, default=BoundarySource.SAMPLE
    )

    class Meta:
        ordering = ["code"]

    def __str__(self) -> str:
        return self.code


class RestrictedRoad(MasterModel):
    name_bn = models.CharField(max_length=150)
    name_en = models.CharField(max_length=150)
    reason = models.CharField(max_length=20, choices=RestrictedReason.choices)
    geom = gis.MultiLineStringField(srid=SRID)
    authority_ref = models.CharField(max_length=120, blank=True)
    valid_from = models.DateField(null=True, blank=True)
    valid_to = models.DateField(null=True, blank=True)
    boundary_source = models.CharField(
        max_length=20, choices=BoundarySource.choices, default=BoundarySource.SAMPLE
    )

    class Meta:
        ordering = ["name_en"]

    def __str__(self) -> str:
        return self.name_en


class SlowArea(MasterModel):
    name_bn = models.CharField(max_length=150)
    name_en = models.CharField(max_length=150)
    kind = models.CharField(max_length=10, choices=SlowAreaKind.choices)
    geom = gis.MultiPolygonField(srid=SRID)
    speed_limit_kmh = models.PositiveSmallIntegerField()  # default from rule SLOW_AREA_SPEED_KMH
    boundary_source = models.CharField(
        max_length=20, choices=BoundarySource.choices, default=BoundarySource.SAMPLE
    )

    class Meta:
        ordering = ["name_en"]

    def __str__(self) -> str:
        return self.name_en


class Garage(MasterModel):
    """An e-rickshaw garage (Rule 11). The owner link lets us tell when the garage owner is also
    the vehicle owner; it is a string reference because geo sits below person (layering)."""

    garage_no = models.CharField(max_length=20, unique=True)
    name_bn = models.CharField(max_length=150)
    name_en = models.CharField(max_length=150)
    owner_person = models.ForeignKey(
        "person.Person", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    address_bn = models.TextField(blank=True)
    address_en = models.TextField(blank=True)
    # R1.3: the garage's area (optional; the ward still comes from the pin)
    area = models.ForeignKey(
        "geo.Area", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    area_other_text = models.CharField(max_length=150, blank=True)
    address_line = models.CharField(max_length=200, blank=True)
    ward = models.ForeignKey(Ward, on_delete=models.PROTECT, related_name="garages")
    ward_overridden = models.BooleanField(default=False)  # X1.2: a person chose it, not the pin
    location = gis.PointField(srid=SRID)
    capacity = models.PositiveIntegerField(default=0)
    has_charging = models.BooleanField(default=False)
    uses_solar = models.BooleanField(default=False)  # Rule 11(2)
    # X7.2: the garage's own licence (the number and the last day); the charging point's own
    # licence sits in the two columns below
    licence_no = models.CharField(max_length=50, blank=True)
    licence_valid_to = models.DateField(null=True, blank=True)
    charging_licence_no = models.CharField(max_length=50, blank=True)
    charging_licence_valid_to = models.DateField(null=True, blank=True)
    photo_file = models.ForeignKey(
        File, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    status = models.CharField(
        max_length=10, choices=GarageStatus.choices, default=GarageStatus.PENDING
    )
    is_sample = models.BooleanField(default=False)

    class Meta:
        ordering = ["garage_no"]

    def __str__(self) -> str:
        return self.garage_no

    def occupied_count(self) -> int:
        """Vehicles whose current primary garage link is here (period contains today)."""
        today = timezone.localdate()
        return self.vehicle_links.filter(is_primary=True, period__contains=today).count()

    @property
    def over_capacity(self) -> bool:
        """True when capacity is set and at or over it (warn only; blocking is a later setting)."""
        return self.capacity > 0 and self.occupied_count() >= self.capacity


class _Place(MasterModel):
    """Shared columns of charging points and parking areas (DATABASE.md §5)."""

    name_bn = models.CharField(max_length=150)
    name_en = models.CharField(max_length=150)
    ward = models.ForeignKey(Ward, on_delete=models.PROTECT, related_name="+")
    ward_overridden = models.BooleanField(default=False)
    location = gis.PointField(srid=SRID)
    capacity = models.PositiveIntegerField(default=0)
    licence_no = models.CharField(max_length=50, blank=True)
    licence_valid_to = models.DateField(null=True, blank=True)
    operator_name = models.CharField(max_length=150, blank=True)
    status = models.CharField(
        max_length=10, choices=GarageStatus.choices, default=GarageStatus.PENDING
    )
    is_sample = models.BooleanField(default=False)

    class Meta:
        abstract = True
        ordering = ["name_en"]

    def __str__(self) -> str:
        return self.name_en


class ChargingPoint(_Place):
    """A charging point (Rule 11). X7.1: the owner link is what lets the per-NID limit of the
    charging licences count this person's points (``NID_LIMIT_CHARGING``); it is a string
    reference because geo sits below person (layering)."""

    owner_person = models.ForeignKey(
        "person.Person", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )


class ParkingArea(_Place):
    pass


class AreaImportBatch(BaseModel):
    """One applied Excel/CSV import; a batch can be rolled back as a whole (R1.2)."""

    file_name = models.CharField(max_length=200)
    rows = models.PositiveIntegerField(default=0)
    created_count = models.PositiveIntegerField(default=0)
    updated_count = models.PositiveIntegerField(default=0)
    status = models.CharField(
        max_length=12, choices=ImportBatchStatus.choices, default=ImportBatchStatus.APPLIED
    )
    rolled_back_at = models.DateTimeField(null=True, blank=True)
    # what the batch changed, to restore on rollback: {"created": [ids], "updated": {id: before}}
    changes = models.JSONField(default=dict)

    class Meta:
        ordering = ["-created_at"]


class Area(MasterModel):
    """A mahalla / locality inside a ward (R1.2). Its colour zone is the ward's default unless
    ``op_zone_override`` is set (zone lines follow roads, not wards, R-D3)."""

    ward = models.ForeignKey(Ward, on_delete=models.PROTECT, related_name="areas")
    name_en = models.CharField(max_length=150, blank=True)
    name_bn = models.CharField(max_length=150, blank=True)  # '' until someone fills it in
    aliases = ArrayField(models.CharField(max_length=150), default=list, blank=True)
    op_zone_override = models.ForeignKey(
        OpZone, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    location = gis.PointField(srid=SRID, null=True, blank=True)  # label position on the map
    source = models.CharField(max_length=15, choices=AreaSource.choices, default=AreaSource.MANUAL)
    import_batch = models.ForeignKey(
        AreaImportBatch, null=True, blank=True, on_delete=models.PROTECT, related_name="areas"
    )
    search_text = models.TextField(blank=True, editable=False)  # normalised names + aliases

    class Meta:
        ordering = ["ward__number", "name_en", "name_bn"]
        constraints = [
            models.UniqueConstraint(
                "ward",
                Lower("name_en"),
                condition=~Q(name_en=""),
                name="geo_area_ward_name_en_uniq",
            ),
            models.UniqueConstraint(
                "ward",
                "name_bn",
                condition=Q(name_en="") & ~Q(name_bn=""),
                name="geo_area_ward_name_bn_only_uniq",
            ),
            models.CheckConstraint(
                condition=~Q(name_en="") | ~Q(name_bn=""), name="geo_area_has_a_name"
            ),
        ]
        indexes = [models.Index(fields=["ward", "is_active"], name="geo_area_ward_active")]

    def __str__(self) -> str:
        return self.name_en or self.name_bn


class UnlistedArea(BaseModel):
    """An area text an applicant typed under "Other" (filled from R1.3 address forms); an officer
    adds it to the ward list or dismisses it."""

    ward = models.ForeignKey(
        Ward, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    text = models.CharField(max_length=150)
    source_ref = models.CharField(max_length=80, blank=True)  # e.g. the application number
    status = models.CharField(
        max_length=10, choices=UnlistedStatus.choices, default=UnlistedStatus.PENDING
    )
    area = models.ForeignKey(
        Area, null=True, blank=True, on_delete=models.PROTECT, related_name="unlisted_reports"
    )
    resolved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["status", "-created_at"]
