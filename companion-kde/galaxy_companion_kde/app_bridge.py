# SPDX-License-Identifier: MIT
"""What the window itself needs: its pages, its About data, translations."""
from dataclasses import asdict
import os

from PySide6.QtCore import Property, QObject, Slot

from galaxy_companion import VERSION as UPSTREAM_VERSION
from galaxy_companion import device
from galaxy_companion import system_summary

from . import VERSION, pages
from .i18n import _

# Upstream's project, whose logic and wording this window uses.
UPSTREAM_URL = "https://github.com/kat1ewolf/galaxy-companion"


def person(name, task, web_address):
    """One entry of the About page's lists; it reads every key."""
    return {"name": name, "task": task, "webAddress": web_address,
            "emailAddress": "", "ocsUsername": ""}


def about_data(profile):
    """Kirigami.AboutPage's aboutData, with what upstream's About window says
    about the device.  Upstream's hardware lines (S Pen, cover keyboard) are
    left out: the S Pen and Cover keyboard pages show them."""
    summary = system_summary.rows()
    details = [
        "License: MIT",
        f"Galaxy Companion logic: {UPSTREAM_VERSION}",
        f"Device: {profile.name} ({profile.id})",
        f"Device profile: {profile.profile_path or 'none (generic device)'}",
        f"Features: {', '.join(sorted(profile.features)) or 'none'}",
    ]
    credits = [person("@agcarbajo", _("Original port creator"), "https://github.com/agcarbajo")]
    port = profile.port
    if port.get("name"):
        credits.append(person(port["name"], _("Hardware enablement"), port.get("website", "")))
    return {
        "displayName": "Galaxy Companion",
        "componentName": "galaxy-companion-kde",
        "productName": "",
        "desktopFileName": "galaxy-companion-kde",
        "programLogo": "io.github.agcarbajo.GalaxyCompanion",
        "version": VERSION,
        "shortDescription": _("Hardware settings for the {device}.").format(device=profile.name),
        "otherText": system_summary.text(summary) + "\n\n" + "\n".join(details),
        "homepage": UPSTREAM_URL,
        "bugAddress": "",
        "copyrightStatement": _("Galaxy Companion contributors"),
        "licenses": [],
        "authors": [],
        "credits": credits,
        "translators": [],
        "components": [],
    }


class AppBridge(QObject):
    def __init__(self, parent=None):
        super().__init__(parent)
        profile = device.current()
        self._pages = [asdict(page) for page in pages.available(profile)]
        self._about = about_data(profile)

    @Property("QVariantList", constant=True)
    def pages(self):
        return self._pages

    @Property("QVariantMap", constant=True)
    def aboutData(self):
        return self._about

    @Property(str, constant=True)
    def initialPage(self):
        """GALAXY_COMPANION_PAGE opens the window on a page, as upstream's
        does: for looking at a page where nothing can tap the sidebar."""
        wanted = os.environ.get("GALAXY_COMPANION_PAGE")
        return wanted if any(page["name"] == wanted for page in self._pages) else "home"

    @Slot(str, result=str)
    def tr(self, message):
        return _(message)
