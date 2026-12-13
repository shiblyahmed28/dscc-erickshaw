from django.db import models
from django.utils.translation import gettext_lazy as _


class PageKind(models.TextChoices):
    HOME = "HOME", _("Home page")
    SERVICE = "SERVICE", _("Service page")
    PAGE = "PAGE", _("Ordinary page")


class MenuPlace(models.TextChoices):
    TOP = "TOP", _("Top menu")
    FOOTER = "FOOTER", _("Footer")
    BOTH = "BOTH", _("Top menu and footer")
    NONE = "NONE", _("Not in a menu")


class BlockType(models.TextChoices):
    TEXT = "TEXT", _("Text")
    STEPS = "STEPS", _("Steps")
    CHECKLIST = "CHECKLIST", _("Checklist")
    FEE_TABLE = "FEE_TABLE", _("Fee table")
    PICTURE_GUIDE = "PICTURE_GUIDE", _("Picture guide")
    FAQ = "FAQ", _("Questions and answers")
    NOTICES = "NOTICES", _("Notices")
    CONTACT = "CONTACT", _("Contact")
    CTA = "CTA", _("Button")
    # the home page's own parts (the mockup's layout); each one is a block so it can be moved
    HERO = "HERO", _("Hero")
    SERVICE_CARDS = "SERVICE_CARDS", _("Service cards")
    STATUS_CHECK = "STATUS_CHECK", _("Application status check")
    HELP_BAND = "HELP_BAND", _("Help band")


class MediaKind(models.TextChoices):
    IMAGE = "IMAGE", _("Image")
    DOCUMENT = "DOCUMENT", _("Document (PDF)")


# colours and icons the shell knows (the mockup's tokens; the shell draws the icons)
COLOURS = ("green", "blue", "brown", "plum", "gold")
ICONS = (
    "erickshaw",
    "driving",
    "manufacturer",
    "garage",
    "info",
    "phone",
    "search",
    "user",
    "check",
)
ACTORS = ("you", "dscc", "police", "committee")
SCREEN_TEMPLATES = (
    "signup",
    "otp",
    "choose",
    "pay",
    "form",
    "docs",
    "done",
    "track",
    "collect",
)
