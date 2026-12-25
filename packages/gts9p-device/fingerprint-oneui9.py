#!/usr/bin/python3
# SPDX-License-Identifier: MIT
"""Adapt upstream's fingerprint services to One UI 8/9 firmware.

There TrustZone owns the K250A secure element's bus (docs/STATUS.md): the
kernel's bus driver `snvm` must never load, /dev/k250a does not exist, and the
kernel only switches the element's supply rail (module gts9p_k250a_power).
The element accepts the trusted app's one initialisation only after a fresh
power-on, so the rail is cycled right before the secure start of each boot.

    fingerprint-oneui9.py ROOT      (package directory or /)

Fails if upstream's files no longer look as expected.  Running it twice
changes nothing.
"""
import sys
from pathlib import Path

EDITS = {
    'usr/libexec/ubuntu-gts9u-fingerprint-secure': (
        ("'qcom_spss', 'spss_utils', 'spcom', 'snvm', 'qcomtee')",
         "'qcom_spss', 'spss_utils', 'spcom', 'gts9p_k250a_power', 'qcomtee')"),
        ("        for module in MODULES:\n            command('modprobe', module)\n",
         "        # Fresh power-on of the K250A for the trusted app's KV2_INIT.\n"
         "        subprocess.run(('modprobe', '-r', 'gts9p_k250a_power'), timeout=10)\n"
         "        time.sleep(1)\n"
         "        for module in MODULES:\n            command('modprobe', module)\n"),
    ),
    'usr/lib/systemd/system/ubuntu-gts9u-qcomtee.service': (
        ('ExecStart=/sbin/modprobe snvm\n', ''),
    ),
    'usr/lib/systemd/system/fprintd.service.d/10-gts9u-el721.conf': (
        ('# HwVault rebuilds its volatile key cache from the K250A secure element before\n'
         '# dualfp can encrypt or decrypt a template.\n'
         'DeviceAllow=/dev/k250a rw\n', ''),
    ),
}


def main(root):
    for name, edits in EDITS.items():
        path = Path(root, name)
        text = path.read_text()
        for old, new in edits:
            marker = new or None
            if marker and marker in text:
                continue
            if old not in text:
                if not new and 'snvm' not in text and 'k250a' not in text:
                    continue
                sys.exit(f'{name}: expected text not found: {old.splitlines()[0]!r}')
            text = text.replace(old, new, 1)
        if 'snvm' in text or '/dev/k250a' in text:
            sys.exit(f'{name}: still refers to snvm or /dev/k250a')
        path.write_text(text)
        print(f'{name}: adapted')


if __name__ == '__main__':
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
