"""DOC1: manifest.json, manifest.md and the zip from what the capture left in ``out/``.

    python3 -I build_manifest.py <out-dir> <zip-path>

Only images that a shot of the list produced are packed; a shot without one is listed as skipped,
with the reason. Standard library only.
"""

import json
import struct
import sys
import zipfile
from pathlib import Path
from typing import Any

LANGS = ("en", "bn")
USE = {"P": "proposal", "M": "manual"}
ROLES = {
    "public": "Visitor (not signed in)",
    "main": "Citizen (e-rickshaw owner)",
    "booking": "Citizen (e-rickshaw owner)",
    "documents": "Citizen (applicant)",
    "limit": "Citizen (owner at the per-NID limit)",
    "tracker": "Citizen (applicant)",
    "profile": "Citizen (e-rickshaw owner)",
    "dscc_admin": "DSCC administrator",
    "officer": "DSCC officer",
    "cro": "Chief Revenue Officer",
    "data_entry_operator": "Data entry operator (counter)",
    "collection_desk": "Collection desk",
    "police_inspector": "Police inspector",
    "police_countersigner": "Police countersigner",
    "case_officer": "Police case officer",
    "committee_chair": "Committee chair",
    "committee_member": "Committee member",
    "dl_examiner": "Driving examiner",
    "garage_inspector": "Garage inspector",
    "manufacturer": "Manufacturer administrator",
    "limited": "Zone help desk (a custom role)",
}


def image_size(path: Path) -> tuple[int, int]:
    data = path.read_bytes()
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return struct.unpack(">II", data[16:24])
    if data[:2] == b"\xff\xd8":
        at = 2
        while at + 9 < len(data):
            marker = data[at + 1]
            if marker in (0xC0, 0xC1, 0xC2):
                height, width = struct.unpack(">HH", data[at + 5 : at + 9])
                return width, height
            at += 2 + struct.unpack(">H", data[at + 2 : at + 4])[0]
    raise ValueError(f"not a PNG or JPEG: {path}")


def result_of(out: Path, name: str) -> dict[str, Any]:
    path = out / "results" / f"{name}.json"
    return json.loads(path.read_text()) if path.exists() else {}


def entries(out: Path) -> tuple[list[dict[str, Any]], list[dict[str, str]]]:
    images: list[dict[str, Any]] = []
    skipped: list[dict[str, str]] = []
    for shot in json.loads((out / "shots.json").read_text()):
        if shot.get("skip"):
            skipped.append(
                {"id": shot["id"], "language": "all", "title": shot["title_en"], "reason": shot["skip"]}
            )
            continue
        portal = shot["portal"]
        if portal == "documents":
            wanted = [("document", f"pdf/{shot['id']}")]
        elif portal == "mobile":
            wanted = [(lang, f"mobile/{shot['id']}-{lang}") for lang in LANGS]
        else:
            wanted = [(lang, f"{lang}/{shot['id']}") for lang in LANGS]
        for language, name in wanted:
            found = result_of(out, name)
            file = out / found["file"] if "file" in found else None
            if file is None or not file.exists():
                reason = found.get("skipped", "not captured")
                skipped.append(
                    {"id": shot["id"], "language": language, "title": shot["title_en"], "reason": reason}
                )
                continue
            own = "bn" if language == "bn" else "en"
            width, height = image_size(file)
            entry = {
                "id": shot["id"],
                "file": found["file"],
                "language": language,
                "title": shot[f"title_{own}"],
                "caption": shot[f"caption_{own}"],
                "portal": portal,
                "role": ROLES.get(found.get("role", shot["role"]), found.get("role", shot["role"])),
                "url_path": found.get("url", ""),
                "used_in": [USE[letter] for letter in shot["use"]],
                "width": width,
                "height": height,
            }
            if language == "document":
                entry["title_bn"] = shot["title_bn"]
                entry["caption_bn"] = shot["caption_bn"]
            images.append(entry)
    return images, skipped


def cell(text: object) -> str:
    return str(text).replace("|", "\\|")


def markdown(images: list[dict[str, Any]], skipped: list[dict[str, str]]) -> str:
    lines = [
        "# Screenshots",
        "",
        f"{len(images)} images. All records and people in them are invented demonstration data.",
        "",
        "| ID | File | Language | Title | What it shows | Role | URL path | Used in | Size |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for e in images:
        lines.append(
            "| "
            + " | ".join(
                cell(v)
                for v in (
                    e["id"],
                    e["file"],
                    e["language"],
                    e["title"],
                    e["caption"],
                    e["role"],
                    e["url_path"],
                    ", ".join(e["used_in"]),
                    f"{e['width']}×{e['height']}",
                )
            )
            + " |"
        )
    lines += ["", "## Skipped", "", "| ID | Language | Title | Reason |", "| --- | --- | --- | --- |"]
    lines += [
        f"| {s['id']} | {s['language']} | {cell(s['title'])} | {cell(s['reason'])} |" for s in skipped
    ]
    return "\n".join(lines) + "\n"


def main() -> None:
    out, target = Path(sys.argv[1]), Path(sys.argv[2])
    images, skipped = entries(out)
    manifest = {"images": images, "skipped": skipped}
    (out / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n")
    (out / "manifest.md").write_text(markdown(images, skipped))
    target.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as zipped:
        for name in ["manifest.json", "manifest.md", *(e["file"] for e in images)]:
            zipped.write(out / name, name)
    folders: dict[str, int] = {}
    for e in images:
        folder = e["file"].split("/")[0]
        folders[folder] = folders.get(folder, 0) + 1
    print(f"images per folder: {folders}")
    print(f"skipped: {len(skipped)}")
    for s in skipped:
        print(f"  {s['id']} ({s['language']}): {s['reason']}")
    print(f"{target}: {target.stat().st_size / 1_000_000:.1f} MB")


if __name__ == "__main__":
    main()
