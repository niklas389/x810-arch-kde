# SPDX-License-Identifier: MIT
"""Upstream's translation tables, in the language Plasma shows.

Upstream picks its language by looking for GNOME Shell's catalogue
(galaxy_companion.i18n.desktop_language), so on a system without GNOME it
always chooses English.  Plasma follows the locale, and so does this: the
first wanted language that upstream's tables have.  Setting `_language` is
the one place this application reaches into an upstream module.
"""
from PySide6.QtCore import QLocale

from galaxy_companion import i18n as upstream
from galaxy_companion.translations import LANGUAGE_INDEX


def language_for(ui_languages):
    """"de" for ["de-DE", "en-US"]; English unless a table has the language."""
    for name in ui_languages:
        code = name.replace("_", "-").split("-", 1)[0].lower()
        if code == "en" or code in LANGUAGE_INDEX:
            return code
    return "en"


upstream._language = language_for(QLocale.system().uiLanguages())

_ = upstream._
