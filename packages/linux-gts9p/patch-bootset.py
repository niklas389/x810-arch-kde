#!/usr/bin/python3
# SPDX-License-Identifier: MIT
"""Make upstream's Linux boot set safe for One UI 8/9 firmware.

One UI 9's devcfg gives TrustZone the I2C bus of the K250A secure element
(QUP SE10, i2c@888000), its pins GPIO 64/65 and GPI DMA channel 5 of
dma-controller@800000 (docs/STATUS.md).  A kernel that touches them is reset
without a message.  Upstream's device tree was made for One UI 7 firmware, so
this reserves the pins and masks the channel, as Samsung's own One UI 9 device
tree does.  The bus is already disabled there; that is checked.

    patch-bootset.py ANDROID_DIR     (…/usr/lib/modules/<release>/android)

Patches the device tree in boot.img and vendor_boot.img in place and rewrites
SHA256SUMS.  Running it twice changes nothing.
"""
import hashlib
import struct
import sys
from pathlib import Path

FDT_MAGIC = b'\xd0\x0d\xfe\xed'
TLMM = 'pinctrl@f100000'
GPI = 'dma-controller@800000'
BUS = 'i2c@888000'
RESERVED = (36, 4, 64, 2)       # <first count> pairs
CHANNEL_MASK = 0x1E             # 0x3e without channel 5


def props(blob):
    """Yield (node name, property name, value offset, length, offset of the
    length field) for every property."""
    off_dt, off_str = struct.unpack_from('>2I', blob, 8)
    p, path = off_dt, []
    while True:
        token, = struct.unpack_from('>I', blob, p)
        p += 4
        if token == 1:
            end = blob.index(b'\0', p)
            path.append(blob[p:end].decode())
            p = (end + 4) & ~3
        elif token == 2:
            path.pop()
        elif token == 3:
            length, name_off = struct.unpack_from('>2I', blob, p)
            name_end = blob.index(b'\0', off_str + name_off)
            yield path[-1], blob[off_str + name_off:name_end].decode(), p + 8, length, p
            p = (p + 8 + length + 3) & ~3
        elif token == 9:
            return
        elif token != 4:
            raise SystemExit(f'bad device tree token {token:#x}')


def find(blob, node, name):
    hits = [h for h in props(blob) if h[0] == node and h[1] == name]
    if len(hits) != 1:
        raise SystemExit(f'{node}/{name}: found {len(hits)} times, expected once')
    return hits[0][2:]


def patch_dtb(dtb):
    """The patched device tree, or the same bytes if it is already patched."""
    blob = bytearray(dtb)
    value, length, _ = find(blob, BUS, 'status')
    if bytes(blob[value:value + length]) != b'disabled\0':
        raise SystemExit(f'{BUS} is not disabled in this device tree')

    value, length, _ = find(blob, GPI, 'dma-channel-mask')
    mask, = struct.unpack_from('>I', blob, value)
    if length != 4 or mask not in (0x3E, CHANNEL_MASK):
        raise SystemExit(f'{GPI}: unexpected dma-channel-mask {mask:#x}')
    struct.pack_into('>I', blob, value, CHANNEL_MASK)

    value, length, length_at = find(blob, TLMM, 'gpio-reserved-ranges')
    cells = struct.unpack_from(f'>{length // 4}I', blob, value)
    if cells == RESERVED:
        return bytes(blob)
    if cells != RESERVED[:2]:
        raise SystemExit(f'{TLMM}: unexpected gpio-reserved-ranges {cells}')
    # Grow the property by two cells: the structure block comes before the
    # strings block, so only the header's sizes and the strings offset move.
    total, off_dt, off_str = struct.unpack_from('>3I', blob, 4)
    size_str, size_dt = struct.unpack_from('>2I', blob, 32)
    end = value + length
    if not (off_dt < end <= off_dt + size_dt <= off_str and total == len(blob)):
        raise SystemExit('device tree layout is not struct-then-strings')
    extra = struct.pack('>2I', *RESERVED[2:])
    blob[end:end] = extra
    struct.pack_into('>I', blob, length_at, length + len(extra))
    struct.pack_into('>I', blob, 4, total + len(extra))
    struct.pack_into('>I', blob, 12, off_str + len(extra))
    struct.pack_into('>I', blob, 36, size_dt + len(extra))
    return bytes(blob)


def patch_image(path, size_field):
    """Replace the one device tree inside an Android boot image.  size_field
    is the offset of the little-endian size that covers it."""
    image = bytearray(path.read_bytes())
    start = image.find(FDT_MAGIC + b'\0')   # totalsize < 16 MiB
    if start < 0 or image.find(FDT_MAGIC + b'\0', start + 4) >= 0:
        raise SystemExit(f'{path.name}: expected exactly one device tree')
    old_len, = struct.unpack_from('>I', image, start + 4)
    new = patch_dtb(bytes(image[start:start + old_len]))
    grow = len(new) - old_len
    if any(image[start + old_len:start + old_len + grow]):
        raise SystemExit(f'{path.name}: no padding after the device tree')
    page = 4096
    if (start + old_len - 1) // page != (start + len(new) - 1) // page:
        raise SystemExit(f'{path.name}: the device tree would cross a page')
    image[start:start + len(new)] = new
    size, = struct.unpack_from('<I', image, size_field)
    struct.pack_into('<I', image, size_field, size + grow)
    path.write_bytes(image)
    return grow


def main():
    directory = Path(sys.argv[1])
    boot, vendor_boot = directory / 'boot.img', directory / 'vendor_boot.img'
    if boot.read_bytes()[:8] != b'ANDROID!' or vendor_boot.read_bytes()[:8] != b'VNDRBOOT':
        raise SystemExit('not an Android boot set')
    # boot v4: kernel_size (the gzip kernel with the device tree appended) at 8.
    # vendor_boot v4: dtb_size at 2100.
    for path, field in ((boot, 8), (vendor_boot, 2100)):
        print(f'{path.name}: device tree {"patched" if patch_image(path, field) else "already patched"}')
    sums = directory / 'SHA256SUMS'
    lines = []
    for line in sums.read_text().splitlines():
        name = line.split()[-1]
        lines.append(f'{hashlib.sha256((directory / name).read_bytes()).hexdigest()}  {name}')
    sums.write_text('\n'.join(lines) + '\n')


if __name__ == '__main__':
    main()
