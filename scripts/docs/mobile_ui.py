"""DOC1: drives the app on the emulator through adb (used by mobile_shots.sh). Standard library.

    mobile_ui.py show                    # what is on screen, one element per line
    mobile_ui.py tap <regex> [<regex>…]  # tap the first element matching any of them
    mobile_ui.py wait <regex>
    mobile_ui.py shot <file.png>
"""

import os
import re
import subprocess
import sys
import time
import xml.etree.ElementTree as ET

ADB = os.environ.get("ADB") or os.path.expanduser("~/Android/Sdk/platform-tools/adb")


def adb(*args: str, binary: bool = False):
    done = subprocess.run([ADB, *args], capture_output=True, check=False)
    return done.stdout if binary else done.stdout.decode(errors="replace")


def nodes() -> list[tuple[str, str, tuple[int, int]]]:
    """(label, class, centre) of every labelled or editable element on screen."""
    adb("shell", "uiautomator", "dump", "/sdcard/ui.xml")
    xml = adb("exec-out", "cat", "/sdcard/ui.xml")
    if not xml.startswith("<?xml"):
        return []
    found = []
    for node in ET.fromstring(xml).iter("node"):
        label = " ".join(
            v for v in (node.get("text"), node.get("content-desc"), node.get("hint")) if v
        )
        kind = node.get("class", "").rsplit(".", 1)[-1]
        if not label and kind != "EditText":
            continue
        x1, y1, x2, y2 = map(int, re.findall(r"\d+", node.get("bounds", "[0,0][0,0]")))
        found.append((label.replace("\n", " | "), kind, ((x1 + x2) // 2, (y1 + y2) // 2)))
    return found


def find(patterns: list[str], timeout: float = 30) -> tuple[int, int] | None:
    """The centre of the first element matching the first pattern that matches anything."""
    end = time.monotonic() + timeout
    while True:
        on_screen = nodes()
        for pattern in patterns:
            for label, kind, centre in on_screen:
                if re.search(pattern, label) or re.search(pattern, f"<{kind}>"):
                    return centre
        if time.monotonic() > end:
            return None
        time.sleep(1)


def main() -> None:
    command, *args = sys.argv[1:]
    if command == "show":
        for label, kind, centre in nodes():
            print(kind, centre, label[:90])
    elif command in ("tap", "wait"):
        at = find(args, float(os.environ.get("UI_TIMEOUT", "30")))
        if at is None:
            raise SystemExit(f"not on screen: {args}")
        if command == "tap":
            adb("shell", "input", "tap", str(at[0]), str(at[1]))
            time.sleep(1.5)
    elif command == "shot":
        time.sleep(2)
        with open(args[0], "wb") as out:
            out.write(adb("exec-out", "screencap", "-p", binary=True))
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main()
