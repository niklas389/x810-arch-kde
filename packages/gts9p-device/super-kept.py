#!/usr/bin/python3
# SPDX-License-Identifier: MIT
"""Build step: let the readers of `super` use the kept copy (gts9p-super-keep)
when `super` no longer holds Android's partitions, because it is swap now."""
import sys

path = sys.argv[1]
text = open(path, encoding='utf-8').read()


def replace(old, new):
    global text
    if text.count(old) != 1:
        sys.exit(f'{path}: expected once: {old.splitlines()[0]!r}')
    text = text.replace(old, new)


replace("MOUNT_ROOT = Path('/run/ubuntu-gts9u-fingerprint-provision')\n",
        "MOUNT_ROOT = Path('/run/ubuntu-gts9u-fingerprint-provision')\n"
        "# The files an installation needs from `super`, kept before it became swap\n"
        "# (gts9p-super-keep): one directory for each logical partition.\n"
        "SUPER_KEPT = Path('/var/lib/gts9p-super')\n")
replace("    def __enter__(self):\n        if self.image:\n",
        "    def __enter__(self):\n"
        "        if self.extent and self.extent[0] == 'kept':\n"
        "            return self.extent[1]\n"
        "        if self.image:\n")
replace("def super_extent(name):\n    device = BY_LABEL / 'super'\n",
        "def super_extent(name):\n"
        "    try:\n"
        "        return super_extent_on_disk(name)\n"
        "    except ProvisionError as error:\n"
        "        if not (SUPER_KEPT / name).is_dir():\n"
        "            raise\n"
        "        log('%s; reading the kept copy of %s' % (error, name))\n"
        "        return 'kept', SUPER_KEPT / name, name\n"
        "\n\n"
        "def super_extent_on_disk(name):\n    device = BY_LABEL / 'super'\n")
open(path, 'w', encoding='utf-8').write(text)
