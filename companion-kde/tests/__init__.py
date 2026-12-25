# SPDX-License-Identifier: MIT
"""Tests that need no tablet: the bridges against upstream's modules, with
the hardware those modules read replaced by files in a temporary directory.

    GALAXY_COMPANION_LIB=<dir holding upstream's galaxy_companion package> \\
        python3 -m unittest discover -s tests -t .
"""
import os

# Before anything imports upstream's device module or creates the application.
os.environ["GALAXY_COMPANION_DEVICE"] = "gts9pwifi"
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
