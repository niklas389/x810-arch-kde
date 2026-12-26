#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Pack tools/twrp/merge-update-binary as a TWRP ZIP: all of the SM-X810's
storage for Linux.  Flashes nothing.  The same input gives the same file.

  make-merge-zip.py OUTPUT.zip
"""
import hashlib
import stat
import sys
import zipfile
from pathlib import Path

CONTRACT = ("# X810-MERGE-CONTRACT: rewrites gpt entries 34 and 35, "
            "clears the start of linuxroot, formats userdata")
FOLDER = "META-INF/com/google/android/"


def main():
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    script = (Path(__file__).parent / "twrp/merge-update-binary").read_bytes()
    if CONTRACT not in script.decode().splitlines():
        raise SystemExit("the script does not carry its contract line")
    out = Path(sys.argv[1])
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, data, mode in ((FOLDER + "update-binary", script, 0o755),
                                 (FOLDER + "updater-script", b"# see update-binary\n", 0o644)):
            info = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
            info.create_system = 3
            info.external_attr = (stat.S_IFREG | mode) << 16
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, data)
    print(hashlib.sha256(out.read_bytes()).hexdigest(), out.name)


if __name__ == "__main__":
    main()
