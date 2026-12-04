"""The shapes of the driving licence module's API (X6.1): the counter entry, the verification
screen and the learner permit."""

from rest_framework import serializers as s


class CounterApplicantInput(s.Serializer):
    """Who applies at the counter. The NID is what identifies the person: it is looked up
    through its keyed hash (never in a URL). A person who is not registered yet is created by
    the officer (the same path as the other staff-entered persons).

    The blood group is **not** here: it belongs to the driver's profile, not to the person's
    identity, and it is asked once — in the form's personal section, like the citizen's form.
    """

    nid = s.CharField(max_length=20)
    name_bn = s.CharField(max_length=150)
    name_en = s.CharField(max_length=150, required=False, allow_blank=True)
    father_name = s.CharField(max_length=150, required=False, allow_blank=True)
    mother_name = s.CharField(max_length=150, required=False, allow_blank=True)
    date_of_birth = s.DateField()
    mobile = s.CharField(max_length=20, required=False, allow_blank=True)
    email = s.EmailField(max_length=254, required=False, allow_blank=True)


class CounterApplicationInput(s.Serializer):
    """The counter entry of a learner permit application: who applies and what they wrote."""

    applicant = CounterApplicantInput()
    sections = s.DictField(child=s.DictField())


class CounterDocumentInput(s.Serializer):
    """The papers a counter applicant brings with them: ``{key: [file ids]}``."""

    documents = s.DictField(child=s.ListField(child=s.UUIDField(), max_length=10))


class CounterSubmitInput(s.Serializer):
    """Nothing to send: the counter submits the application it has just entered."""

    confirm = s.BooleanField(required=False, default=False)


class VerificationSummarySerializer(s.Serializer):
    """What the verification officer reads (X6.1): the applicant in full (ADR-X01), the form,
    the documents and the NID check. Nothing is masked."""

    applicant = s.DictField(allow_null=True)
    form = s.DictField()
    documents = s.ListField(child=s.DictField())
    nid_check = s.DictField()
    missing_documents = s.ListField(child=s.CharField())
    flags = s.ListField(child=s.CharField())


class DrivingFormOptionsSerializer(s.Serializer[None]):
    """What the driving form offers: the blood groups, the required papers and the minimum age
    (the settings, read at use time)."""

    blood_groups = s.ListField(child=s.CharField())
    required_documents = s.ListField(child=s.CharField())
    optional_documents = s.ListField(child=s.CharField())
    minimum_age = s.IntegerField()
    sections = s.ListField(child=s.CharField())
