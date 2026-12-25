# SPDX-License-Identifier: MIT
"""The keys of the "Simulate a key" action: Linux evdev codes, stored as
"29+42+30" (modifiers first).

Upstream keeps this table in galaxy_companion/key_selector.py, which cannot
be imported here because it is also its GTK chooser.  tests/test_actions.py
compares the two, so a change upstream is noticed.
"""
from PySide6.QtCore import Qt

from .i18n import _

MODIFIERS = {
    29: "Ctrl",
    42: "Shift",
    56: "Alt",
    100: "AltGr",
    125: "Super",
}

KEY_ROWS = (
    (("Esc", 1), ("F1", 59), ("F2", 60), ("F3", 61), ("F4", 62),
     ("F5", 63), ("F6", 64), ("F7", 65), ("F8", 66), ("F9", 67),
     ("F10", 68), ("F11", 87), ("F12", 88)),
    (("`", 41), ("1", 2), ("2", 3), ("3", 4), ("4", 5), ("5", 6),
     ("6", 7), ("7", 8), ("8", 9), ("9", 10), ("0", 11), ("-", 12),
     ("=", 13), ("⌫", 14)),
    (("Tab", 15), ("Q", 16), ("W", 17), ("E", 18), ("R", 19),
     ("T", 20), ("Y", 21), ("U", 22), ("I", 23), ("O", 24),
     ("P", 25), ("[", 26), ("]", 27), ("\\", 43)),
    (("Caps Lock", 58), ("A", 30), ("S", 31), ("D", 32), ("F", 33),
     ("G", 34), ("H", 35), ("J", 36), ("K", 37), ("L", 38),
     (";", 39), ("'", 40), ("Enter", 28)),
    (("Shift", 42), ("Z", 44), ("X", 45), ("C", 46), ("V", 47),
     ("B", 48), ("N", 49), ("M", 50), (",", 51), (".", 52),
     ("/", 53), ("↑", 103)),
    (("Ctrl", 29), ("Super", 125), ("Alt", 56), ("Space", 57),
     ("AltGr", 100), ("←", 105), ("↓", 108), ("→", 106)),
    (("Insert", 110), ("Home", 102), ("Page Up", 104), ("Delete", 111),
     ("End", 107), ("Page Down", 109), ("Print", 99), ("Menu", 127),
     ("Pause", 119)),
)

KEY_NAMES = {code: label for row in KEY_ROWS for label, code in row}
KEY_NAMES.update(MODIFIERS)

# A modifier pressed on a physical keyboard, as Qt names it.
QT_MODIFIERS = {
    Qt.Key.Key_Control: 29,
    Qt.Key.Key_Shift: 42,
    Qt.Key.Key_Alt: 56,
    Qt.Key.Key_AltGr: 100,
    Qt.Key.Key_Meta: 125,
    Qt.Key.Key_Super_L: 125,
    Qt.Key.Key_Super_R: 125,
}
# Qt's native scan code on Wayland and X11 is the XKB keycode: evdev plus 8.
XKB_OFFSET = 8
LAST_CODE = 767


def key_width(label):
    """How wide upstream's chooser draws a key, in its pixels."""
    if label == "Space":
        return 220
    if len(label) >= 7:
        return 82
    if len(label) >= 4:
        return 66
    return 48


def parse_chord(value):
    try:
        codes = tuple(int(part) for part in value.split("+") if part)
    except ValueError:
        return ()
    if not codes or len(codes) > 8 or any(code < 1 or code > LAST_CODE for code in codes):
        return ()
    return codes


def chord_label(value):
    codes = parse_chord(value)
    if not codes:
        return _("No key selected")
    return " + ".join(_(KEY_NAMES.get(code, _("Key {code}").format(code=code))) for code in codes)


def chord(modifiers, key):
    """The stored form: the modifiers in the table's order, then the key."""
    codes = [code for code in MODIFIERS if code in modifiers]
    if key:
        codes.append(key)
    return "+".join(map(str, codes))


def split_chord(value):
    """(modifiers, key) of a stored chord; key 0 when it has none."""
    codes = parse_chord(value)
    key = next((code for code in reversed(codes) if code not in MODIFIERS), 0)
    return [code for code in MODIFIERS if code in codes], key


def physical_key(qt_key, scan_code):
    """A key pressed on a real keyboard: ("modifier", code), ("key", code),
    or None for one that has no evdev code."""
    if qt_key in QT_MODIFIERS:
        return "modifier", QT_MODIFIERS[qt_key]
    code = scan_code - XKB_OFFSET
    if 1 <= code <= LAST_CODE:
        return "key", code
    return None
