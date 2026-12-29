# 2026-12-24: the steps to the fingerprint stack

The checklist as it was carried out; all three steps are done (2026-12-25).
The rules on HwVault commands are not here but in
[FINGERPRINT-TODO.md](../FINGERPRINT-TODO.md).

## Already in the repo

- Patch: `packages/gts9p-fingerprint/0001-el721-qtee-oneui9-k250a-in-trustzone.patch`
  — applies cleanly to upstream `packaging/libfprint/el721-qtee.c` (verified with
  `patch -p1` and `-p3`). Replaces `k250a_open_and_nonce`→`KV1_GET_RAMDON (0x2760)`
  and `k250a_get_credential`→`KV1_GET_CRED (0x2762)`, adds `KV2_INIT (0x277b)`,
  deletes the `/dev/k250a` code. Syntax/type-checked against glib; not yet
  compiled against the QTEE SDK (not installed on the laptop).
- Probe: `tools/fingerprint-probe/` (`el721-kv2-probe.c`, `build.sh`,
  `README.md`) — read-only, for step 2 below.

## TODO 1 — build libfprint + secure owner FROM SOURCE with the patch

`el721-qtee.c` is compiled in **two** places, and the Arch image currently takes
**both as prebuilt RPMs** (`packages/gts9p-fingerprint/PKGBUILD` repacks
kat1ewolf's RPMs). Both must be rebuilt from source with the patch applied:

1. **libfprint** (the EL721 driver, per-open restore). Source = kat1ewolf's
   libfprint fork that the `libfprint-1.94.100-1.gts9p1` RPM is built from (locate
   it; likely a `kat1ewolf/libfprint` branch or the `gts9p-fedora-packages`
   sources). Apply the patch to its vendored `el721-qtee.c`, build with meson,
   package for Arch. This replaces the RPM repack in the PKGBUILD for the
   `libfprint` member. `fprintd`/`fprintd-pam` can stay as-is.
2. **secure owner** (`ubuntu-gts9u-fingerprint-secure-owner`, boot-time restore).
   It is `#include "el721-qtee.c"` and is built by the upstream
   `packages/gts9p-fingerprint/gts9p-fingerprint.spec` `%build` line. Add the
   patch to that build (or to the `el721-qtee.c` it copies in `prepare`) and
   build it in the Arch PKGBUILD from source instead of repacking.

Keep `el721-qtee.c` identical in both builds — apply the same single patch to both.

Shared build dependency for the secure owner (and the probe): the
`gts9p-qtee-static` SDK (`libqcomtee.a`, `libqcbor.a`, headers) — package or
vendor it for Arch; it is aarch64.

## TODO 2 — read-only probe on the tablet (first validation, owner-run)

Build and run `tools/fingerprint-probe/` (see its README). It sends
only `KV2_INIT`, `KV2_TEST_I2C`, `KV2_GET_INFO`, `KV1_GET_RAMDON`. Good result:
status word 0 + version bytes + a 32-byte nonce — proves the TA reaches and
powers the SE. If the KV2 commands return a non-zero status, the TA likely needs
the keymaster controller + SPU DMA buffer bound first (as the secure owner does);
extend the probe's setup to mirror `el721-secure-owner.c` and retry. This is the
main known unknown.

## TODO 3 — enable the stack and run the full path (owner-run)

Only after TODO 2 looks right:

- Service/module (most already done per `docs/STATUS.md`):
  - drop `snvm` from `MODULES` in `ubuntu-gts9u-fingerprint-secure`;
  - drop `modprobe snvm` from `ubuntu-gts9u-qcomtee.service`;
  - remove `DeviceAllow=/dev/k250a`;
  - un-mask `fprintd`, `ubuntu-gts9u-qcomtee`, `ubuntu-gts9u-fingerprint-secure`
    (they are masked now).
- Boot: the secure owner should restore credentials {0,1,11} and print
  `SECURE_READY`. Then `fprintd-enroll` + `fprintd-verify`.
- Done = encrypted template + `enroll-completed` + a verify match (upstream's bar).
- KDE lock-screen integration is a separate, still-open item (see `STATUS.md`).

## Known unknowns / risks

- Whether KV2/KV1 need keymaster+SPU bound first (TODO 2 settles it).
- Whether credential 11's enrolment survived the earlier factory reset; if wiped,
  first-time enrolment must work, not just restore. `KV1_GET_CRED` will report it.
- Response status tag assumed to be `0x01000001`; the probe dump confirms it.
- Never emit a write/provision/lock/delete/factory-reset/firmware-update command
  (blocklist in the findings doc). Read-only path only.
