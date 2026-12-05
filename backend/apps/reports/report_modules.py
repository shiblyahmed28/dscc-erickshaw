"""Which **module** a report row belongs to (X8.1).

The prompt asks for a ``module`` filter beside the date, the zone, the ward and the status:
*"Common filters: date range, zone, ward, module, status; scoped by role."*

No domain model carries a ``module`` column — the word belongs to the **permissions**
(``iam.Permission.module``), the **settings groups** (``settings_registry.GROUP_MODULES``) and the
**notification events** (the part of the event code before the dot). The rows of a report carry
their own discriminator instead, and this module says which module that discriminator means.

The codes are the system's own: ``core.modules.MODULE_CODES``. The ten of them are the officer
menu's groups, the settings' tabs and the Roles page's sections — so a filter on "the driving
module" means the same thing in a report as it does in the menu.

Three derivations, one per row family:

- an **application** by its ``type``;
- a **licence** by its ``kind``;
- a **fee** by its ``code``.

The mapping is deliberately **not** a guess: the licence module's fees carry the module in their
prefix (``MFR_*``, ``DL_*``, ``GAR_*``, ``CHG_*``), and the licence kinds are named after the
modules they serve.
"""

from typing import Any

from apps.core import modules

# ------------------------------------------------------------------ the applications

# the application types that belong to a module of their own; everything else (the registration
# chain, the services after registration, the retired driver card) is the registration module
APPLICATION_MODULE: dict[str, str] = {
    "MANUFACTURER_LICENCE": modules.MANUFACTURER,
    "MODEL_APPROVAL": modules.MANUFACTURER,
    "DRIVING_LICENCE": modules.DRIVING,
    "LICENCE_RENEWAL": modules.DRIVING,
    "GARAGE_LICENCE": modules.GARAGE,
    "FITNESS_RENEWAL": modules.POLICE_FITNESS,
}

# ------------------------------------------------------------------ the licences

LICENCE_MODULE: dict[str, str] = {
    "MANUFACTURER": modules.MANUFACTURER,
    "MODEL": modules.MANUFACTURER,
    "LEARNER": modules.DRIVING,
    "DRIVING": modules.DRIVING,
    "GARAGE": modules.GARAGE,
    "CHARGING": modules.GARAGE,
}

# ------------------------------------------------------------------ the fees

# the licence fees carry the module in their prefix (REVISION_X §5); the rest are the
# registration chain's, the fitness fee's or the enforcement fine's
FEE_PREFIX_MODULE: tuple[tuple[str, str], ...] = (
    ("MFR_", modules.MANUFACTURER),
    ("MODEL_", modules.MANUFACTURER),
    ("DL_", modules.DRIVING),
    ("GAR_", modules.GARAGE),
    ("CHG_", modules.GARAGE),
)
FEE_MODULE: dict[str, str] = {
    "FITNESS": modules.POLICE_FITNESS,
    "FINE": modules.ENFORCEMENT,
}
# the registration chain's own fees (the form, the registration, the renewal, the transfers,
# the services after registration) — the default, so only the exceptions are listed above
FEE_DEFAULT_MODULE = modules.REGISTRATION


def module_of_application(application_type: str) -> str:
    """The module an application belongs to."""
    return APPLICATION_MODULE.get(str(application_type), modules.REGISTRATION)


def module_of_licence(kind: str) -> str:
    """The module a licence belongs to."""
    return LICENCE_MODULE.get(str(kind), modules.LICENSING)


def module_of_fee(code: str) -> str:
    """The module a fee belongs to."""
    code = str(code)
    if code in FEE_MODULE:
        return FEE_MODULE[code]
    for prefix, module in FEE_PREFIX_MODULE:
        if code.startswith(prefix):
            return module
    return FEE_DEFAULT_MODULE


def is_licence_fee(code: str) -> bool:
    """Is this fee code one of the **licence** fees?

    The licence fees carry the module in their prefix (``MFR_*``, ``MODEL_*``, ``DL_*``, ``GAR_*``,
    ``CHG_*``) — REVISION_X §5. The registration chain's own fees (the form, the registration, the
    renewal), the fitness fee and the fine are **not** licence fees, so they are left out."""
    code = str(code)
    return any(code.startswith(prefix) for prefix, _module in FEE_PREFIX_MODULE)


def module_of_invoice_kind(kind: str) -> str:
    """The module an invoice belongs to, by its kind.

    An invoice is money, so it has no module of its own: the module is the one that **caused**
    the money. An application or a request invoice is the module of the application behind it;
    a fitness invoice is the police fitness module; a fine invoice is the enforcement module."""
    kind = str(kind)
    if kind == "FITNESS":
        return modules.POLICE_FITNESS
    if kind == "FINE":
        return modules.ENFORCEMENT
    if kind == "RENEWAL":
        return modules.REGISTRATION
    return modules.REGISTRATION


def module_of_invoice(invoice: Any) -> str:
    """The module of an invoice, read from what it is for.

    The invoice's **application** knows the module best — it is the thing that was applied for.
    Its **fee lines** know it too (the licence fees carry the module in their prefix), and they
    are the fallback for an invoice with no application behind it (a manual one)."""
    application = getattr(invoice, "application", None)
    if application is not None:
        module = APPLICATION_MODULE.get(str(application.type))
        if module:
            return module
    lines = getattr(invoice, "lines", None)
    if lines is not None:
        codes = [str(line.code) for line in lines.all()] if hasattr(lines, "all") else []
        for code in codes:
            module = module_of_fee(code)
            if module != FEE_DEFAULT_MODULE:
                return module
        if codes:
            return FEE_DEFAULT_MODULE
    return module_of_invoice_kind(str(getattr(invoice, "kind", "")))


def module_of_row(row: dict[str, Any]) -> str:
    """The module of a report row, from whatever the row happens to carry.

    The rows are built by different builders, so the row may name its module in more than one
    way. The order is fixed: an explicit ``module`` column wins, then the licence's kind, then
    the application's type, then the fee's code. A row that names none of them belongs to the
    registration module — the one every module starts from."""
    explicit = row.get("module")
    if explicit:
        return str(explicit)
    kind = row.get("licence_kind")
    if kind:
        return module_of_licence(str(kind))
    application_type = row.get("type") or row.get("application_type")
    if application_type:
        return module_of_application(str(application_type))
    fee_code = row.get("fee_code") or row.get("code")
    if fee_code:
        return module_of_fee(str(fee_code))
    return modules.REGISTRATION
