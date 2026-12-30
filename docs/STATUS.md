# Status

What holds now, 2026-12-30. How each result was found, with its measurements,
is in the [logs](#logs). "Seen" means seen on the tablet; what was only seen on
the laptop or read in source code says so. What comes next: [PLAN.md](PLAN.md).

## The tablet

- Linux is the only system. Android was removed on 2026-12-28; `userdata` is
  256 MiB, `linuxroot` 223.7 GiB ([REMOVE-ANDROID.md](REMOVE-ANDROID.md)).
  `super` (10.9 GiB) is swap since 2026-12-30.
- Bootloader: One UI 7's `abl` (`X810XXS5CYG1`), unlocked, never to be
  replaced or locked ([SAFETY.md](SAFETY.md), [BOOTLOADER.md](BOOTLOADER.md)).
  `vbmeta` has verification disabled. `recovery` holds OrangeFox R12 with
  our device-tree fix and without its entries for `persist`, `efs` and
  `sec_efs` since 2026-12-30. Seen there once: it starts, adb as root,
  none of those three partitions mounted, `restore-boot-set.sh compare`
  works; touch works and the picture is clean, without TWRP's glitches
  (the owner). A write from it is not on record. Until that day it was TWRP 3.7.1 with the same fix;
  its image is kept for the way back.
- Installed: release image of 2026-12-28 with updates by pacman since.
  Kernel r62 (linux-gts9p 7.4.0-46: r60, which is r57, the storage link at
  gear 5, plus the panel's own 60 Hz drive in the 60 and 30 Hz modes, and
  switches and test files for the display's idle power that change nothing
  by default, the command line without `pd_ignore_unused` and
  `regulator_ignore_unused`; and `dm-inlinecrypt` built in, with patch
  0207) since 2026-12-30 15:54; the early boot of -46 (gts9p-early-boot
  -17: the root by its partition and through the storage controller's
  engine, the Weaver tool, the boot PIN's whole way, the clock set before
  the root is written, notices at the prompt) since 16:24. Installed 16:44 and
  running since 17:00: 7.4.0-47 (early boot -18: an encryption gives the
  unused blocks back to the flash when it is done). Since -42 the package
  also has the command `gts9p-encryption` (how things stand, the requests
  for the next start, a copy of the LUKS header; since -43 the PIN taken
  off).
- Running since the night of 2026-12-30: linux-gts9p 7.4.0-52 (kernel r65:
  `/dev/ntsync`), gts9p-device 1.0.982-28 (`GSK_RENDERER=cairo` in the
  session, no `TU_DEBUG`), gts9p-fingerprint-target 0.1.0-2 (Qt, draws the
  reader's target; seen working by the owner; the GTK one is removed),
  galaxy-companion-gts9p 1.1.0.166-28. Seen after the start: the PIN taken,
  the volume opened through the engine, swap on `super` by itself, 0 failed
  units. The finger works without the old overlay (the owner). Not seen yet:
  Proton using ntsync.
- From 2026-12-30 22:25: linux-gts9p 7.4.0-51 (kernel r64: the
  multi-generation LRU and zswap; kexec and the crash-dump kernel off),
  early boot -22 (black prompt that names no kind of key, number pad,
  brightness stepped by the volume-down key, power off when nobody
  answers), gts9p-device 1.0.982-26, galaxy-companion-kde 0.4.6. Seen at
  that start: the number pad took the PIN (the owner; it could be a
  little smaller), the volume opened through the engine, nothing of the
  early boot left running, 0 failed units; the brightness steps work
  (the owner). Not seen yet: the power-off.
- **Swap: memory, then zswap, then `super`** (since 2026-12-30, seen):
  10.9 GiB, a new random key at every start, encrypted by the storage
  controller; zram is off then. `gts9p-swap status`. `super` holds no
  Android any more; what an installation reads from it is in
  `/var/lib/gts9p-super` and `device/super-kept/`, the whole partition in
  `device/before-android-removal-2026-12-25/`. It comes up by itself at
  a start (seen), and the game that ran out of memory no longer freezes
  (the owner).
- **The root file system is encrypted, and the storage controller
  encrypts it** (2026-12-30): a LUKS2 volume on `linuxroot`, made in
  place by the early boot at the owner's request (13:40 to 13:56, 223 GiB
  in 16.3 minutes) and rewritten by the owner with 512-byte sectors and a
  new volume key (`gts9p-encryption engine`, about 16:00 to 16:24).
  aes-xts, discards allowed. Since the start at 16:24 the early boot maps
  it with `dm-inlinecrypt` (the UFS controller's inline crypto engine) in
  place of dm-crypt; the volume's key goes through the kernel keyring and
  is not in the mapping's table. Two keys open it: the boot PIN (key slot
  0, through Weaver slot 15 of the secure element; set by the owner
  2026-12-30, a start by it seen at 17:00, 1.1 s from the last digit to
  the opened volume) and the owner's recovery key (slot 2, a cold start
  by it done by the owner). On the evening of 2026-12-30 the owner took
  the PIN off for the count test below and set a new one at the start
  after it (two key slots again: the PIN's and the recovery key's). The
  copy of the header in `device/luks-header/` on the laptop (epoch
  29101, not on the tablet) is from after that and matches; the older
  one there is deleted. It is kept like a key. `cryptsetup status`, `refresh` and a re-encryption
  of the running root do not work on this mapping; everything in the
  header does.
- `userdata` (256 MiB, unused by Linux) carried test volumes for the
  engine on 2026-12-30 and holds what it held before again (written back
  and compared; a copy is in `device/` on the laptop).
- Permission: since 2026-12-29 the owner treats this installation as a test
  system. `boot`, `vendor_boot` and `init_boot` may be written as tests need;
  every other partition write is asked for. The irreversible HwVault lock is
  never to be triggered, and the command allowlists are not relaxed by this.
- Weaver slot 15 holds the value that the boot PIN releases. **Nothing
  may write or try that slot for a test any more**: a write replaces the
  value (the PIN then opens nothing; the recovery key still does), wrong
  tries count against the owner's PIN. In the early boot that is on the
  tablet (-18) the self-test sets and tries its PIN in slot 15, and the
  secure element test reads slot 15 when it is given a key: neither may
  be used there. **Slot 14 is no way out while the root has its PIN.**
  By our own notes on the trusted app (ENCRYPTION-PIN-BUILD.md, "use one
  high slot"), a seed sends the state of all 16 slots, ours with slot 15
  as zero, and the write after it stores that as the element's record:
  setting a test PIN in slot 14 would leave slot 15 without its state,
  and the boot PIN would open nothing (the recovery key still would).
  Tried 2026-12-30 with test values while the PIN was off: after a write
  to slot 14, slot 15 answered its right key as a wrong one and counted
  it. The same test: failures are counted for each slot by itself, and a
  right read of slot 14 does not clear slot 15's. Early boot -19 moved the self-test to slot 14 without
  this in mind (built, virtual machine, never installed). Early boot -20
  (built, virtual machine, **not on the tablet yet**) gives a test
  volume no PIN and asks for none while the root has one, and the
  stand-in element of `test-vm` has the one record. So: no PIN is set
  for any test volume on this tablet while the root's PIN lives. The self-test's
  volume is removed from the tablet. The
  element's credential store has the record that goes with the slot,
  which nothing we may send removes.

- **Packages**: `[x810]`, a signed repository in `/var/lib/x810-repo`, comes
  first in `pacman.conf` (the file before: `/etc/pacman.conf.before-x810`).
  The signing key is only on the laptop.

## What works (seen)

Most of it was seen on the test installation before 2026-12-28; the release
installation has the same packages. What was not looked at again since is among the open items of
[PLAN.md](PLAN.md).

| Area | State |
|---|---|
| Desktop | Plasma 6.8 on Wayland, Adreno 740, 120/60/30/24/10 Hz, touch, S Pen with button and hover circle, rounded corners |
| Boot | The bootloader's picture stays until the splash; 1.7 s kernel, 17.8 s userspace. Password at the first login, finger afterwards |
| Early boot | Ours: on-screen keyboard and `cryptsetup` before the root file system; the root partition encrypted in place by it and opened at the start (2026-12-30); the root opened by the boot PIN and by the recovery key at a start, a PIN set for it at a start (the owner, 2026-12-30). An encryption that is interrupted and goes on: virtual machine and files only. Built and in the virtual machine only (early boot -21, 2026-12-30): a number pad for the PIN, a black prompt at 7 % backlight that volume down steps up, power off after 5 minutes without input, the fixes from the security review (log) |
| Wi-Fi, Bluetooth | Work. In sleep Wi-Fi is off, or stays connected if chosen (15 of 15 sleeps on r40) |
| Sleep | s2idle, the SoC reaches its deepest state; drain about 0.85 % per hour with Wi-Fi off, cause of the rest unknown |
| Sound | Speakers with Samsung's tuning, microphones, back after a restart of the audio DSP. With the exact port of Samsung's processing installed they sound good (the owner) |
| Cameras | All three, in Snapshot |
| Fingerprint | Enrolment, lock screen, `sudo`; also with the Weaver record present |
| USB-C | Monitor at 3840x2160@60, sleep with a monitor, USB sticks, network to a computer |
| Storage | 1.2 GB/s sequential at depth 1, 1.6 GB/s with large requests (r53 and later; held at 307 MB/s before) |
| Video | H.264, HEVC, VP9 and AV1 decoded in hardware through ffmpeg; Firefox uses it for H.264 and HEVC only |
| Power | Temperature alarms, watchdog, charge voltage lowered with battery age, three power profiles |
| Applications | Galaxy Companion for Plasma, Obsidian, Steam for ARM64 (one game played with the ARM Proton) |

## Known faults and limits

- The first try to encrypt (2026-12-30): `e2fsck -p` stopped at files that
  the early boot had deleted while the tablet's clock stood in February
  1970 (it is not set that early): such a time of deletion looks to it
  like the trace of an unfinished deletion. The refusal marked the file
  system as faulty, the system's own check at that start mended it and
  restarted the tablet once. A read-only check afterwards found nothing.
  Fixed in gts9p-early-boot -15: the clock is set from the root's files
  before anything is written (seen on the tablet), the check looks first
  without changing anything, and what it says is kept (seen on the tablet
  where the check passes; a check that refuses in the virtual machine
  only).
- Recovery (TWRP) has faults that the owner has seen and wants mended
  later; which ones is not written down yet. For the way back it did what
  was needed on 2026-12-30 (adb, `getprop`, `blockdev`, `sha256sum`, `dd`).
- At the login screen with the display switched off and the tablet awake
  (as my remote checks leave it), the first press of the power key shows
  the picture for a moment and sends the tablet to sleep; the second press
  wakes it with the picture (owner, 2026-12-30 02:57; the log shows the
  press taken as logind's "suspend"). In a session Plasma takes the key;
  at the login screen nothing looks at the display's state first. Not
  fixed. A touch on the screen should wake the picture without a sleep
  (not tried).
- Waking at the login screen: the first press of the power key woke the
  tablet but the display stayed dark, the second press sent it to sleep again
  (seen by the owner). Cause found: the greeter's compositor switches its
  outputs off before a sleep and nothing switches them on afterwards. A sleep
  hook in gts9p-device does that after a wake by the power key. -22 did not
  help (the owner tried it); -23, on the tablet since 2026-12-29 21:00,
  repeats the request until the panel is on. Works with a real press
  (owner, 2026-12-29), the picture about 3 s after the press. -24 waits
  for the thaw of the user's processes and then asks every 0.15 s: the
  panel on 0.4 s after a wake by the clock, 1.05 s before. Not tried with
  a real press yet.
- Scrolling by finger stutters in some programs. Cause not found.
- Memory: 10.88 GiB of 12 usable, One UI had 10.92.
- An idle tablet with the screen on draws about 2.55 W on a still picture
  whatever the brightness (0.2 W more while a text cursor blinks), and
  0.62 W awake with the panel off. In the 60 Hz mode the panel runs its
  own 60 Hz drive (register 60h) and the tablet draws 0.6 to 0.8 W less:
  1.9 against 2.7 W at backlight 20, 2.2 against 2.8 W at 100, 2.4 against
  3.0 W at 400 (r60). Seen by the owner at 20, 100 and 400 with the
  registers written by hand on r59: the picture is right as long as
  Samsung's gamma offsets for that drive are not written; with them it is
  tinted at low brightness, also once the panel is made to use the level's
  row (F7h 07 under the F1 key). So r60 does not write them. A little
  flash at the switch at 100 and 400. Not seen yet: r60's own 60 Hz mode,
  and levels below 20 and above 400. The Companion has a switch for the
  mode (0.4.4, Display & touch), not tried in a session yet.
  Powering down the display link and controller on a still picture works
  (r58, switches off by default) and saves under 30 mW. In
  [the log](log/2026-12-29.md).
- `systemctl restart plasmalogin.service` can leave a dead login screen
  (frozen last frame, no compositor): stop, wait, start.

Weaver in the early boot, seen on the tablet (2026-12-30): the configuration
query and a read of slot 15 with the test key 1.8 s after the kernel's start,
0.9 s for both. `qcomtee` must not be removed afterwards: its second loading
breaks the fingerprint start for that boot. With it left loaded the
fingerprint start in the same boot is as always (seen in a dozen boots).

The boot PIN (gts9p-early-boot -14, on the tablet since 2026-12-30 02:36):
`init` opens a volume by a PIN through the Weaver tool's mode `serve` (one
session for the whole dialogue, a wait served in it, the recovery key taken
at any time) and sets or changes a PIN on request
(`/var/lib/gts9p-arch/set-boot-pin`, only with a recovery key on the
volume). **Seen on the tablet** (2026-12-30, the self-test's volume in a
file, a PIN that protects nothing, answers from a file instead of the
keyboard): a PIN set over the slot's test value and set again twice, opened
by it at a restart in about a second, several keys in one session, the
count of wrong ones (1 to 4, kept across a restart), the fifth refused with
a wait of 54 s that was served in the session and then opened by the right
PIN, the same wait announced at the next start before anything was asked,
the PIN before refused after a change. The fingerprint start was as always
in every one of those boots. In the virtual machine besides: the root
itself, the recovery key during a wait, an element that does not answer or
does not take a PIN (`test-vm`, ten scenarios for the PIN). Since then on
the root itself (the owner, 2026-12-30): a PIN set at a start, typed on
the on-screen keyboard, and the root opened by it. A finger unlocked
after the rehearsal's runs (the owner); after the root's PIN was set the
fingerprint service is ready, and nobody has said that a finger was tried.

Weaver, not seen: a read or a write while a wait is pending (the tool's
modes `serve` and `wait-read` ask for the wait first and never send a
read into one; its other modes do not ask, and a PIN set after the
recovery key opened the volume during a wait would write and read inside
that wait: not tried anywhere), whether a wait holds other slots, waits
after the seventh failure.
Seen on 2026-12-30: a slot that has been set up is overwritten by seed,
write and read; several reads in one session; the count of failures across
a restart.

## Storage speed

**Encrypted, through the storage controller's engine** (2026-12-30 17:08
to 17:13, linux-gts9p 7.4.0-47, kernel r62; the root with 512-byte
sectors, its free space trimmed; under the baseline's conditions: at the
login screen, on battery, scheduler `none`; the same script, median of
three, in brackets the share of all processors that was busy):

| | not pinned | on cores 3-6 | on cores 0-2 |
|---|---|---|---|
| Sequential write, 1 MiB | 1645 MB/s (7.1 %) | 1657 MB/s (7.2 %) | 1119 MB/s (9.1 %) |
| Sequential read, 1 MiB | 1761 MB/s (7.0 %) | 1773 MB/s (7.4 %) | 1187 MB/s (8.3 %) |
| Random read 4 KiB, depth 1 | 12844 /s (5.3 %) | 12810 /s (5.2 %) | 7244 /s (7.3 %) |
| Random write 4 KiB, synced | 6407 /s (3.0 %) | 6461 /s (3.0 %) | 4549 /s (4.6 %) |
| Random read 4 KiB, 4 threads | 57270 /s (14.5 %) | 57308 /s (14.2 %) | 19761 /s (19.1 %) |

Against the baseline below, not pinned and on the middle cores: small
reads and writes at 97 to 99 %, sequential writes at 83 %, sequential
reads at 82 %. The processors are about as busy as without encryption
(the same share within a point, for less sequential work done: 7 to 13 %
more per megabyte). On the small cores 83 to 91 %; four threads there
72 % in this run and 95 % (26006 a second) in the one half an hour
before, so that figure is not a steady one. That earlier run, in the
owner's session on the charger (16:40): 1516 to 1673 MB/s written and
1571 to 1783 read not pinned, the other small figures the same.

**Written in full, the flash was slow; after a trim it was fast.**
Encrypting in place writes every block of the partition, the unused ones
too. Right after the rewrite, before any trim, the engine wrote 461 MB/s
sequentially (read 1596); after `fstrim /` (199 GiB given back, 3 s) 1480
and more. One sequence on one tablet: the flash's write buffer was full
again in the same reading (`wb_cur_buf` 0x108 before, 0x1000 after), and
what the trim did was not told apart from what the buffer's recovery did. The first reading of the dm-crypt root (below) was taken in
that state as well, so its sequential write figure says little about
dm-crypt. From early boot -18 on the check after an encryption gives the
unused blocks back (`e2fsck -E discard`), and `gts9p-encryption engine`
runs `fstrim` when it is done.

**Encrypted, through dm-crypt, a first reading** (2026-12-30 14:15, kernel
r60, 4096-byte sectors, not trimmed; in the owner's session and on the
charger, so not under the baseline's conditions):

| | not pinned | on cores 3-6 | on cores 0-2 |
|---|---|---|---|
| Sequential write, 1 MiB | 409 MB/s (8.9 %) | 363 MB/s (8.0 %) | 353 MB/s (9.2 %) |
| Sequential read, 1 MiB | 1074 MB/s (13.1 %) | 1112 MB/s (13.0 %) | 505 MB/s (11.6 %) |
| Random read 4 KiB, depth 1 | 8666 /s (4.7 %) | 8708 /s (4.5 %) | 5513 /s (6.1 %) |
| Random write 4 KiB, synced | 5818 /s (3.7 %) | 5898 /s (3.3 %) | 3933 /s (4.5 %) |
| Random read 4 KiB, 4 threads | 36209 /s (14.8 %) | 35630 /s (14.9 %) | 20605 /s (19.1 %) |

The kernel encrypts with the processor's AES instructions (`xts-aes-ce`)
there. Without dm-crypt's read and write queues sequential reads were 932
MB/s and writes 271 (409 with them), small reads and writes 5 to 8 %
better; with the processors held at
full clock reads reached 1572 MB/s. On a small, freshly made test volume
on `userdata` dm-crypt wrote 0.73 to 0.86 GB/s and read 0.84 to 0.96,
the engine 1.1 to 1.4 and 1.6 to 1.7. How the engine is used:
[ENCRYPTION-PLAN.md](ENCRYPTION-PLAN.md).

**The baseline, not encrypted:**

Root file system not encrypted, kernel r57 (linux-gts9p 7.4.0-31, the link at
HS gear 5 under load), scheduler `none`, on battery, at the login screen,
2026-12-29 21:22 to 21:26. `tools/disk-bench.py /var/tmp [CPUS]`, median of
three; in brackets the share of all processors that was busy.

| | not pinned | on cores 3-6 (middle) | on cores 0-2 (small) |
|---|---|---|---|
| Sequential write, 1 MiB | 1976 MB/s (7.7 %) | 1983 MB/s (7.8 %) | 1353 MB/s (9.5 %) |
| Sequential read, 1 MiB | 2144 MB/s (8.0 %) | 2136 MB/s (7.9 %) | 1425 MB/s (8.9 %) |
| Random read 4 KiB, depth 1 | 13142 /s (5.2 %) | 13253 /s (5.3 %) | 8269 /s (6.8 %) |
| Random write 4 KiB, synced | 6489 /s (3.1 %) | 6559 /s (3.1 %) | 5013 /s (4.0 %) |
| Random read 4 KiB, 4 threads | 58681 /s (13.9 %) | 58954 /s (13.5 %) | 27410 /s (19.8 %) |

Every figure depends on the cores the benchmark runs on, so a comparison
needs all three columns, under the same conditions.
Raw reads of 64 MiB blocks reach 2.2 to 2.9 GB/s. Earlier kernels, for the
record: r52 275 MB/s sequential (the engine's clock at 19.2 MHz); r53 1164
and 1210 MB/s (100 MHz); r56 1259 and 1359 MB/s not pinned (the clock
following the controller, the link at gear 4).

## Logs

Dated, kept as written; later entries correct earlier ones.

| Log | Contents |
|---|---|
| [2026-12-23](log/2026-12-23.md) | Inventory, One UI 9's `devcfg` and the reserved bus (GPIO 64/65, DMA channel 5), TWRP, first Linux boots, sound, first monitor and fingerprint findings |
| [2026-12-24](log/2026-12-24.md) | Own kernel, storage lost on 7.2.9 at upstream's HEAD, mainline 7.4, Bluetooth at boot, One UI's last start, battery gauge, monitor solved |
| [2026-12-25](log/2026-12-25.md) | Fingerprint works, darkening in the kernel, memory given back, USB controller and monitor, splash |
| [2026-12-26](log/2026-12-26.md) | Boot picture, sleep with monitor, Wi-Fi in sleep, video decoder, DSP restart, r47 (watchdog, alarms), scrolling; up to 2026-12-28 |
| [2026-12-28](log/2026-12-28.md) | Release installation, Steam, speaker port, pen, brightness, Companion |
| [2026-12-29](log/2026-12-29.md) | Early boot, Weaver on the tablet, storage speed, gear 5, idle power and the 60 Hz drive |
| [2026-12-30](log/2026-12-30.md) | The 60 Hz drive without Samsung's offsets (r60), the Companion's switch; the root encrypted, the storage controller's engine, the boot PIN on the root, storage speed encrypted, a check of what these documents claim |
| [Encryption plan, as it grew](log/2026-12-29-encryption-plan.md) | Review, questions and answers behind [ENCRYPTION-PLAN.md](ENCRYPTION-PLAN.md) |
| [Fingerprint checklist](log/2026-12-24-fingerprint-checklist.md) | The three finished steps to the fingerprint stack |
