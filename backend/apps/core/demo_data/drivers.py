"""Stage 4: driving licences through the learner permit and the exam; some stay learners, some
fail the exam. The licensed drivers are then put on the registered vehicles."""

from typing import Any

from django.db import transaction

from apps.core.demo_data import kit
from apps.fleet import services as fleet_services
from apps.workflow.models import Application

PASS_MARKS = {"written": 80, "oral": 70, "practical": 60}
FAIL_MARKS = {"written": 80, "oral": 70, "practical": 30}


def _sections(index: int) -> dict[str, Any]:
    who = kit.identity(index)
    return {
        "personal": {
            "name_bn": who.name_bn,
            "name_en": who.name_en,
            "father_name": who.father,
            "mother_name": who.mother,
            "mobile": who.mobile,
            "email": "",
            "blood_group": ("A+", "B+", "O+", "AB+")[index % 4],
        },
        "address": {
            "address": who.address,
            "ward": str(1 + index % 9),
            "thana": "কোতোয়ালী",
            "district": "ঢাকা",
            "post_code": "1100",
        },
    }


def has_application(index: int) -> bool:
    person = kit.find_person(index)
    return (
        person is not None
        and Application.objects.filter(type="DRIVING_LICENCE", applicant_person=person).exists()
    )


def submit_application(actor: Any, index: int) -> Any:
    """Submitted and the learner fee paid: waiting for the verification."""
    from apps.workflow import licence_apps

    applicant = kit.person(actor, index, as_driver=True)
    app = licence_apps.create(actor=actor, type="DRIVING_LICENCE", applicant=applicant)
    licence_apps.save_form(actor=actor, application=app, sections=_sections(index))
    app.refresh_from_db()
    kit.attach_required(actor, app)
    licence_apps.submit(actor=actor, application=app)
    app.refresh_from_db()
    kit.pay_unpaid(actor, app)
    return app


def _exam(actor: Any, app: Any, marks: dict[str, int]) -> None:
    from apps.driving import exam
    from apps.licensing import checklists
    from apps.licensing.enums import ChecklistKind

    run = checklists.start_run(actor=actor, application=app, kind=ChecklistKind.DL_EXAM)
    answers = [
        {"item": key, "number": str(marks.get(key.split(".")[0], 0))}
        for key in checklists.items_of(run.template)
    ]
    checklists.save_answers(actor=actor, run=run, answers=answers)
    exam.record_attempt(actor=actor, app=app, run=checklists.sign(actor=actor, run=run))
    app.refresh_from_db()


def one(actor: Any, index: int, outcome: str) -> bool:
    """``outcome``: LICENSED, LEARNER (the permit only) or FAILED (a failed exam)."""
    if has_application(index):
        return False
    with transaction.atomic():
        app = submit_application(actor, index)
        kit.approve(actor, app, "VERIFICATION")  # issues the learner permit
        if outcome == "FAILED":
            _exam(actor, app, FAIL_MARKS)
        elif outcome == "LICENSED":
            _exam(actor, app, PASS_MARKS)
            kit.approve(actor, app, "EXAM")
            kit.pay_unpaid(actor, app)
            kit.approve(actor, app, "DECISION")
    return True


def outcomes(counts: kit.Counts) -> list[str]:
    return (
        ["LICENSED"] * counts.drivers
        + ["LEARNER"] * counts.learners
        + ["FAILED"] * counts.failed_exams
    )


def stock(actor: Any, counts: kit.Counts) -> int:
    return sum(one(actor, kit.DRIVERS + i, outcome) for i, outcome in enumerate(outcomes(counts)))


def assign(actor: Any, counts: kit.Counts, registrations: list[Any]) -> int:
    """One licensed driver for each demo vehicle that has none."""
    made = 0
    for i, registration in enumerate(registrations[: counts.drivers]):
        vehicle = registration.vehicle
        driver = kit.find_person(kit.DRIVERS + i)
        if driver is None or vehicle.assignments.exists():
            continue
        fleet_services.assign_driver(
            actor=actor, vehicle=vehicle, driver_person_id=driver.pk, shift="DAY"
        )
        made += 1
    return made
