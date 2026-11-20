import uuid

from django.db import models


class ScopedThing(models.Model):
    """Carries every scope column so ScopedQuerySetMixin can be tested before zones exist."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=50)
    op_zone_id = models.UUIDField(null=True)
    ward_id = models.UUIDField(null=True)
    office_id = models.UUIDField(null=True)
    # a related row to exercise path lookups such as ``parent__op_zone_id``
    parent = models.ForeignKey("self", null=True, blank=True, on_delete=models.CASCADE)

    def __str__(self) -> str:
        return self.name
