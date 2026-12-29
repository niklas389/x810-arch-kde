# Fingerprint on Arch (SM-X810, One UI 9) — carry-over checklist

> **State on 2026-12-25 (newer than the rest of this file):** enrolment,
> verify and unlock on Plasma's lock screen work on the tablet with One UI 9
> firmware. The allowlist and the hard rule below are unchanged and stay in
> force. Details and what is still open: docs/STATUS.md.

Status 2026-12-24: the blocker is understood and the code change is written. What
remains is packaging (build two things from source instead of repacking RPMs),
then staged on-tablet validation. Nothing below has run on the tablet yet.

**Hard rule:** do not flash or access the tablet without the owner's explicit
confirmation. All on-tablet steps are owner-run and start read-only.

## STOP — HwVault commands: the only ones you may send

The HwVault TA exposes credential **writes**, Weaver (lock-screen credential)
writes, firmware updates, factory reset, and an **irreversible SAKM lock**.
Sending any of them can brick fingerprint, wipe enrolment, destroy the device's
lock-screen credential store, or permanently lock the secure element.

**Rule: allowlist only.** Code, probes, and experiments may send ONLY these
read-only commands. Treat every other command ID as forbidden — no exceptions,
no "just to see".

| May send (read-only) | ID |
|---|---|
| `KV1_GET_CRED` | `0x2762` |
| `KV1_GET_RAMDON` (nonce) | `0x2760` |
| `KV2_INIT` | `0x277B` |
| `KV2_DEINIT` | `0x277C` |
| `KV2_TEST_I2C` | `0x2774` |
| `KV2_GET_INFO` | `0x2775` |
| `KV2_GET_APP_INFO` | `0x2778` |
| `KV2_GET_SAKM_PROVISION_STATUS` | `0x277D` |
| `SIGN_GET` / `VERIFY_GET` (vault crypto, no SE write) | `0x2714` / `0x2715` |

`KV2_SELF_TEST` (`0x2776`) is probably read-only but its handler was **not**
decompiled — do not send it until confirmed.

**The Weaver tool has a list of its own** (owner, 2026-12-29; the rule is in
`CLAUDE.md`, "Weaver"). `tools/weaver-probe` alone may also send
`WEAVER_GET_CONFIG` (`0x2726`) and `WEAVER_GET_THROTTLE_TIME` (`0x2730`), both
read-only, and for the slot tests of `docs/ENCRYPTION-PLAN.md`, stage 4:
the read `0x2766` and the write `0x2767` for slots 15 and 14 only (the
trusted app has no handler for `0x2727`/`0x2728`), `WEAVER_UPDATE`
(`0x2729`) only while a wait is pending, and `SET_MIGRATION_DATA` (`0x2769`,
owner, 2026-12-29) only to seed state 1 for slot 15 or 14, every other state
byte zero; the write after it stores record 8 in the element's credential
store, which the owner has accepted. `0x2768` stays forbidden for that tool
too. For
everything else in this file these stay what the tables say: the driver, the
secure owner and the fingerprint probe refuse them. That tool has its own
sender (`weaver_send()`) and its own check
(`tools/weaver-probe/check-weaver-commands`).

**Enforced twice**, so that a mistake cannot reach TrustZone:

- `packages/gts9p-fingerprint/0002-el721-qtee-hwvault-command-allowlist.patch`:
  `hwvault_send()`, the only function that sends to the HwVault TA, refuses
  every command that is not in the table above (driver, secure owner, probe).
- `packages/gts9p-fingerprint/check-hwvault-commands`: run by the package build
  and by the probe's `build.sh` before anything is compiled; fails on any
  number in the command range `0x2700..0x27ff` that is not in the table, on a
  missing check in `hwvault_send()`, and on a second send path.

To allow another command, all three lists (this table, the patch, the checker)
have to change together, after the command's handler has been decompiled.

**NEVER send (destructive — this is not exhaustive; anything off the allowlist
above is also forbidden):**

| Never | ID | Why |
|---|---|---|
| `KV2_PROVISION_AND_LOCK_SAKM` | `0x277E` | **irreversibly locks key material** |
| `KV_FW_UPDATE_WITH_MANIFEST` | `0x2781` | SE firmware update |
| `KV1_PUT_CRED` / `KV1_DEL_CRED` | `0x2761` / `0x2763` | write/delete credential |
| `KV1_FACTORY_RESET` | `0x2764` | `grdg_factoryReset` |
| `KV1_ENHANCED_WEAVER_WRITE` | `0x2767` | writes Weaver (lock-screen cred) |
| `KV1_ENHANCED_WEAVER_MIGRATION` / `SET_MIGRATED` | `0x2768` / `0x2769` | Weaver migration |
| legacy `PUT/DELETE_CRED`, `PUT/DELETE_PERSISTENT_CRED` | `0x271E 0x2720 0x2721 0x2723` | write/delete |
| legacy `GENERATE/SET_HWVAULT_ROT`, `SET_KDM` | `0x271B 0x271C 0x2718` | root-of-trust / KDM |
| legacy `WEAVER_WRITE/UPDATE/INIT` | `0x2729 0x2728 0x2725` | Weaver writes |
| legacy `SECNVM_PROVISION/UPDATE_FW(_MANIFEST)/REMOVE_APPS` | `0x272D 0x272C 0x2734 0x272E` | provision / FW / remove |
| legacy `SIGN_REQUEST_FOR_SECNVM_PUT/DELETE`, `FACTORY_RESET` | `0x2716 0x2717 0x2724` | signed writes / reset |

Full command map and reasoning: the findings doc (next).

## The fix in one paragraph

One UI 9 moved the K250A secure-element I²C bus into TrustZone, so `/dev/k250a`
is gone and upstream's libfprint flow (Linux shuttling signed blobs to the SE on
every `fprintd` open) cannot work. The One UI 9 `hwvault` TA drives and powers
the K250A itself and exposes read-only commands that replace the two SE
round-trips. The fix routes those two operations through the TA instead of
`/dev/k250a`; everything downstream (enrol/verify, templates) is unchanged, and
**no kernel driver or regulator change is needed**. Full evidence, command IDs,
TLV layouts and the destructive-command blocklist:
`device/fingerprint-research/ONEUI9-HWVAULT-FINDINGS.md`.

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
