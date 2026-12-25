"""The seeded texts promised payment names that are switched off and said "call us" without a
number. Only the seeded sentences are replaced; a text an administrator wrote stays. A published
version is never edited: when the live one holds such a sentence, a new version is published."""

from django.db import migrations
from django.utils import timezone

TEXTS = {
    "বিকাশ, নগদ, রকেট বা কার্ড": "মোবাইল ব্যাংকিং বা কার্ড",
    "bKash, Nagad, Rocket or card": "Mobile banking or card",
    "বিকাশ, নগদ, রকেট বা ব্যাংক কার্ড দিয়ে।": "মোবাইল ব্যাংকিং বা ব্যাংক কার্ড দিয়ে।",
    "By bKash, Nagad, Rocket or bank card.": "By mobile banking or bank card.",
    "বিকাশ, নগদ, রকেট বা কার্ড বেছে নিন।": "মোবাইল ব্যাংকিং বা কার্ড বেছে নিন।",
    "Choose bKash, Nagad, Rocket or card.": "Choose mobile banking or card.",
    "<p>বিকাশ, নগদ, রকেট, ব্যাংক কার্ড বা অফিসের কাউন্টারে।</p>": (
        "<p>মোবাইল ব্যাংকিং, ব্যাংক কার্ড বা অফিসের কাউন্টারে।</p>"
    ),
    "<p>By bKash, Nagad, Rocket, bank card or at the office counter.</p>": (
        "<p>By mobile banking, bank card or at the office counter.</p>"
    ),
    "ফোন করুন, আমরা ধাপে ধাপে সাহায্য করব। অথবা নিকটস্থ অঞ্চল অফিসে আসুন।": (
        "নিকটস্থ অঞ্চল অফিসে আসুন, আমরা ধাপে ধাপে সাহায্য করব।"
    ),
    "Call us and we will help step by step. Or come to your nearest zone office.": (
        "Come to your nearest zone office and we will help step by step."
    ),
}


def swap(value, texts):
    if isinstance(value, dict):
        return {k: swap(v, texts) for k, v in value.items()}
    if isinstance(value, list):
        return [swap(v, texts) for v in value]
    return texts.get(value, value) if isinstance(value, str) else value


def _apply(apps, texts):
    HomeBlock = apps.get_model("homepage", "HomeBlock")
    HomeVersion = apps.get_model("homepage", "HomeVersion")
    for block in HomeBlock.objects.all():
        data = swap(block.data, texts)
        if data != block.data:
            block.data = data
            block.save(update_fields=["data"])
    live = HomeVersion.objects.order_by("-version").first()
    if live is None:
        return
    snapshot = swap(live.snapshot, texts)
    if snapshot != live.snapshot:
        HomeVersion.objects.create(
            version=live.version + 1,
            snapshot=snapshot,
            note="Corrected payment and help texts",
            published_at=timezone.now(),
        )


def forward(apps, schema_editor):
    _apply(apps, TEXTS)


def backward(apps, schema_editor):
    _apply(apps, {new: old for old, new in TEXTS.items()})


class Migration(migrations.Migration):
    dependencies = [("homepage", "0001_x108_homepage_content")]

    operations = [migrations.RunPython(forward, backward)]
