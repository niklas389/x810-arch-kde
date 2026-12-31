# How the encryption works

The design of the encrypted system and its PIN at the start. How to use it is in
[ENCRYPTION.md](ENCRYPTION.md). In use on the tablet since 2026-12-30; how each
part was built and tested is in the logs of
[the plan](log/2026-12-29-encryption-plan.md),
[2026-12-29](log/2026-12-29.md) and [2026-12-30](log/2026-12-30.md).

**Which commands may go to the secure element is decided by CLAUDE.md alone**
(section Weaver) and enforced by `tools/weaver-probe`. Nothing here widens that.

## Overview

    PIN -> argon2id -> secure element (slot 15) -> 32 random bytes -> LUKS key slot 0
    recovery key --------------------------------------------------> LUKS key slot 2
                                                                       |
                       volume key -> storage controller (dm-inlinecrypt) -> root (ext4)

| Part | Where |
|---|---|
| Early boot: prompt, element, opening the volume | `packages/gts9p-early-boot`, in `init_boot` and `vendor_boot` |
| Number pad and keyboard | `packages/unl0kr` |
| Access to the secure element | `tools/weaver-probe`, the only program that sends Weaver commands |
| Commands of the running system | `gts9p-encryption`, in `packages/linux-gts9p` |
| Encrypting through the storage controller | Kernel target `dm-inlinecrypt` with patches of our series |

The aim is a tablet that gives nothing away when it is lost or stolen while
switched off. What it does not protect against, and why a PIN needs the secure
element, is in [ENCRYPTION-PIN-ANALYSIS.md](ENCRYPTION-PIN-ANALYSIS.md).

## The keys

- **The volume** is LUKS2 with AES-256-XTS and 512-byte sectors. Any computer
  with `cryptsetup` and one of the keys can open it.
- **The PIN** has six digits or more. A token of the type `gts9p-weaver` in the
  LUKS header names the element's slot, a salt, the cost of argon2id (4 passes,
  256 MiB, 4 lanes; 0.65 s on the tablet) and the key slot. The value the element
  gives out is 32 random bytes and has nothing to do with the PIN.
- **The recovery key** is made by `systemd-cryptenroll`: 64 letters in groups. It
  is always there; a PIN cannot be set without one.
- **Slot 15** of the element is the only one used. Its record holds the states of
  all 16 slots, so a write to another slot breaks the PIN
  ([interface, 5.2](ENCRYPTION-PIN-BUILD.md#52-the-sequence)).

### How good a six-digit PIN is

After the seventh wrong try the element allows about 107 tries a day, if later
waits do not grow (not measured). All six-digit PINs then take more than 25
years. Likely ones do not: every date falls within a year, and the 720 orders of
six known digits within a week. Eight digits and no date are better.

## A start

1. `init` starts from the ramdisk, sets the clock from the root's files (the
   tablet's own clock begins in 1970) and shows the prompt.
2. One field takes everything. Six or more digits are a PIN; anything else is
   tried as the recovery key or a passphrase, without the element.
3. For a PIN, the Weaver tool opens one session for the whole dialogue. It does
   not read while a wait is pending, prints neither key nor value, and leaves the
   value only in the ramdisk's memory, where `init` removes it.
4. `cryptsetup` checks the key and passes the volume's key to the kernel's
   keyring. `dmsetup` makes the mapping with a reference to it, and the key is
   taken off the keyring.
5. If the element does not answer, `init` asks once more in a new session, then
   for the recovery key.

The screens are dim, their text is small and moves, and the panel goes off after
a while, so that nothing burns into the OLED.

**Nothing that is asked for can block every start.** A request is withdrawn
before it is acted on, and a tool that does not end is stopped.

## Setting a PIN

`gts9p-encryption pin` leaves a request; the PIN is typed at the next start,
where no other software runs. After the volume was opened with any key, `init`
makes a new value and key slot, writes to the element, reads back and only then
stores the token. The old PIN's slot goes last.

If the element refuses, the volume is as it was. If a write went out and cannot
be read back, there is no PIN and the recovery key opens the volume.

`gts9p-encryption pin-off` removes key slot and token with another key. Nothing is
sent to the element, which keeps the old value until a new PIN is set; that
value opens nothing any more.

## Encrypting the root in place

`gts9p-encryption encrypt` leaves a request. At the next start,
`gts9p-encrypt-root` checks the file system (first without changing it), shrinks it
by 32 MiB for the header, and encrypts it. If it is refused, the file system
is untouched and the reason is in `/var/lib/gts9p-arch/encrypt-root.failed`.
Interrupted, it goes on at the next start.

On the tablet it took 16 minutes for 224 GiB, without an interruption. Going on
after one was tested in a virtual machine and on files.

## The storage controller does the work

The UFS controller has an encryption engine, which Android uses. The kernel
target `dm-inlinecrypt` gives it to a LUKS2 volume; dm-crypt would use the
processor. The gain is in [STORAGE-SPEED.md](STORAGE-SPEED.md).

- `init` uses the engine for a volume with AES-XTS, a 512-bit key, 512-byte
  sectors and one segment up to the end of the partition. Anything else goes to
  dm-crypt, and the log says why. LUKS2 numbers larger sectors in a way the engine
  cannot follow.
- The mapping's ID is `gts9p-inline-root`, not one of cryptsetup's. So
  `cryptsetup status`, `refresh` and re-encrypting the *running* root are not
  expected to work. Everything about the header does: keys, PIN, recovery key and
  backup.
- `gts9p-encryption engine` rewrites an older volume with 4096-byte sectors
  while the system runs. It asks for every key, because a key slot that is left
  out is gone afterwards. The PIN has to be taken off first and set again.
- One of our kernel patches keeps the volume's key out of the mapping's table.
  `root` can still reach kernel memory in other ways: the kernel's lockdown is set
  to "integrity", not "confidentiality".
- On the kernel command line, `gts9p.inline=off` goes back to dm-crypt.
  `gts9p.inline=software` is for virtual machines, which have no engine.

## The way back

If a start fails before the volume is open, the boot partitions are restored
from a computer with the tablet in recovery
([ENCRYPTION.md](ENCRYPTION.md#if-the-tablet-does-not-start)).
`tools/twrp/restore-boot-set.sh` writes only `boot`, `init_boot`, `vendor_boot`
and `dtbo`, saves what they held and reads back what it wrote. On the tablet it
was used to compare, and to write an image that was already there.

It does not help with a damaged LUKS header, which needs the header backup, or
with lost keys.

## The stages

Comments in the code refer to the stages in which this was built:

| Stage | What |
|---|---|
| 1 | Analysing Samsung's trusted app on a computer |
| 2 | Read-only questions to the element |
| 3 | An encrypted root with a passphrase at the start |
| 4 | Weaver in the running system, with test keys |
| 5 | The element before the root is open; the PIN |
| 6 | Setting it up on the tablet; the Companion's page |
