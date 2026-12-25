# SPDX-License-Identifier: MIT
"""Home: which device this is (upstream's home_page.py)."""
from PySide6.QtCore import Property, QObject

from galaxy_companion import device
from galaxy_companion import system_summary

from .i18n import _

# Shipped by upstream's package in the hicolor icon theme.
FORM_FACTOR_ICONS = {
    "tablet": "galaxy-companion-tablet",
    "phone": "galaxy-companion-phone",
    "foldable": "galaxy-companion-foldable",
}


def rows():
    unknown = _("Unknown")
    found = [
        {"title": _("Processor"), "value": system_summary.processor() or unknown},
        {"title": _("Memory"),
         "value": system_summary.marketed_memory(system_summary.memory_kib()) or unknown},
    ]
    system = system_summary.os_release().get("PRETTY_NAME")
    if system:
        found.append({"title": _("System"), "value": system})
    return found


class HomeBridge(QObject):
    def __init__(self, page_count, parent=None):
        super().__init__(parent)
        profile = device.current()
        self._device = {
            "name": profile.name,
            "model": profile.model,
            "icon": FORM_FACTOR_ICONS.get(profile.form_factor, FORM_FACTOR_ICONS["phone"]),
            "kind": {"tablet": _("Tablet"), "foldable": _("Foldable")}.get(
                profile.form_factor, _("Phone")),
        }
        self._rows = rows()
        # A home page with no other page beside it explains why it is alone.
        self._empty_note = "" if page_count > 1 else _(
            "Galaxy Companion did not find an S Pen, a keyboard cover, a vibration "
            "motor or a fingerprint reader on this {device}. A device profile can "
            "describe the hardware it cannot find on its own."
        ).format(device=profile.name)

    @Property("QVariantMap", constant=True)
    def device(self):
        return self._device

    @Property("QVariantList", constant=True)
    def rows(self):
        return self._rows

    @Property(str, constant=True)
    def emptyNote(self):
        return self._empty_note
