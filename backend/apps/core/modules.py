"""The modules of the system (REVISION_X §4, X3.5): the officer menu groups, the settings tabs and
the Roles page are organised by them. Every permission, settings group and menu item names one.
``licensing`` is the shared engine (licences, appointments, checklists, committees) that the
manufacturer, driving and garage modules use."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Module:
    code: str
    name_bn: str
    name_en: str


REGISTRATION = "registration"
POLICE_FITNESS = "police_fitness"
ENFORCEMENT = "enforcement"
MANUFACTURER = "manufacturer"
DRIVING = "driving"
GARAGE = "garage"
RIDE = "ride"  # RD1: DSCC Ride
LICENSING = "licensing"
FINANCE = "finance"
REPORTS = "reports"
ADMINISTRATION = "administration"

# in the order of REVISION_X §4
MODULES: tuple[Module, ...] = (
    Module(REGISTRATION, "নিবন্ধন", "Registration"),
    Module(POLICE_FITNESS, "পুলিশ ফিটনেস", "Police fitness"),
    Module(ENFORCEMENT, "ট্রাফিক আইন প্রয়োগ", "Traffic enforcement"),
    Module(MANUFACTURER, "প্রস্তুতকারক", "Manufacturer"),
    Module(DRIVING, "ড্রাইভিং লাইসেন্স", "Driving licence"),
    Module(GARAGE, "গ্যারেজ ও চার্জিং", "Garage and charging"),
    Module(LICENSING, "লাইসেন্সিং", "Licensing"),
    Module(RIDE, "ই-রিকশা যাত্রা", "E-rickshaw rides"),
    Module(FINANCE, "অর্থ", "Finance"),
    Module(REPORTS, "প্রতিবেদন", "Reports"),
    Module(ADMINISTRATION, "প্রশাসন", "Administration"),
)
MODULE_CODES: tuple[str, ...] = tuple(m.code for m in MODULES)
