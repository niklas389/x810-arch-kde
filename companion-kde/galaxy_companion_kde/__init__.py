# SPDX-License-Identifier: MIT
"""Galaxy Companion for KDE Plasma: a Kirigami window over upstream's logic.

Upstream's toolkit-free modules (the `galaxy_companion` package of the
galaxy-companion package) are imported from where they are installed, never
copied.  GALAXY_COMPANION_LIB names another directory holding that package,
for tests and for running from a checkout.
"""
import os
import sys

VERSION = "0.4.0"

UPSTREAM_LIB = os.environ.get("GALAXY_COMPANION_LIB", "/usr/lib/galaxy-companion")
if UPSTREAM_LIB not in sys.path:
    sys.path.append(UPSTREAM_LIB)
