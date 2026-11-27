"""Compliance background jobs (beat schedule in settings; times are Asia/Dhaka)."""

from typing import Any

from celery import shared_task

from . import jobs


@shared_task(name="compliance.generate_cycles")
def generate_cycles() -> dict[str, int]:
    """01:00: open the renewal cycles that are due and invoice them."""
    return jobs.generate_cycles()


@shared_task(name="compliance.update_cycle_status")
def update_cycle_status() -> dict[str, int]:
    """01:30: COMPLIANT / OVERDUE status and the 60/30/7-day reminders."""
    return jobs.update_cycle_status()


@shared_task(name="compliance.expire_certificates")
def expire_certificates() -> dict[str, int]:
    """02:30: valid fitness certificates past their date become EXPIRED."""
    return jobs.expire_certificates()


@shared_task(name="compliance.fitness_renewal_reminders")
def fitness_renewal_reminders() -> dict[str, int]:
    """03:00: tell owners 60/30/7 days (Police setting) before the fitness certificate ends."""
    return jobs.fitness_renewal_reminders()


@shared_task(name="compliance.end_of_life")
def end_of_life() -> dict[str, Any]:
    """02:45: cancel registrations past their economic life; warn owners 90 and 30 days ahead."""
    return jobs.end_of_life()
