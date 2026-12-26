# ruff: noqa: RUF001
# ruff: noqa: E501
"""Definitions of every question and KPI, in both languages, mirroring BUSINESS_RULES.md §8. The API
returns them next to each number so a figure is never shown without what it means and where it
comes from."""

from typing import Any

_REG = "fleet_registration (ACTIVE, SUSPENDED) via rpt_vehicle_status"

QUESTIONS: dict[str, dict[str, Any]] = {
    "Q1": {
        "bn": "সিটি কর্পোরেশনের অধীনে নিবন্ধিত গাড়ি: নিবন্ধন সক্রিয় বা স্থগিত।",
        "en": "Registered under the city corporation: registrations that are ACTIVE or SUSPENDED.",
        "source": _REG,
    },
    "Q2": {
        "bn": "এখন আইনত চলার যোগ্য: নিবন্ধন সক্রিয় ও মেয়াদে, ফিটনেস সনদ বৈধ, কোনো নবায়ন মেয়াদোত্তীর্ণ নয়।",
        "en": "Legally eligible now: registration active and in date, a valid fitness certificate, no overdue renewal.",
        "source": "rpt_vehicle_status.legally_eligible (same rules as compliance.eligibility)",
    },
    "Q3": {
        "bn": "অঞ্চল ও ওয়ার্ডভিত্তিক সংখ্যা: অঞ্চল = নিবন্ধনের অঞ্চল; ওয়ার্ড = প্রাথমিক গ্যারেজের ওয়ার্ড (না থাকলে মালিকের বর্তমান ওয়ার্ড)।",
        "en": "Per zone and ward: zone = the registration's zone; ward = ward of the primary garage (else the owner's present ward).",
        "source": _REG,
    },
    "Q4": {
        "bn": "প্রতিটি গাড়ির মালিক: বর্তমান মালিকানার সারি।",
        "en": "Owner of each vehicle: the current ownership row.",
        "source": "fleet_vehicleownership (open period)",
    },
    "Q5": {
        "bn": "মালিকপ্রতি গাড়ি: Q1 মালিক অনুযায়ী গোনা; সীমার ওপরে হলে চিহ্নিত।",
        "en": "Vehicles per owner: Q1 grouped by current owner; owners above the limit are flagged.",
        "source": "rpt_vehicle_status.owner_vehicle_count, rule MAX_REG_PER_NID",
    },
    "Q6": {
        "bn": "বর্তমান চালক: শিফট অনুযায়ী খোলা চালক নিয়োগ।",
        "en": "Current drivers: open driver assignments by shift.",
        "source": "fleet_driverassignment (open period)",
    },
    "Q7": {
        "bn": "মেয়াদোত্তীর্ণ বা বকেয়া পাওনা: মেয়াদোত্তীর্ণ নবায়ন বছর; বকেয়া = অপরিশোধিত চালানের ব্যালেন্সের যোগফল।",
        "en": "Expired or outstanding payments: cycles OVERDUE; arrears = sum of unpaid invoice balances.",
        "source": "compliance_annualcycle, finance_invoice",
    },
    "Q8": {
        "bn": "ফিটনেস মেয়াদোত্তীর্ণ: নিবন্ধিত গাড়ি যার বৈধ, মেয়াদোত্তীর্ণ নয় এমন ফিটনেস সনদ নেই।",
        "en": "Expired fitness: registered vehicles without a VALID, unexpired certificate.",
        "source": "compliance_fitnesscertificate",
    },
    "Q9": {
        "bn": "অনুমোদিত অঞ্চল/রুটের বাইরে চলা: নির্ধারিত সময়ে স্ক্যান, যার ফল অঞ্চলের বাইরে বা সীমাবদ্ধ সড়কে।",
        "en": "Operating outside the authorised zone or route: scans in the period with result OUT_OF_ZONE or on a restricted road.",
        "source": "ops_field_scan (GPS tracking arrives in P9)",
    },
    "Q10": {
        "bn": "স্থগিত বা শাস্তিপ্রাপ্ত: এখন স্থগিত নিবন্ধন; আর নির্ধারিত সময়ে মামলা হয়েছে এমন নিবন্ধন (প্রত্যাহার করা মামলা বাদে)।",
        "en": "Suspended or penalised: registrations SUSPENDED now, and those with a case filed in the period (withdrawn left out).",
        "source": "fleet_registration; enforcement_enfcase",
    },
    "Q11": {
        "bn": "আদায়কৃত রাজস্ব: সফল পেমেন্ট থেকে ফেরত বাদ দিয়ে, ফি, মাধ্যম ও অঞ্চলভিত্তিক; অর্থবছর জুলাই–জুন।",
        "en": "Revenue collected: successful payments minus refunds paid out, by fee, channel and zone; financial year July to June.",
        "source": "finance_payment minus finance_refund",
    },
    "Q12": {
        "bn": "সর্বোচ্চ ঘনত্ব: অঞ্চল ও ওয়ার্ডভিত্তিক Q1; অঞ্চলভিত্তিক স্ক্যান।",
        "en": "Highest concentration: Q1 by zone and ward; scans per zone.",
        "source": _REG + "; ops_field_scan",
    },
    "Q13": {
        "bn": "নির্দিষ্ট সময়ে চলমান: পর্যবেক্ষিত = সাম্প্রতিক স্ক্যান করা আলাদা নিবন্ধন (জানালা নিয়ম থেকে); সক্রিয় = দীর্ঘ জানালা; ট্র্যাকড = জিপিএস (P9)। উৎসসহ সবসময় লেবেল করা।",
        "en": "Operating at a time: Observed = distinct registrations scanned in the recent window (from rules); Active = longer window; Tracked = GPS (P9). Always labelled with its source.",
        "source": "ops_field_scan; rules OBSERVED_WINDOW_HOURS, ACTIVE_WINDOW_DAYS",
    },
}

KPIS: dict[str, dict[str, str]] = {
    "registered": {"bn": "নিবন্ধিত গাড়ি", "en": "Registered vehicles"},
    "eligible": {"bn": "আইনত যোগ্য", "en": "Legally eligible"},
    "not_eligible": {"bn": "আইনত অযোগ্য", "en": "Not eligible"},
    "overdue": {"bn": "নবায়ন মেয়াদোত্তীর্ণ", "en": "Renewal overdue"},
    "fitness_expired": {"bn": "ফিটনেস নেই বা মেয়াদোত্তীর্ণ", "en": "Fitness missing or expired"},
    "suspended": {"bn": "স্থগিত", "en": "Suspended"},
    "owners_over_limit": {"bn": "সীমা ছাড়ানো মালিক", "en": "Owners over the limit"},
    "observed": {"bn": "পর্যবেক্ষিত (সাম্প্রতিক স্ক্যান)", "en": "Observed (recent scans)"},
    "out_of_zone": {"bn": "অঞ্চলের বাইরে স্ক্যান", "en": "Out-of-zone scans"},
    "in_review": {"bn": "পর্যালোচনায় আবেদন", "en": "Applications in review"},
    "sla_breached": {"bn": "সময়সীমা অতিক্রান্ত আবেদন", "en": "Applications past their deadline"},
    "revenue": {"bn": "রাজস্ব", "en": "Revenue"},
}
