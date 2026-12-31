# Rules for the secure element's trusted app (HwVault)

The fingerprint reader works on this tablet: enrolment, lock screen and `sudo`
([STATUS.md](STATUS.md)). It needs Samsung's trusted app `hwvault`, which also has
commands that destroy data or lock the secure element for good. This page says
which commands may be sent. It is a rule, not a task list; the file keeps its old
name because code and checks refer to it. How the reader was brought up is in
[the log](log/2026-12-24-fingerprint-checklist.md).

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

The full command map is in private notes, not in this repository.

## How the reader works without `/dev/k250a`

One UI 9 moved the bus of the secure element (K250A) into TrustZone, so Linux
cannot reach the chip directly any more, and the port's `libfprint`, which passed
signed messages to it, stopped working. The `hwvault` app of the same firmware
powers and drives the chip itself, and has read-only commands that replace the
two exchanges `libfprint` needs. `packages/gts9p-fingerprint` sends those.
Enrolment, comparison and templates are unchanged, and no kernel driver for the
chip is needed.

Only this read-only path is used. Commands that write, provision, lock, delete,
reset or update firmware are never sent.
