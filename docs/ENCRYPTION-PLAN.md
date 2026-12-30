# Encrypted system with a PIN at boot

The design and how each stage was reached, 2026-12-31. **All stages are done**:
the tablet's root is encrypted and opens by PIN. How to use it is in
[ENCRYPTION.md](ENCRYPTION.md); open tasks are in [PLAN.md](PLAN.md), the reasoning and all runs in
[the log](log/2026-12-29-encryption-plan.md) and
[the day's log](log/2026-12-29.md). The Weaver interface is described in
[ENCRYPTION-PIN-BUILD.md](ENCRYPTION-PIN-BUILD.md), the choice of Weaver in
[ENCRYPTION-PIN-ANALYSIS.md](ENCRYPTION-PIN-ANALYSIS.md).

**Which commands may be sent is decided by CLAUDE.md alone** (section Weaver)
and enforced by `tools/weaver-probe`. Nothing here widens that.

## Aim and limits

The whole system is encrypted and opened at boot with a short PIN on the
screen. The secure element limits wrong guesses (Weaver), as Android does it. A
long recovery key is the second way in and is never left out.

It protects a tablet that is lost or stolen while switched off. It does not
protect:
- against someone who has the tablet twice and changes `boot` or `vendor_boot`
  in between to catch the PIN: the bootloader is open and stays so;
- a sleeping tablet, whose key is in memory.

A key that the hardware releases by itself is worth nothing here: on an open
bootloader every system started on the tablet gets it.

## Keys

    secret  = 32 random bytes, stored only in Weaver
    wkey    = argon2id(PIN, salt of this tablet)
    boot    : PIN -> wkey -> Weaver read (slot 15) -> secret -> LUKS key slot
    recovery: key from systemd-cryptenroll -> another LUKS key slot

- Slot 15 only for the root (slot 14 is for tests, with keys that protect
  nothing). The element's record holds the state of all 16 slots and a
  first write stores it as a whole, so more slots would need more care.
- PIN of six digits or more.
- Recovery key: 64 letters in groups with dashes, 71 characters. Tried on the
  laptop with a LUKS2 file: `cryptsetup` takes it as printed and refuses it
  without dashes or in upper case.
- The ramdisk has the `argon2` program for the PIN's key (stage 5).

## What Weaver does on this tablet (seen)

- 16 slots, keys and values of up to 32 bytes.
- A slot has to be given a state before its first write. The first write then
  stores a record in the element's credential store. Later reads need nothing
  but the key, also after a restart. The fingerprint works beside it.
- The fifth wrong key in a row brings a wait of 54 s, the sixth 4.5 min, the
  seventh 13.5 min. If they only stayed there, all six-digit PINs would take
  more than 25 years. That is all PINs, not the likely ones: at 13.5
  minutes a try it is about 107 tries a day, so every date written as six
  digits falls within a year and the 720 orders of six known digits
  within a week. Eight digits, and no date, are the better PIN. The right
  key sets the count to 0; a right read of *another* slot does not (tried
  on 2026-12-30 with test values).
- A wait runs down only while a session with the element is open, and starts
  over with every new session. Cutting the power or restarting does not shorten
  it; `WEAVER_UPDATE` does not clear it.
- Weaver needs only the trusted app and the element's power, not the
  fingerprint start and not the secure processor. Loading, a query and a read
  take about a second.

Not seen: see "Encryption in detail" in [STATUS.md](STATUS.md).

## Stages

**1. Laptop: read Samsung's trusted app.** Done.

**2. Tablet: read-only questions to the element.** Done.

**3. Encrypted root with a passphrase at boot, no secure element.** Done on
the tablet on 2026-12-30: the root partition was made a LUKS2 volume and
opened at the start by a passphrase (since the same evening by the boot
PIN or the recovery key, stage 5).
- `packages/gts9p-early-boot`: `init` and busybox in `init_boot`; `cryptsetup`,
  the on-screen keyboard (`packages/unl0kr`), udev and the ext4 tools in
  `vendor_boot`'s ramdisk. No helper partition is used.
- Seen: keyboard and touch 1.7 s after the kernel starts, a LUKS volume in a
  file opened there with argon2id at 1 GiB, console text on the panel.
- `gts9p-encrypt-root` turns the root partition into a LUKS2 volume in place, at
  a start, when `/var/lib/gts9p-arch/encrypt-root` asks for it. Same way for a
  fresh installation and one in use. Interrupted, it goes on at the next start.
  Seen on images in files only, checksums equal, also after being killed;
  and in the virtual machine on a disk with sectors of 4096 bytes like the
  tablet's storage, also begun and finished at the next start (`resume`:
  stopped right after its beginning; a stop in the middle of the data was
  tried on files only). The tablet's partition was the first time on real
  storage (2026-12-30, 16.3 minutes, not interrupted).
- The first try on the tablet (2026-12-30) was refused by the check, see
  the log of that day: the early boot's clock stood in 1970. Since
  gts9p-early-boot -15 `init` sets the clock from the root's own files
  (never backwards) before it writes there, `gts9p-encrypt-root` refuses
  without a clock, checks with `e2fsck -n` first and only then lets
  `e2fsck -p` write the check down, and a refusal leaves the file system
  untouched with e2fsck's words in `encrypt-root.failed`.

**4. Weaver in the running system.** Done with test keys on slot 15.

**5. The element before the root file system.** First question answered:
trusted app and power are enough. A first build is on the tablet: `init` runs
`tools/weaver-probe` once when the directory
`/var/lib/gts9p-arch/early-weaver-test` asks for it (the configuration query,
and with a key and a value file one read of slot 15). Seen on the tablet: both
answered as in the running system, 1.8 s after the kernel's start. `qcomtee`
has to stay loaded afterwards, or the fingerprint start of that boot fails.
What the early boot needs:
- the nine `hwvault` files (1.2 MB), read from the tablet's firmware partition
  `apnhlos` (vfat, `image/`), mounted read-only. Nothing of Samsung's in a
  package;
- `qcomtee` and our power module, in the ramdisk or built in;
- a Weaver client. The rule (CLAUDE.md, owner, 2026-12-30) gives slot 15 to
  the boot PIN and keeps the program built from `tools/weaver-probe` as the
  only sender, so the boot's client is that program;
- `init`: pad, PIN, key, Weaver read, `cryptsetup open`. After a refused PIN the
  session stays open until the wait is over. The recovery key is always
  offered, and asked for by itself when the element does not answer in time.

Built (gts9p-early-boot -14) and seen on the tablet with the self-test's
volume and a PIN that protects nothing (2026-12-30; the root itself only in
a virtual machine with a stand-in for the element):
- A volume with a PIN has a token of type `gts9p-weaver` in its LUKS header:
  the element's slot, a salt, the cost of argon2id (4 passes, 256 MiB, 4
  lanes: 0.65 s on the tablet), and the key slot that the element's value
  opens. That value is 32 random bytes with a key slot of their own.
- One field for everything: digits only are a PIN (six or more; fewer and
  the PIN refused a moment ago are not sent), anything else is a passphrase
  or the recovery key and opens the volume without the element.
- The Weaver tool's mode `serve` is one session with the element for the
  whole dialogue. It never reads while the element reports a wait, and it
  prints neither key nor value; the value goes to a file in the ramdisk's
  memory that `cryptsetup` reads and `init` removes. The element takes
  several keys in one session (seen); should it stop answering, `init`
  asks once more in a new session.
- A PIN is set at a start, on the request `/var/lib/gts9p-arch/set-boot-pin`,
  after the volume was opened by a passphrase, the recovery key or the PIN
  before: new value, new key slot, seed, write and read back in the
  element, then the token; what belonged to the PIN before goes. Refused
  without a recovery key on the volume. If the element does not take it,
  the volume is as before; if a write went out and did not read back, no
  PIN is left and the recovery key opens.
- The self-test's volume goes the same way
  (`early-unlock-test.set-pin`, `.tries`, and `.answers` for runs that
  nobody sits at): the whole of it on the tablet with a PIN that protects
  nothing, before the root is encrypted.
- Nothing that is asked for can hang every start: a request for a PIN is
  taken back before it is acted on, a self-test leaves a mark while it
  runs and is not run again while the mark is there, and a tool that does
  not end is killed and not waited for.

Screens that can last (pad without touch, waits, encrypting) must not burn in:
dim from the start, panel off after a short time without touch, small text that
moves, no light backgrounds.

**The running system's side** is the command `gts9p-encryption` (in
linux-gts9p, run as root): `status` (encrypted or not, key slots, recovery
key, PIN, what is asked for at the next start, whether the header has
changed since its last copy), `encrypt` and `pin` (leave the request for the
next start; `encrypt` only after the partition's name is typed at a
terminal, `pin` only with a recovery key on the volume), `cancel`,
`pin-off` (the PIN's key slot and token removed with another key; nothing
is sent to the element, which keeps the old value until another PIN is
set), and `header-backup FILE`. A copy of the header opens the volume for every key
that was valid when it was made: it is kept off the tablet like a key, and
an older one is destroyed once a passphrase in it has been given up.

**The way back** when a start fails before the root is open (a boot set
that does not start, an early boot that hangs): the boot set of a kernel
package that is known to start, written from the laptop with the tablet in
recovery. The root is not touched and no passphrase is needed.

    # tablet: hold Volume Up + Power until recovery shows; connect USB
    # (from a system that still runs: systemctl reboot --reboot-argument=recovery)
    tools/twrp/restore-boot-set.sh compare work/out/linux-gts9p-VERSION-aarch64.pkg.tar.zst
    tools/twrp/restore-boot-set.sh write   work/out/linux-gts9p-VERSION-aarch64.pkg.tar.zst

`compare` writes nothing. `write` names the partitions that differ (of
`boot`, `init_boot`, `vendor_boot`, `dtbo`; no other is ever written), wants
them typed, copies what they hold to the laptop first, and reads each back
after writing. Seen on the tablet on 2026-12-30: `compare`, and `rewrite`
of `init_boot` with the image it held; a write of an image that differs
goes the same way but was not needed. Recovery was entered from the
running system there, not by the keys. What it cannot mend: a damaged
LUKS header (that is the header's copy, put back from recovery or a start
with `cryptsetup luksHeaderRestore`) and a lost passphrase (the recovery
key).

**The storage controller's engine** (owner, 2026-12-30: losing this much
speed is not wanted when the hardware is there; go-ahead the same day).
Android has the UFS controller encrypt (Qualcomm's inline crypto engine);
dm-crypt has the processors do it. (It also cuts every request into
pieces of 128 KiB in this kernel; that this costs speed here was a guess
and is not shown, see the log's correction.)

*How it works here.* Linux 7.4 has the device-mapper target
`dm-inlinecrypt`: the same job as dm-crypt, done by the block layer's
inline encryption, which on this tablet is the engine (AES-256-XTS, units
of 512 bytes to 64 KiB, 64 key slots, ordinary (raw) keys, which is the
driver's default; wrapped keys are not used and not needed). The volume stays a LUKS2 volume that any `cryptsetup`
opens; only the way the early boot maps it changes:

- `init` (`luks_open`) looks at the header. A volume with AES-XTS, a
  512-bit key, **512-byte sectors** and one segment to the end of the
  device goes to the engine; any other volume, a kernel without the target
  or storage without an engine gets dm-crypt as before, and the log says
  why. The engine cannot serve 4096-byte sectors as LUKS2 numbers them (by
  512-byte sector; the target numbers by unit), which is why the layout is
  512: seen on the tablet, the target refuses such a table.
- `cryptsetup open --test-passphrase --link-vk-to-keyring` checks the key
  and leaves the volume's key in the kernel keyring as a logon key, which
  has no way of being read through the keyring's interface. (Root is not
  kept from kernel memory altogether: the lockdown is at "integrity",
  which leaves reading through BPF and kprobes open; kexec is off since
  build r63.) `dmsetup` makes the mapping with a
  reference to it (`:64:logon:gts9p:root`), and `keyctl` takes the key off
  the keyring again. The key is in no file and no command line.
- Kernel patch 0207: the target printed its key's bytes in its table also
  when the key came from the keyring; it now shows the reference, as
  dm-crypt does. Without it root could read the volume's key off the
  running mapping.
- The mapping's device-mapper id is `gts9p-inline-root`, not cryptsetup's
  `CRYPT-…`: `cryptsetup status`, `refresh` and a re-encryption of the
  running volume are not to be expected to work on it (cryptsetup knows
  its own mappings by that id; none of the three was tried on the running
  root). Everything in the header does: keys, the PIN, the recovery key,
  the header's copy.
- `gts9p-encrypt-root` makes 512-byte sectors from early boot -16 on. A
  volume made before (the tablet's) is rewritten by
  `gts9p-encryption engine`: `cryptsetup reencrypt --sector-size 512`
  while the system runs, every key asked for, a new volume key. An
  interruption is finished at the next start like an interrupted first
  encryption. A boot PIN has to be taken off first and set again after:
  its key slot cannot be typed.
- `gts9p.inline=off` on the kernel command line keeps dm-crypt;
  `gts9p.inline=software` is for the tests' machine, which has no engine.

*Seen on the tablet* (2026-12-30, on `userdata`, 256 MiB, with test keys
and the target as a module for the running kernel r60; the partition's
content from before is kept in `device/`):

- Read-only: the engine returns dm-crypt's bytes for 512-byte units and
  for 4096-byte units numbered by unit; the LUKS2 numbering of 4096-byte
  units is refused.
- A LUKS2 volume with 512-byte sectors, used through dm-crypt and through
  the engine in turn: a file written through one reads the same through
  the other, both ways; `fstrim` works; `e2fsck` clean. 150 MiB written at
  1.1 to 1.4 GB/s through the engine against 0.73 to 0.86 through
  dm-crypt, read at 1.6 to 1.7 against 0.84 to 0.96 (short runs).
- The rewrite rehearsed on a volume laid out like the root (4096-byte
  sectors, passphrase and recovery key with its token): closed and while
  mounted, both keys open afterwards, the token is kept, the data is as
  written through the engine. Given one key only (`--key-slot`), the other
  slot is gone: hence every key is asked for.

*Seen in the virtual machine* (kernel r61, early boot -16, the block layer
in the engine's place): all scenarios of `test-vm` with volumes in the new
layout, among them the PIN's whole way; `engine` (which volume goes
where) and `convert` (a begun rewrite finished at a start, then opened
with both keys).

*Seen on the tablet with kernel r62* (the target built in, on `userdata`):
a volume opened as `init` opens it; the table shows the key's reference,
not its bytes; mounted over two sleeps, the data from before reads as
written and what is written after a wake reads the same through dm-crypt;
after a rewrite the recovery key's token names its new slot.

*The root through the engine* (2026-12-30 16:24): rewritten by the owner
with `gts9p-encryption engine` while the system ran, then a start: `init`
opened it by the passphrase through the engine in 2.1 s; mapping
`gts9p-inline-root` with the key's reference in its table, no key left on
the keyring; recovery key in slot 2 with its token, passphrase in slot 3.
Speed in [STORAGE-SPEED.md](STORAGE-SPEED.md): not pinned and on the middle cores small
reads and writes as without encryption (97 to 99 %), on the small cores
88 to 91 %; sequential ones at about four fifths, once the free space
was trimmed. That trim is part of both ways of encrypting from early boot
-18 and linux-gts9p -47 on.

**6. Setting it up and release.** Set up on 2026-12-30: PIN and recovery key,
the temporary passphrase removed, the header's copy off the tablet. The
Companion has a page for it. Left: a new install ZIP ([PLAN.md](PLAN.md)).
