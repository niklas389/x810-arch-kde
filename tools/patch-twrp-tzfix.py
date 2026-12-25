#!/usr/bin/python3
# SPDX-License-Identifier: MIT
"""Make a TWRP recovery image for the SM-X810 boot on One UI 8/9 firmware.

One UI 9's devcfg gives TrustZone the I2C bus of the K250A secure element
(QUP SE10), its pins GPIO 64/65 and GPI DMA channel 5 (docs/STATUS.md). TWRP's
5.15 kernel touches all three and the tablet resets without a message. This
turns the bus off, reserves the pins and masks the channel in TWRP's device
trees.

    magiskboot unpack TWRP.img            # in an empty directory
    tools/patch-twrp-tzfix.py .           # patches ./dtb and ./recovery_dtbo
    magiskboot repack TWRP.img TWRP-tzfix.img

Every value is checked before it is changed: on an image that is already
patched, or a different one, the tool stops and changes nothing.
"""
import struct
import sys
from pathlib import Path

FDT_MAGIC = b'\xd0\x0d\xfe\xed'
DTBO_MAGIC = 0xd7b7ab1e
GPI_NODE = 'qcom,gpi-dma@800000'
MASK_OLD, MASK_NEW = 0x3e, 0x1e         # without channel 5
BUS_SYMBOL = 'qupv3_se10_i2c'
PINS_SYMBOL = 'tlmm'
PINS = (0x40, 0x41)                     # GPIO 64, 65


def props(blob):
    """Yield (node path, property name, value offset, length, offset of the
    length field) for every property of a flattened device tree."""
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
            length, name = struct.unpack_from('>2I', blob, p)
            start = off_str + name
            yield (list(path), blob[start:blob.index(b'\0', start)].decode(),
                   p + 8, length, p)
            p = (p + 8 + length + 3) & ~3
        elif token == 9:
            return


def overlay_targets(blob):
    """Map fragment name to the symbol it overlays."""
    found = {}
    for path, name, off, length, _ in props(blob):
        if path[-1] == '__fixups__':
            for ref in blob[off:off + length].split(b'\0'):
                if ref.endswith(b':target:0'):
                    found[ref.decode().split(':')[0].strip('/')] = name
    return found


def patch_base(data):
    """Mask GPI DMA channel 5 in every concatenated base device tree."""
    data, pos, count = bytearray(data), 0, 0
    while (pos := data.find(FDT_MAGIC, pos)) >= 0:
        total, = struct.unpack_from('>I', data, pos + 4)
        blob = bytes(data[pos:pos + total])
        for path, name, off, length, _ in props(blob):
            if path[-1] == GPI_NODE and name == 'qcom,gpii-mask':
                if blob[off:off + length] != struct.pack('>I', MASK_OLD):
                    raise SystemExit('dtb: unexpected qcom,gpii-mask')
                struct.pack_into('>I', data, pos + off, MASK_NEW)
                count += 1
        pos += total
    if not count:
        raise SystemExit('dtb: no GPI DMA controller found')
    return bytes(data), count


def patch_overlay(blob, index):
    blob, targets = bytearray(blob), overlay_targets(blob)
    bus = pins = None
    for path, name, off, length, len_off in props(bytes(blob)):
        if len(path) != 3 or path[2] != '__overlay__':
            continue
        symbol = targets.get(path[1])
        if symbol == BUS_SYMBOL and name == 'status':
            bus = (off, length)
        if symbol == PINS_SYMBOL and name == 'qcom,gpios-reserved':
            pins = (off, length, len_off)
    if pins is None:
        raise SystemExit(f'overlay {index}: no qcom,gpios-reserved')
    if bus is not None:
        off, length = bus
        if blob[off:off + length] != b'okay\0':
            raise SystemExit(f'overlay {index}: bus status is not "okay"')
        blob[off:off + length] = b'fail\0'
    off, length, len_off = pins
    cells = struct.unpack_from(f'>{length // 4}I', blob, off)
    if length % 4 or set(PINS) & set(cells):
        raise SystemExit(f'overlay {index}: pins already reserved')
    off_dt, off_str = struct.unpack_from('>2I', blob, 8)
    size_str, size_dt = struct.unpack_from('>2I', blob, 32)
    end = off + length
    if not (off_str >= off_dt + size_dt and end < off_dt + size_dt):
        raise SystemExit(f'overlay {index}: unexpected layout')
    # Two more cells at the end of the property; it is cell-aligned, so
    # everything behind it moves by exactly eight bytes.
    blob[end:end] = struct.pack('>2I', *PINS)
    struct.pack_into('>I', blob, len_off, length + 8)
    struct.pack_into('>I', blob, 4, len(blob))
    struct.pack_into('>I', blob, 12, off_str + 8)
    struct.pack_into('>I', blob, 36, size_dt + 8)
    return bytes(blob), bus is not None


def patch_dtbo(table):
    magic, _total, _hsize, esize, count, eoff = struct.unpack_from('>6I', table, 0)
    if magic != DTBO_MAGIC:
        raise SystemExit('recovery_dtbo: not a DTBO table')
    entries = [list(struct.unpack_from('>8I', table, eoff + k * esize))
               for k in range(count)]
    out = bytearray(table[:min(e[1] for e in entries)])
    buses = 0
    for k, entry in enumerate(entries):
        blob, bus = patch_overlay(table[entry[1]:entry[1] + entry[0]], k)
        buses += bus
        entry[0], entry[1] = len(blob), len(out)
        out += blob
    if not buses:
        raise SystemExit('recovery_dtbo: no overlay enables the bus')
    for k, entry in enumerate(entries):
        struct.pack_into('>8I', out, eoff + k * esize, *entry)
    struct.pack_into('>I', out, 4, len(out))
    if len(out) > len(table):
        raise SystemExit('recovery_dtbo: no room for the patched overlays')
    # magiskboot keeps the size of the section: pad to what it was.
    return bytes(out) + bytes(len(table) - len(out)), count, buses


def main(argv):
    if len(argv) != 2:
        print(__doc__, file=sys.stderr)
        return 2
    base, dtbo = Path(argv[1], 'dtb'), Path(argv[1], 'recovery_dtbo')
    new_base, masks = patch_base(base.read_bytes())
    new_dtbo, overlays, buses = patch_dtbo(dtbo.read_bytes())
    base.write_bytes(new_base)
    dtbo.write_bytes(new_dtbo)
    print(f'dtb: channel mask set in {masks} device tree(s)')
    print(f'recovery_dtbo: pins reserved in {overlays} overlay(s), bus off in {buses}')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
