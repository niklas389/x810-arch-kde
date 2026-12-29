# HwVault / K250A read-only probe (One UI 9)

`el721-kv2-probe.c` is the first, **read-only** on-tablet check for the One UI 9
fingerprint path. It confirms the HwVault TA can reach and power the K250A from
inside TrustZone, so libfprint no longer needs `/dev/k250a`. Background and the
full command map: `device/fingerprint-research/ONEUI9-HWVAULT-FINDINGS.md` (private) and `docs/FINGERPRINT-TODO.md`.

## What it does — and does not

Sends only these HwVault commands, all read-only:

| Command | ID | Meaning |
|---|---|---|
| `KV2_INIT` | `0x277b` | bring up the TA's internal I²C/GRDG stack (idempotent) |
| `KV2_TEST_I2C` | `0x2774` | probe the SE bus |
| `KV2_GET_INFO` | `0x2775` | fw/hw/bootloader versions |
| `KV1_GET_RAMDON` | `0x2760` | one 32-byte CREATE_NONCE |

With the argument `weaver-info` it sends `KV2_INIT`, `KV2_GET_INFO`,
`KV2_GET_APP_INFO` (`0x2778`, channel 1, type 0: the trusted app selects the
element's Weaver applet and reads its 256 bytes of information) and
`KV2_DEINIT`, and nothing else. The element takes one `KV2_INIT` per power-on:
switch its rail off and on before (`modprobe -r gts9p_k250a_power`, `modprobe
gts9p_k250a_power`), and keep fprintd from running meanwhile.

It **never** sends a write/provision/lock/delete/factory-reset/firmware-update
command. It does not enrol, and writes nothing to the secure element. The hard
blocklist of destructive command IDs is in the findings doc.

## Build

aarch64 only. Build on the tablet, or cross-compile with `CC`. Needs the
`gts9p-qtee-static` SDK (`libqcomtee.a`, `libqcbor.a`, headers) — the same
dependency `gts9p-fingerprint` already uses.

```sh
UPSTREAM=/path/to/fedora-galaxy-tab-s9-plus \
QTEE=/usr/lib/gts9p-qtee \
./build.sh
```

The script copies the upstream `el721-qtee.[ch]` + `el721-*.h` into a scratch
tree, applies the patches of `packages/gts9p-fingerprint` there (never touching
the checkout), runs `check-hwvault-commands` over the result and the probe, and
links against the QTEE static libs. With the second patch the driver's
`hwvault_send()` itself refuses any command that is not on the read-only
allowlist, so a mistake in the probe cannot reach TrustZone.

## Run (authorised, owner's own device)

Run it as the fingerprint service user with access to `/dev/tee0`. Expected good
result: `KV2_INIT ok`, `KV2_TEST_I2C` / `KV2_GET_INFO` return a status word of 0
with version bytes, and `KV1_GET_RAMDON` prints 32 non-zero nonce bytes.

### If it fails

- `hwvault load failed` → the TA segments aren't where `el721_qtee_firmware_directory()`
  expects; check provisioning (`/var/lib/ubuntu-gts9u/fingerprint/firmware`).
- Non-zero status on the KV2 commands → the TA may need the keymaster controller
  and the SPU DMA buffer bound first (as the secure owner does) before it will
  touch the SE. If so, extend the probe's setup to mirror
  `el721-secure-owner.c` (lookup `keymaster64`, `qc_command` Configure,
  `bind_spu_buffer`) before the KV2 calls. This is the main known unknown.
- A transport error with no status usually means `/dev/tee0` or the qcomtee
  listener isn't up (`ubuntu-gts9u-qcomtee` must have run).

Report back the raw output; the status words and tag dumps tell us whether to
proceed to the full patched path (restore {0,1,11} → enrol → verify).
