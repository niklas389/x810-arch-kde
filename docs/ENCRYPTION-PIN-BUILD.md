# Weaver interface + Tier C build guide (self-contained)

Build the encrypted-root + boot-time PIN without disassembling Samsung code
again. Everything the interface needs — commands, TLV framing, session
order, the gate, the slot semantics, the safety rules — is here. The *why*
(threat model, the Tier A/B/C choice, the honest security ceiling) is in
`docs/ENCRYPTION-PIN-ANALYSIS.md`. The disassembly evidence — the TA
function/address map — is deliberately not in the repo; it is with the firmware
off-repo, for spot-checking a fact against the binary.

Status (2026-12-29, evening): §5.2's recipe **works on the tablet**. The owner
added `0x2769` to the Weaver rule (state 1, slot 15 or 14) and approved the
record; seed, write and read of slot 15 passed with a test key, the bare read
passed after a restart, and the fingerprint works beside it. Waits are measured
(§8). Where this guide still speaks of `0x2769` as not allowlisted (§2, §5.3, §9)
it is older than that decision. **CLAUDE.md alone says what may be sent**; stages
and next steps are in `docs/ENCRYPTION-PLAN.md`.

Read `docs/FINGERPRINT-TODO.md` and `docs/SAFETY.md` before any on-device step.
The §9 rules are absolute.

---

## 1. What you're building

Encrypt root with **LUKS2 / dm-crypt** (`CONFIG_DM_CRYPT=y` is built in;
`cryptsetup` already ships in the image). Unlock it at boot with a PIN typed on
an on-screen pad, where the PIN's guess-resistance comes from a
**hardware-throttled Weaver slot** in the K250A secure element — the same thing
Android does. Key model:

```
secret      = 32 random bytes, generated once, never stored in the clear
wkey        = argon2id(PIN, per-device salt)           # ≤ 32 bytes
provision   : WEAVER_WRITE(slot, wkey, secret)         # one time
LUKS slot A : unlocked by `secret`                              # on the tablet: 0
LUKS slot B : unlocked by a long OFFLINE recovery passphrase   # non-negotiable; on the tablet: 2
boot        : PIN → wkey → WEAVER_READ(slot, wkey) → secret → cryptsetup open root
```

Why it is safe at rest: the LUKS key-slot is opened by the 32-byte
high-entropy `secret`, so **a disk image alone is infeasible to break whatever
the PIN length**. The PIN only matters on the tablet, where the element
throttles wrong guesses. The recovery passphrase is the escape if the element
is ever unreadable (factory reset, eSE wipe); it must exist and be tested before
any Weaver write.

Ceiling, state it to the owner plainly: the bootloader is unlocked and cannot be
relocked, and the early boot is not verified, so **evil-maid is not stopped**
— an attacker who takes the tablet, tampers the pad to capture the PIN, and
returns it defeats any boot-PIN scheme here. This protects data at rest on a
device taken once (lost/stolen, powered off), not one handled and given back.
See ANALYSIS for the full argument.

---

## 2. The command set

HwVault is one TA reached over qcomtee; commands are selected by a 16-bit id in
the first word of the TLV request. The interface uses only these:

| id | name | role | allowlist |
|---|---|---|---|
| `0x277B` | `KV2_INIT` | power the element and ready it for a weaver op | read-only ✓ |
| `0x277C` | `KV2_DEINIT` | power off | read-only ✓ |
| `0x2778` | `KV2_GET_APP_INFO` | `channel=1` selects the weaver applet, returns a 256-B info blob — liveness probe | read-only ✓ |
| `0x2726` | `WEAVER_GET_CONFIG` | slot count + key/value sizes | read-only ✓ |
| `0x2730` | `GET_THROTTLE_TIME` | current pending wait (ms) | read-only ✓ |
| `0x2766` | `WEAVER_READ` | **the live read** | write-class, slots 14/15 only |
| `0x2767` | `WEAVER_WRITE` | **the live write** | write-class, slots 14/15 only |
| `0x2769` | `SET_MIGRATION_DATA` | seed a slot's **RAM** migration-state byte (handler touches no applet); we seed `1` for the device-encrypted build (§5.1) or `4` for the raw alternative (§5.4) | **needs owner allowlist — §5.3** |
| `0x2729` | `WEAVER_UPDATE` | applet maintenance; One UI sends it on the read path | only while a wait is pending on our slot |

`0x2766`/`0x2767` are the live read/write on this build — **not** `0x2727`/`0x2728`,
which return 1000 (command-not-found). CLAUDE.md and `tools/weaver-probe` already
name `0x2766`/`0x2767`; no id reconciliation is outstanding.

Everything else is off-limits (§9). Note `WV_FEATURE 0x2735` (a result-cache
toggle) is **not** used and not allowlisted, but it must stay off or reads/writes
misbehave — see §5. **Against an *unseeded* slot `0x2766`/`0x2767` both fail (write
100000, read 100007); seed the slot's state first (§5.1/§5.2) and they work.**

---

## 3. Transport — TLV framing and tags

Request and reply are a list of items `[u32 tag][u32 len][bytes]`. The tag's
high byte is the type: `0x01` = integer (u32, inline), `0x02` = bytes. The first
u32 of the request payload is the command id. This is the exact framing
`tools/weaver-probe` / the fingerprint path already use, so reuse that code.

Weaver tags:

```
request  0x010000CC  SLOT_ID   (int)        read, write
         0x020000C8  KEY       (bytes)       read, write
         0x020000C9  VALUE     (bytes)       write
reply    0x020000C9  VALUE     (bytes)       read, on the correct key
         0x010000CA  TIME_OUT  (int, ms)     read, throttle
         0x010000CB  FAILURE_COUNT (int)       seen on the tablet
         0x010000CD  RESULT        (int)       0 right key, 2 wrong key, 3 throttled
         0x020000CE  CONFIG    (bytes, 3: [slots][key_size][value_size])
```

`get_config` and `get_throttle_time` carry **no** status item — success/failure
is the command return code. A **read** reply does carry RESULT / TIME_OUT /
FAILURE_COUNT as items. No host-side signing is needed for any Weaver command
(unlike the fingerprint credential path's 77-byte signed request).

KV2 probe tags: `channel 0x01000195` (int), `type 0x01000196` (int);
`GET_APP_INFO` returns its 256-B blob as `0x02000191`.

---

## 4. Slot limits and element guarantees

The TA brings the element up and talks to the weaver applet itself; the client
never sends an applet-level command, only the §2 TLV commands. A normal weaver
read/write is served by a different applet from the one holding the fingerprint,
so it does not touch the fingerprint credential.

**Limits, confirmed on-device via GET_CONFIG:** 16 slots (`slot < 0x10`), key
`1..32 bytes`, value `1..32 bytes`.

- A write is a **plain overwrite** — no fuse, no monotonic counter — so
  provisioning a slot is reversible by rewriting it.
- A **wrong guess never erases a slot**; the element only lengthens the wait.
- The **failure counter and back-off live in the element**, which is why the
  throttle survives power-off, reboot and booting another OS. A read reply carries
  the result, the remaining wait and the failure count as TLV items (§3).

---

## 5. What read/write do, and the fix for an unseeded slot

**Status (verified on-device 2026-12-29).** Against an **unseeded** slot the read
returns **100007** and the write **100000**: the slot's migration state is 0 and
its backing record 8 is absent (One UI was reset, no screen lock ever set).
Nothing is wrong with the request — the slot just has no state yet. The fix is to
seed the state (§5.1).

### How a slot behaves by state
Read/write round-trip **plaintext** to you. Each slot carries a small state byte
that the TA tracks (**unset at TA load**); you set it with `0x2769` (§5.1), and the
read/write behave by it:

| state | at rest | read `0x2766` | write `0x2767` |
|---|---|---|---|
| **0** | unseeded (boot default) | errors 100007 | errors 100000 |
| 1 / 2 | provisioning pending | raw read | seals record 8, → state 3, encrypts |
| 3 | device-encrypted | decrypt value | encrypt value, store |
| 4 | plaintext (raw) | raw read | raw write |

In states 1–4 the TA encrypts on write and decrypts on read for you, with no
extra inputs from you beyond `wkey` and `secret` (the
device-binding in states 2/3 uses a device key the TA fetches itself). The §1
design holds once a slot has state.

### We seed the slot ourselves — two modes
A slot's state byte is TA RAM (zero at load) and can be set directly with
`set_migration_data` (`0x2769`), whose handler writes only that RAM and **touches
no applet**. That bootstraps a slot without One UI, in either **state 1 → 3**
(device-encrypted, creates record 8) or **state 4** (raw). The owner chose the
**device-encrypted** path (§5.1/§5.2); the raw path is the lighter alternative
(§5.4).

### 5.1 The build: device-encrypted path
Seed the target slot's state byte to the provisioning value (`1`), then the first
`WEAVER_WRITE` does everything in one call, inside the TA:

1. Writes a **persistent credential (record 8)** into the element that records the
   slot as provisioned, and moves the slot to its **device-encrypted** state (3).
2. Derives a device-bound key from the element and `wkey`, encrypts `secret` with
   it, and stores the encrypted value in the slot.

**Client interface:** present `wkey = argon2id(PIN)` as the key and `secret` as the
value — the TA does all key derivation and encryption. A wrong PIN yields the wrong
key, and the element throttles as normal.

**Read is self-restoring.** On a later boot the state byte is unset; the first
`WEAVER_READ` reloads record 8 on its own, restores the device-encrypted state,
then reads and decrypts. So after provisioning, **unlock is a bare read — no
re-seed** (unlike the raw path). To re-write after a boot (change PIN/secret), read
first to load the state, or re-seed.

**Device-bound.** Record 8 and the value are sealed to this TEE/element; a factory
reset, element wipe, or loss of record 8 makes the slot undecryptable — the LUKS
**recovery passphrase (key-slot 2) is mandatory** and tested first. At rest the
value is ciphertext.

### 5.2 Recipe
```
# Provision once (owner-approved; writes credential #8):
KV2_INIT            0x277B
set_migration_data  0x2769   item tag 0x020000CF = 16 bytes, [slot]=1, rest 0   # RAM only
WEAVER_WRITE        0x2767   slot, wkey, secret     # seals record 8, → encrypted state, stores ciphertext
WEAVER_READ         0x2766   slot, wkey             # verify round-trip; reboot and verify again
KV2_DEINIT          0x277C

# Each boot (unlock) — no re-seed:
KV2_INIT 0x277B → WEAVER_READ 0x2766 (slot, wkey)   # state 0 → auto-loads record 8 → decrypt → secret
            → KV2_DEINIT 0x277C
```
- **Use one high slot (15).** Record 8 is the whole 16-byte state array, and each
  provisioning write snapshots current RAM — so provision a single slot. If more
  are ever needed, read every provisioned slot first (to load its state) before
  writing a new one, or the new record 8 zeroes the others' states.
- **`WV_FEATURE 0x2735` must be off**, or a write returns 1002 and a read can be
  stale. Re-check after a TA reload.
- Record 8 is a **separate credential** from the fingerprint's, though they live in
  the same element credential store — the write does not overwrite the fingerprint.
  It does write that shared store, so re-verify the fingerprint (read-only) after.

### 5.3 Allowlist / owner gate
`0x2769` is on the never-send list (CLAUDE.md, the tool, `check-weaver-commands`).
This build needs the **owner** to add `0x2769` there by name, in all three places
together. Beyond that, this path writes **credential #8** into the element's
credential store (shared with the fingerprint; a persistent mutation, done *inside*
`0x2767` — no separate credential command is sent). The owner accepted that
side effect (2026-12-29); CLAUDE.md has the rule as it stands now.
`0x2766`/`0x2767` are already the Stage-4 slot-test commands (slots 14/15). This
build never sends `0x2768` or any direct SNVM credential / root-of-trust write.
The full reverse-engineering behind this recipe is in the separate analysis note
kept off-repo.

### 5.4 Alternative: raw path (state 4, no record 8)
A lighter variant — seed `[slot]=4` instead of `1` — stores the value **raw** (no
record 8, no write into the fingerprint applet, nothing persistent beyond the slot
value) but must be re-seeded every boot, since nothing persists the state and the
write worker does not auto-load. Acceptable for a high-entropy secret gated by the
throttle. It is **not** the chosen build; the full write-up is in the off-repo
analysis note (its §3). Same command set as §5.2.

---

## 6. The session gate (what the client must satisfy)

The TA enforces access control at **session open** (a caller-UID + TA-name check);
there is no extra per-command check on the weaver handlers. **The owner's client
already passes this gate** — the on-device probe reached the command dispatcher,
which only happens after a session opens (a command-not-found 1000 is a
post-session result). So a Linux client opens its qcomtee session the same way
`tools/weaver-probe` already does; nothing new to solve here. The exact gate
values are in the off-repo analysis note.

---

## 7. Build stages

**Stage 0 — laptop (done).** Protocol, commands, tags, flow, gate, slot semantics,
safety — all in this doc.

**Stage 1 — read-only probe (done once; repeatable).** `KV2_INIT` →
`KV2_GET_APP_INFO channel=1` (proves the weaver applet is selectable) → `WEAVER_GET_CONFIG`
(got 16 / 32 / 32) → `GET_THROTTLE_TIME` → `KV2_DEINIT`. All already allowlisted.
There is no read-only way to find a free slot (a read needs a key = a guess), so
use a high slot (§8, G4).

**Stage 2 — host Weaver client.** Extend `tools/weaver-probe` with
`weaver_get_config` / `weaver_read` / `weaver_write` using §3–§4. Reuse its TLV
code and session setup (§6). No host crypto.

**Stage 3 — early-boot environment.** Built differently from the first draft, which
planned a plaintext helper partition: the tools are in `vendor_boot`'s ramdisk,
and touch and panel need no modules. What is there and what the element still
needs: `docs/ENCRYPTION-PLAN.md`, stages 3 and 5.

**Stage 4 — provisioning (first write).** The earlier slot-15 try failed (100000 /
100007) only because the slot was unseeded (state 0); the fix is to seed the state
via `0x2769` first — the chosen build seeds state 1, device-encrypted (§5.1/§5.2).
Needs the owner to allowlist `0x2769` (§5.3) and to approve the credential-#8
write. See §7.1 for the procedure.

**Stage 5 — boot + recovery UX.** The pad offers the PIN and, as a fallback, the
recovery passphrase (always a valid LUKS key-slot). Show throttle timeouts from
the read reply.

Partition note: root becomes a LUKS2 container in place, no partition is added.
Plan every partition change with the owner, partition by
partition (`docs/SAFETY.md`, `docs/PLAN.md`).

### 7.1 Provisioning procedure (run once, owner-approved)

**Precondition:** the owner has allowlisted `0x2769` (§5.3) and approved the
one-time credential-#8 write. Order matters — the recovery escape is created and
tested before Weaver is used:

1. Create the LUKS2 root container; enrol **key-slot 2 = a long offline recovery
   passphrase**. Verify it unlocks. Back up the LUKS header and data off-tablet.
   (This path is device-bound; the recovery slot is the only escape if record 8 or
   the TEE key is ever lost.)
2. `secret = 32 random bytes`. Pick a **high slot (15)** — no read-only way tells
   which are free, and One UI is assumed to fill from slot 0 up (not checked). Record 8 snapshots the whole
   state array, so provision this **one** slot only.
3. `KV2_INIT` → **seed state 1**: `SET_MIGRATION_DATA 0x2769` (16-byte blob,
   `[slot]=1`) → `WEAVER_WRITE 0x2767 (slot, wkey=argon2id(PIN), secret)` — this
   seals credential #8, migrates the slot to state 3, and stores the value
   encrypted. Then `WEAVER_READ 0x2766` to confirm the round-trip. **Reboot and
   read again with no re-seed** — the read must auto-load record 8 and still return
   `secret` (that proves persistence; no `WEAVER_UPDATE` is expected).
4. Re-verify the **fingerprint** (read-only) still works after the #8 write.
5. Enrol LUKS **key-slot 1 = `secret`**.
6. Cold-boot test: PIN unlocks via Weaver; recovery passphrase also unlocks.
   Only then trust it.

---

## 8. On-device unknowns to settle (read-only / throwaway first)

| # | Unknown | How to settle |
|---|---|---|
| G12 | Per-slot state empty / record 8 absent → read 100007, write 100000 (§5) | **resolved by §5.1/§5.2**: seed state 1 via `0x2769` (owner allowlists it, §5.3); the first `0x2767` then creates record 8 + migrates to state 3. **Confirmed on the tablet**, also after a restart |
| G4 | Which slots are free? | not testable read-only — use the top slot (15); that the framework fills low-up is an assumption |
| G1 | Element lockout schedule / any hard slot-lock | **measured to the seventh failure**: 54 s, 4.5 min, 13.5 min from the fifth on; right key clears the count; a wait must be served in one open session. Later waits unknown |
| G9 | Does the **applet** reset its throttle counter on `WEAVER_UPDATE`? (the TA-level command only clears a transport flag and cannot bypass the element back-off) | **settled**: it does not clear the wait |
| G3 | TEE + element bring-up inside the initramfs | **settled** (stage 5 of `docs/ENCRYPTION-PLAN.md`): the trusted app and the rail alone are enough |
| tags | RESULT ↔ FAILURE_COUNT order (§3) | **settled**: `CB` is the count, `CD` the result |

Each new HwVault command added for a probe means changing all three allowlist
places together (CLAUDE.md, the tool, `check-weaver-commands`)
— a reviewed, owner-approved step.

---

## 9. What NOT to do, under any circumstances

Never sent — not in a probe, test, or script, for any reason:

1. **`KV2_PROVISION_AND_LOCK_SAKM 0x277E`** — irreversibly locks key material.
   Not dispatched by anything.
2. **Any SE firmware update:** `KV_FW_UPDATE_WITH_MANIFEST 0x2781`,
   `SECNVM_UPDATE_FW 0x272C`, `SECNVM_UPDATE_FW_WITH_MANIFEST 0x2734`.
3. **Any factory reset:** `KV1_FACTORY_RESET 0x2764`, `FACTORY_RESET 0x2724`.
4. **Any SECNVM credential / root-of-trust write** (the fingerprint's applet):
   `KV1_PUT_CRED 0x2761`, `KV1_DEL_CRED 0x2763`, `PUT/DELETE_CRED 0x271E/0x2720`,
   `PUT/DELETE_PERSISTENT_CRED 0x2721/0x2723`, `GENERATE/SET_HWVAULT_ROT
   0x271B/0x271C`, `SET_KDM 0x2718`, `SECNVM_PROVISION 0x272D`,
   `SECNVM_REMOVE_APPS 0x272E`, `SIGN_REQUEST_FOR_SECNVM_PUT/DELETE 0x2716/0x2717`.
5. **`MIGRATION 0x2768` — never.** (`GET_MIGRATION_DATA 0x276a` is a stub → 1000.)
   `SET_MIGRATION_DATA 0x2769` is forbidden **until the owner allowlists it per
   §5.3**. The chosen build seeds it with `[slot]=1` (device-encrypted, §5.1),
   which makes the following `0x2767` create **credential #8** in the element's
   credential store (shared with the fingerprint) — an **intended, owner-approved**
   persistent write, on our one chosen slot only, never a side effect to stumble into. The raw
   alternative (§5.4) seeds `[slot]=4` and writes no credential. Seed no other
   slot, and never `0x2768`. The live `WEAVER_WRITE 0x2767` is permitted **only**
   per CLAUDE.md / the allowlist as it stands there (when this was written: slots
   14/15, throwaway keys, a yes for each run; since 2026-12-30 slot 15 carries
   the boot PIN's key and slot 14 is the tests'). Send `WEAVER_UPDATE 0x2729` only while a wait is pending on our own slot
   (the G9 test, or a post-write commit if reboot read-back fails), never
   speculatively.
6. **Never relock the bootloader** (`docs/BOOTLOADER.md`).
7. **Never provision into an occupied slot**, and **never make the Weaver secret
   the only LUKS key-slot** — the offline recovery passphrase must exist and be
   tested first.
8. **Never send any write before** Stage 1 has succeeded, the owner has approved,
   and the recovery key-slot exists.
9. **Never weaken `check-hwvault-commands`, `check-weaver-commands`, `test-guard`
   or the allowlist patch** to make this build or run (CLAUDE.md). Adding even a
   read-only command is a deliberate, reviewed change to all three lists.
10. **Never test lockout** without the recovery key-slot in place and a verified
    off-tablet backup of the LUKS header and data.
