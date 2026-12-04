"""The shapes of the garage and charging point licence module's API (X7.1): the counter entry,
the verification screen and the options the form offers."""

from rest_framework import serializers as s


class CounterApplicantInput(s.Serializer):
    """Who applies at the counter. The NID is what identifies the person: it is looked up
    through its keyed hash (never in a URL). A person who is not registered yet is created by
    the officer (the same path as the other staff-entered persons).
    """

    nid = s.CharField(max_length=20)
    name_bn = s.CharField(max_length=150)
    name_en = s.CharField(max_length=150, required=False, allow_blank=True)
    father_name = s.CharField(max_length=150, required=False, allow_blank=True)
    mother_name = s.CharField(max_length=150, required=False, allow_blank=True)
    date_of_birth = s.DateField()
    mobile = s.CharField(max_length=20, required=False, allow_blank=True)
    email = s.EmailField(max_length=254, required=False, allow_blank=True)


class CounterFormInput(s.Serializer):
    """The form the officer fills at the counter: the same sections the citizen fills."""

    sections = s.DictField(child=s.DictField())


class CounterDocumentInput(s.Serializer):
    """The papers a counter applicant brings with them: ``{key: [file ids]}``."""

    documents = s.DictField(child=s.ListField(child=s.UUIDField(), max_length=10))


class CounterSubmitInput(s.Serializer):
    """Nothing to send: the counter submits the application it has just entered."""

    confirm = s.BooleanField(required=False, default=False)


class VerificationSummarySerializer(s.Serializer):
    """What the verification officer reads (X7.1): the applicant in full (ADR-X01), the ticks,
    the form, the documents and the NID check. Nothing is masked."""

    applicant = s.DictField(allow_null=True)
    wants = s.DictField()
    form = s.DictField()
    documents = s.ListField(child=s.DictField())
    nid_check = s.DictField()
    missing_documents = s.ListField(child=s.CharField())
    flags = s.ListField(child=s.CharField())


class LimitSummarySerializer(s.Serializer):
    """The per-NID limit of one kind, read now: the limit and the mode (BLOCK or WARN)."""

    kind = s.CharField()
    limit = s.IntegerField()
    mode = s.CharField()


class GarageFormOptionsSerializer(s.Serializer[None]):
    """What the garage form offers: the charger types, the ownership bases, the required
    papers, the sections and the per-NID limits (the settings, read at use time)."""

    charger_types = s.ListField(child=s.CharField())
    ownership_bases = s.ListField(child=s.CharField())
    required_documents = s.ListField(child=s.CharField())
    optional_documents = s.ListField(child=s.CharField())
    documents_of_wants = s.DictField(child=s.ListField(child=s.CharField()))
    sections = s.ListField(child=s.CharField())
    sections_of_wants = s.DictField(child=s.ListField(child=s.CharField()))
    limits = s.DictField(child=LimitSummarySerializer())
