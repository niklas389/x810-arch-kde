# Status

What holds now, 2026-12-29. How each result was found, with its measurements,
is in the [logs](#logs). "Seen" means seen on the tablet; what was only seen on
the laptop or read in source code says so. What comes next: [PLAN.md](PLAN.md).

## The tablet

- Linux is the only system. Android was removed on 2026-12-28; `userdata` is
  256 MiB, `linuxroot` 223.7 GiB ([REMOVE-ANDROID.md](REMOVE-ANDROID.md)).
  `super` (10.9 GB) still holds One UI 9's vendor files, which the first start
  of an installation reads.
- Bootloader: One UI 7's `abl` (`X810XXS5CYG1`), unlocked, never to be
  replaced or locked ([SAFETY.md](SAFETY.md), [BOOTLOADER.md](BOOTLOADER.md)).
  `vbmeta` has verification disabled. `recovery` is TWRP 3.7.1 with our
  device-tree fix.
- Installed: release image of 2026-12-28 with updates by pacman since.
  Kernel r56 (linux-gts9p 7.4.0-30, the command line without
  `pd_ignore_unused` and `regulator_ignore_unused`) since 2026-12-29 20:31.
- **The root file system is not encrypted yet.**
- Permission: since 2026-12-29 the owner treats this installation as a test
  system. `boot`, `vendor_boot` and `init_boot` may be written as tests need;
  every other partition write is asked for. The irreversible HwVault lock is
  never to be triggered, and the command allowlists are not relaxed by this.
- Weaver slot 15 holds a test value under a test key; the element's credential
  store has the record that goes with it, which nothing we may send removes.

## What works (seen)

Most of it was seen on the test installation before 2026-12-28; the release
installation has the same packages. What was not looked at again since is under
[Open checks](#open-checks).

| Area | State |
|---|---|
| Desktop | Plasma 6.8 on Wayland, Adreno 740, 120/60/30/24/10 Hz, touch, S Pen with button and hover circle, rounded corners |
| Boot | The bootloader's picture stays until the splash; 1.7 s kernel, 17.8 s userspace. Password at the first login, finger afterwards |
| Early boot | Ours: on-screen keyboard and `cryptsetup` before the root file system, tested with a LUKS volume in a file |
| Wi-Fi, Bluetooth | Work. In sleep Wi-Fi is off, or stays connected if chosen (15 of 15 sleeps on r40) |
| Sleep | s2idle, the SoC reaches its deepest state; drain about 0.85 % per hour with Wi-Fi off, cause of the rest unknown |
| Sound | Speakers with Samsung's tuning, microphones, back after a restart of the audio DSP. The exact port of Samsung's processing is installed but not heard yet |
| Cameras | All three, in Snapshot |
| Fingerprint | Enrolment, lock screen, `sudo`; also with the Weaver record present |
| USB-C | Monitor at 3840x2160@60, sleep with a monitor, USB sticks, network to a computer |
| Storage | 1.2 GB/s sequential at depth 1, 1.6 GB/s with large requests (r53 and later; held at 307 MB/s before) |
| Video | H.264, HEVC, VP9 and AV1 decoded in hardware through ffmpeg; Firefox uses it for H.264 and HEVC only |
| Power | Temperature alarms, watchdog, charge voltage lowered with battery age, three power profiles |
| Applications | Galaxy Companion for Plasma, Obsidian, Steam for ARM64 (one game played with the ARM Proton) |

## Known faults and limits

- Waking at the login screen: the first press of the power key woke the
  tablet but the display stayed dark, the second press sent it to sleep again
  (seen by the owner). Cause found: the greeter's compositor switches its
  outputs off before a sleep and nothing switches them on afterwards. A sleep
  hook in gts9p-device does that after a wake by the power key. -22 did not
  help (the owner tried it); -23, on the tablet since 2026-12-29 21:00,
  repeats the request until the panel is on. **Not seen with a real press
  yet.**
- Scrolling by finger stutters in some programs. Cause not found.
- Memory: 10.88 GiB of 12 usable, One UI had 10.92.
- An idle tablet with a nearly dark screen draws about 2.7 W. Not examined.
  One lead: without `clk_ignore_unused` it is about 3.0 W, with six more
  clocks off, four of them the display's ([log](log/2026-12-29.md)).
- USB data to a computer right after a stick or a monitor does not always
  start; turning the plug helps. Patch 0143 is in the kernel, its plug test is
  not done.
- USB controller power saving is off on purpose: it broke the controller after
  a monitor.
- No 4K at 120 Hz over USB-C (neither did One UI).
- GStreamer: one seek case fails, and AV1 loses its first frame. Two resets of
  2026-12-28 during decoder tests came back on no later kernel; unexplained.
- Videos inside Proton games are not played. Steam's default Proton on a new
  installation is the x86 one, which fails under FEX; choose the ARM64 one.
- Battery health has no true figure until a measured discharge has run.
- The boot picture, the unlock warning and the open bootloader stay. Whoever
  has the tablet twice can change the early boot in between.
- Packages of ours that an ordinary system update can replace or break:
  `ffmpeg` and `networkmanager` (Arch's newer version replaces the patched
  one), `gts9p-pen-cursor` (built for exactly one KWin version).

## Open checks

One list, so that nothing has to be searched for in the logs.

Needs the owner's eyes, ears or hands:

- [ ] Speakers with the exact port of Samsung's processing, against before
- [ ] Sound after a sleep and after a restart of the DSP
- [ ] Fingerprint symbols from the package; the Companion's fingerprint page
      and an enrolment through it; a finger in a Plasma password dialog
- [ ] "Natural" screen colours; rounded corners at scale 2.15
- [ ] Plasma's automatic brightness by day and in the dark. If it is good,
      `gts9p-auto-brightness` goes
- [ ] S Pen side button in the Companion's test box and in other programs
- [ ] Laptop right after a monitor, right after a stick, with a turned plug
- [ ] Release installation: cameras, monitor, USB, sleep over a night
- [ ] The larger console font at the next early-boot prompt
- [ ] GPS outdoors, microSD card, keyboard cover, a PPS charger

Needs time or measuring:

- [ ] A night asleep with Wi-Fi connected, and with a monitor
- [ ] `gts9p-battery-measure`: one discharge, for a true capacity
- [ ] The storage engine's clock after a sleep
- [ ] Video: a real web site, long playback, sleep during playback, encoder
- [ ] A real hang ended by the watchdog

Weaver, not seen: a read while a wait is pending, whether a wait holds other
slots, waits after the seventh failure, overwriting a slot that has been set up.

## Storage speed, to compare after encrypting

Root file system not encrypted, kernel r56 (linux-gts9p 7.4.0-26), scheduler
`none`, on battery, logged in to an idle desktop, 2026-12-29 19:56 to 20:00.
`tools/disk-bench.py /var/tmp [CPUS]`, median of three; in brackets the share
of all processors that was busy.

| | not pinned | on cores 3-6 (middle) | on cores 0-2 (small) |
|---|---|---|---|
| Sequential write, 1 MiB | 1259 MB/s (6.2 %) | 1194 MB/s (5.7 %) | 894 MB/s (8.0 %) |
| Sequential read, 1 MiB | 1359 MB/s (5.7 %) | 1379 MB/s (5.7 %) | 939 MB/s (7.5 %) |
| Random read 4 KiB, depth 1 | 12730 /s (5.3 %) | 13096 /s (6.5 %) | 8106 /s (6.8 %) |
| Random write 4 KiB, synced | 6342 /s (3.1 %) | 6432 /s (3.0 %) | 4906 /s (7.2 %) |
| Random read 4 KiB, 4 threads | 57656 /s (13.5 %) | 57664 /s (13.7 %) | 27074 /s (19.7 %) |

Every figure depends on the cores the benchmark runs on, so the comparison
after encrypting needs all three columns again, under the same conditions.
Raw reads of 64 MiB blocks reach 1.9 GB/s. Earlier kernels, for the record:
r52 275 MB/s sequential (the engine's clock at 19.2 MHz), r53 1164 and
1210 MB/s (100 MHz, a run that landed on larger cores).

## Logs

Dated, kept as written; later entries correct earlier ones.

| Log | Contents |
|---|---|
| [2026-12-23](log/2026-12-23.md) | Inventory, One UI 9's `devcfg` and the reserved bus (GPIO 64/65, DMA channel 5), TWRP, first Linux boots, sound, first monitor and fingerprint findings |
| [2026-12-24](log/2026-12-24.md) | Own kernel, storage lost on 7.2.9 at upstream's HEAD, mainline 7.4, Bluetooth at boot, One UI's last start, battery gauge, monitor solved |
| [2026-12-25](log/2026-12-25.md) | Fingerprint works, darkening in the kernel, memory given back, USB controller and monitor, splash |
| [2026-12-26](log/2026-12-26.md) | Boot picture, sleep with monitor, Wi-Fi in sleep, video decoder, DSP restart, r47 (watchdog, alarms), scrolling; up to 2026-12-28 |
| [2026-12-28](log/2026-12-28.md) | Release installation, Steam, speaker port, pen, brightness, Companion |
| [2026-12-29](log/2026-12-29.md) | Early boot, Weaver on the tablet, storage speed |
| [Encryption plan, as it grew](log/2026-12-29-encryption-plan.md) | Review, questions and answers behind [ENCRYPTION-PLAN.md](ENCRYPTION-PLAN.md) |
| [Fingerprint checklist](log/2026-12-24-fingerprint-checklist.md) | The three finished steps to the fingerprint stack |
