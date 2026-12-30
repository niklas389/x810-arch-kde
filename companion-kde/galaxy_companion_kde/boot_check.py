# SPDX-License-Identifier: MIT
"""What gts9p-boot-check of linux-gts9p found at this start, and the login
reminder about a storage that is not encrypted.

The results are a file that everybody may read.  They come from the system
that the checked partitions have started, so they show simple tampering and
prove nothing; the page says so."""
import os
from pathlib import Path

RESULT = "/var/lib/gts9p-arch/boot-check.result"
BOOT_ID = "/proc/sys/kernel/random/boot_id"
FORMAT = "1"
# The parts as the page names them, and the keys of the file that they stand for.
PARTS = (("Startup software", ("boot", "init_boot", "vendor_boot", "dtbo")),
         ("Startup verification", ("vbmeta",)),
         ("Recovery system", ("recovery",)),
         ("Encryption keys", ("header",)))
KEYS = ("start", "result", "encrypted", *(key for _title, keys in PARTS for key in keys))
# The worst first: a part shows the worst of its keys.
STATES = (("changed", "Changed"), ("unknown", "Can't be compared"),
          ("unreadable", "Couldn't be checked"), ("busy", "After encryption is complete"),
          ("recorded", "Saved for comparison"), ("ok", "Unchanged"))
# The startup software is compared with the installed package: another one is
# never confirmed as right.
CONFIRMABLE = ("vbmeta", "recovery", "header")


def read(path=None, boot_id=BOOT_ID):
    """The results of this start; None without any, {"error": why} for a file
    that is damaged, {} while the check of this start is still to come."""
    try:
        text = Path(path or RESULT).read_text(encoding="utf-8", errors="replace")
        start = Path(boot_id).read_text(encoding="ascii").strip()
    except FileNotFoundError:
        return None
    except OSError as error:
        return {"error": error.strerror}
    values = dict(line.split("=", 1) for line in text.splitlines() if "=" in line)
    words = [word for word, _text in STATES]
    if values.get("format") != FORMAT or any(key not in values for key in KEYS) or any(
            values[key] not in words for _title, keys in PARTS for key in keys):
        return {"error": "the results are damaged"}
    return values if values["start"] == start else {}


# Nothing to show: an older linux-gts9p without the check.
NONE = {"shown": False, "summary": "", "problem": "", "changed": "", "ownChange": False,
        "softwareChanged": False, "canConfirm": False, "rows": []}


def view(values):
    """What the page shows for one reading."""
    if values is None:
        return NONE
    if values.get("error"):
        return {**NONE, "shown": True, "summary": "Not available",
                "problem": f"Couldn't read the startup check: {values['error']}"}
    if not values:
        return {**NONE, "shown": True, "summary": "Runs shortly after startup"}
    rows, changed = [], []
    for title, keys in PARTS:
        found = [values[key] for key in keys]
        state, text = next(entry for entry in STATES if entry[0] in found)
        if title == "Encryption keys" and values["encrypted"] == "no" and state != "changed":
            continue
        rows.append({"title": title, "value": text})
        if state == "changed":
            changed.append(title.lower())
    return {
        "shown": True, "problem": "",
        "summary": {"ok": "No changes found", "changed": "Changes found"}.get(
            values["result"], "Not everything could be checked"),
        "changed": ", ".join(changed),
        "ownChange": any(values[key] == "changed" for key in CONFIRMABLE),
        "softwareChanged": "startup software" in changed,
        "canConfirm": any(values[key] in ("changed", "unknown") for key in CONFIRMABLE),
        "rows": rows,
    }


def _reminder_off():
    """The file that gts9p-security-notice looks for."""
    config = os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config"
    return Path(config) / "gts9p-security/no-encryption-reminder"


def reminder():
    return not _reminder_off().exists()


def set_reminder(enabled):
    """Raises OSError."""
    file = _reminder_off()
    if enabled:
        file.unlink(missing_ok=True)
    else:
        file.parent.mkdir(parents=True, exist_ok=True)
        file.touch()
