#!/usr/bin/python3 -I
# SPDX-License-Identifier: MIT
"""Keep the initial ramdisk's success line off the screen.

    quiet-initramfs.py RAMDISK_IN RAMDISK_OUT     (both unpacked, cpio "newc")

Upstream's init says "root ... is ...; starting the system" on the screen and
in the kernel log.  It shows as a line of text ahead of the boot splash; the
kernel log is enough.  Failures still go to both.  Only the init file changes;
the archive is edited in place because unpacking it would need root for
dev/console.  An archive already changed comes out as it is.
"""
import sys

OLD = b'say "root $root is $device; starting the system"\n'
NEW = b'echo "gts9p-initramfs: root $root is $device; starting the system" > /dev/kmsg\n'


def pad(n):
    return -n % 4


def main(source, target):
    with open(source, 'rb') as f:
        data = f.read()
    at, found = 0, False
    while True:
        if data[at:at + 6] != b'070701':
            sys.exit('not a newc archive at offset %d' % at)
        size, names = int(data[at + 54:at + 62], 16), int(data[at + 94:at + 102], 16)
        name = data[at + 110:at + 110 + names - 1]
        body = at + 110 + names + pad(110 + names)
        if name in (b'init', b'./init'):
            found = True
            text = data[body:body + size]
            if text.count(OLD) == 1:
                text = text.replace(OLD, NEW)
                data = (data[:at + 54] + b'%08X' % len(text) + data[at + 62:body] + text +
                        b'\0' * pad(len(text)) + data[body + size + pad(size):])
                size = len(text)
            elif text.count(NEW) != 1:
                sys.exit('init has changed: neither the old nor the new line is in it')
        if name == b'TRAILER!!!':
            break
        at = body + size + pad(size)
    if not found:
        sys.exit('no init in the archive')
    with open(target, 'wb') as f:
        f.write(data)


if __name__ == '__main__':
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(*sys.argv[1:])
