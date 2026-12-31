# The secure element's interface for the boot PIN

How a Linux program stores and reads a secret in **Weaver**, the part of the
tablet's secure element (Samsung S3K250A) that limits how often a PIN can be guessed.
This page is enough to build a client without analysing Samsung's software
again. Why Weaver was chosen is in
[ENCRYPTION-PIN-ANALYSIS.md](ENCRYPTION-PIN-ANALYSIS.md), how the encryption
uses it in [ENCRYPTION-PLAN.md](ENCRYPTION-PLAN.md).

> [!CAUTION]
> **This page describes commands; it does not permit them.** What may be sent is
> decided by CLAUDE.md alone (section Weaver) and enforced by
> `tools/weaver-probe`. One command of the same trusted app locks the secure
> element for good. Read [section 9](#9-what-is-never-sent),
> [FINGERPRINT-TODO.md](FINGERPRINT-TODO.md) and [SAFETY.md](SAFETY.md) first.

Everything here was confirmed on the tablet unless marked otherwise. The
analysis behind it (addresses, decompiled code) is not in this repository.

## 1. The key model

    secret    = 32 random bytes, made once, never stored in the clear
    wkey      = argon2id(PIN, salt of this volume)       up to 32 bytes
    set up    : write (slot, wkey, secret)
    LUKS      : one key slot is opened by the secret,
                another one by the recovery key
    at a start: PIN -> wkey -> read (slot, wkey) -> secret -> open the root

A copy of the storage alone is of no use to an attacker, however short the PIN,
because the secret has 256 bits. The PIN only matters on the tablet itself, and
there the element slows down guessing.

## 2. The commands

`hwvault` is a trusted app in TrustZone, reached through the kernel's `qcomtee`
driver. A 16-bit number selects the command.

| Number | Name | What it does |
|---|---|---|
| `0x277B` | `KV2_INIT` | Powers the element and starts a session |
| `0x277C` | `KV2_DEINIT` | Ends it |
| `0x2778` | `KV2_GET_APP_INFO` | With channel 1: selects the Weaver applet and returns 256 bytes about it |
| `0x2726` | `WEAVER_GET_CONFIG` | Number of slots, size of keys and values |
| `0x2730` | `WEAVER_GET_THROTTLE_TIME` | The wait that is pending, in ms |
| `0x2766` | read | Returns a slot's value for the right key |
| `0x2767` | write | Stores a key and a value in a slot |
| `0x2769` | `SET_MIGRATION_DATA` | Gives a slot its state in the trusted app's memory; does not reach the element |
| `0x2729` | `WEAVER_UPDATE` | Maintenance; does not end a wait |

- The trusted app has no handler for `0x2727` and `0x2728`, which some sources
  name as read and write. It answers them with 1000 (unknown command).
- `WV_FEATURE` (`0x2735`) switches a cache of results. It is not used and not
  allowed. It has to be off, which is the default: with it a write returns 1002
  and a read can be out of date.

## 3. Requests and replies

Both are lists of items: `[u32 tag][u32 length][bytes]`. The tag's highest byte
is the type, `0x01` for a 32-bit number and `0x02` for bytes. The first 32-bit
number of a request is the command.

| Tag | Name | Type | In |
|---|---|---|---|
| `0x010000CC` | slot | number | read, write |
| `0x020000C8` | key | bytes | read, write |
| `0x020000C9` | value | bytes | write; reply of a read with the right key |
| `0x010000CA` | wait | number, ms | reply of a read |
| `0x010000CB` | failure count | number | reply of a read |
| `0x010000CD` | result | number | reply of a read: 0 right key, 2 wrong key, 3 wait pending |
| `0x020000CE` | configuration | 3 bytes | reply: slots, key size, value size |
| `0x020000CF` | states | 16 bytes | `SET_MIGRATION_DATA` |

For `KV2_GET_APP_INFO`: channel `0x01000195`, type `0x01000196`, reply
`0x02000191`. The queries for configuration and wait have no status item; the
command's return code says whether they worked. No Weaver command has to be
signed.

## 4. Limits and guarantees

- 16 slots, keys and values of 1 to 32 bytes.
- A write replaces what was there. There is no fuse and no counter that only
  goes up.
- A wrong key never erases a slot. The element only makes the wait longer.
- Counter and wait are kept in the element. They survive power-off, a restart
  and another operating system.
- From the fifth wrong key in a row on, the waits are 54 s, 4.5 min and
  13.5 min. Later ones are not measured. The right key sets the counter to 0.
- A wait runs down only while a session is open, and starts again with every new
  session.
- Weaver is not the applet that holds the fingerprint's credentials. The first
  write of section 5 does add a record to the store they are in.

## 5. The state of a slot

The trusted app keeps one state byte per slot in its memory. It decides what
reads and writes do:

| State | Meaning | Read | Write |
|---|---|---|---|
| 0 | none; what every slot has after the trusted app is loaded | loads record 8 if there is one, else fails with 100007 | fails with 100000 |
| 1, 2 | being set up | raw | stores record 8, encrypts the value, goes to state 3 |
| 3 | encrypted for this device | decrypts | encrypts |
| 4 | raw | raw | raw |

On a tablet on which Android never had a screen lock, no slot has a state. So
the client gives one, with `SET_MIGRATION_DATA`.

### 5.1 The way that is used: encrypted for this device

With state 1, the first write does everything inside the trusted app:

1. It stores **record 8** in the element's credential store. The record holds
   the states of all 16 slots.
2. It makes a key from the element and `wkey`, encrypts the secret with it and
   stores the result in the slot.

After a restart, the first read loads record 8 by itself. A start of the tablet
therefore needs only the read.

The slot can be read on this tablet only. If the element is reset or record 8 is
lost, the slot is gone. **That is why a recovery key has to exist, and has to be
tried, before the first write.**

### 5.2 The sequence

    # once, to set the PIN
    KV2_INIT            0x277B
    SET_MIGRATION_DATA  0x2769   16 bytes: 1 for the slot, 0 for all others
    write               0x2767   slot, wkey, secret
    read                0x2766   slot, wkey          compare
    KV2_DEINIT          0x277C

    # at every start
    KV2_INIT            0x277B
    read                0x2766   slot, wkey          returns the secret
    KV2_DEINIT          0x277C

**Use one slot only.** Record 8 always holds all states, and seeding one slot sets
the others to 0. Writing a second slot therefore stores a record in which the
first has no state, and its value can no longer be read. This was seen on the
tablet: a write to slot 14 broke slot 15.

### 5.3 What was approved

`0x2769` was on the list of forbidden commands at first. On 2026-12-29 the owner
allowed it for state 1 and slots 15 and 14, and accepted record 8. The rule as it
stands is in CLAUDE.md.

### 5.4 The way that is not used: raw

With state 4 the value is stored as it is and no record 8 is written. The state
is then missing after every restart and has to be given again. State 4 is not
allowed by the rules.

## 6. The session

The trusted app checks who opens the session (user ID and name of the app), not
each command. `tools/weaver-probe` opens it the same way as the fingerprint
service and passes. Nothing else is needed.

## 7. What the early boot needs

Built in `packages/gts9p-early-boot`; the whole picture is in
[ENCRYPTION-PLAN.md](ENCRYPTION-PLAN.md).

- The files of `hwvault`, read from the tablet's own firmware partition.
- `qcomtee` and the module that powers the element. Neither the fingerprint
  start nor the secure processor is needed. `qcomtee` has to stay loaded.
- The program built from `tools/weaver-probe`, the only sender.

## 8. Open questions

- Which slots Android uses. Nothing read-only tells; that it fills them from 0 up
  is an assumption.
- The waits after the seventh wrong key.
- Whether a wait for one slot holds the others up.

## 9. What is never sent

Not in a test, a script or by hand, for any reason:

1. **`KV2_PROVISION_AND_LOCK_SAKM` (`0x277E`): locks key material irreversibly.**
2. Firmware updates of the element: `0x2781`, `0x272C`, `0x2734`.
3. Resets: `KV1_FACTORY_RESET` (`0x2764`), `FACTORY_RESET` (`0x2724`).
4. Writes of credentials and of the root of trust: `0x2761`, `0x2763`, `0x271E`,
   `0x2720`, `0x2721`, `0x2723`, `0x271B`, `0x271C`, `0x2718`, `0x272D`,
   `0x272E`, `0x2716`, `0x2717`.
5. The migration `0x2768`, `WEAVER_INIT` (`0x2725`) and `WV_FEATURE` (`0x2735`).
   `SET_MIGRATION_DATA` (`0x2769`) with anything but state 1 for slot 15 or 14.

This list is not complete: whatever CLAUDE.md does not name is forbidden.

And these rules hold for every change:

- No write before a recovery key exists and has opened the volume. The element's
  secret is never the only key.
- No write to any slot while slot 15 holds the PIN's value, except setting the
  PIN itself.
- `WEAVER_UPDATE` (`0x2729`) only while a wait is pending on our own slot.
- `check-hwvault-commands`, `check-weaver-commands`, `test-guard` and the
  allowlist patch are never weakened to make something build or run. A new
  command, even a read-only one, needs the owner's word and a change in all three
  places: CLAUDE.md, the tool and its check.
- The bootloader is never locked again ([BOOTLOADER.md](BOOTLOADER.md)).
