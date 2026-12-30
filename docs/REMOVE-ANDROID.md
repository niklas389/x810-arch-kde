# Giving the whole storage to Linux

How Android was removed from this tablet on 2026-12-28, and Linux installed on
the whole storage ([log](log/2026-12-28.md)). It is a record of one tablet, not a
general guide; what differed from the plan is under "As it went". Read
[SAFETY.md](SAFETY.md) first: every write named here needs the owner's yes,
partition by partition.

## What Linux needs from the Android side

| Partition | Used for | When |
|---|---|---|
| `efs` | Wi-Fi and Bluetooth address | every boot |
| `sec_efs` | speaker and fingerprint calibration | every boot |
| `persist` | sensor calibration, DSP file server | first boot, every boot |
| `apnhlos`, `dsp`, `modem` | firmware: DSPs, TrustZone apps, GNSS | first boot, every boot |
| `abl` | the wordmarks of the boot splash (read only) | first boot |
| `super` (10.9 GB) | firmware, the fingerprint runtime, Samsung's speaker table | first boot of an installation |
| saved Android `vendor_boot` | the display calibration | once |

(Since 2026-12-30 `super` is swap, and an installation reads the kept
copy, `/var/lib/gts9p-super`: docs/BUILDING.md.)

So the first install after Android still reads `super`. Everything else it
gives up is `userdata` (112 GB), which holds nothing Linux uses.

## Plan

1. Only `userdata` and `linuxroot` change (sda34 and sda35). `userdata`
   shrinks to 256 MiB instead of going away: every partition keeps its number,
   and what looks for it (bootloader, recovery) still finds it. `linuxroot`
   gets the rest, 223.7 GiB. All other partitions stay, `super` included:
   10.9 GB buy an installation that can fetch its firmware again at any time.
2. The installed Linux is lost too: `linuxroot` begins somewhere else. The
   install ZIP has to follow at once; until then nothing starts but recovery.
3. Dual boot stays installed. Galaxy Companion shows its page only while a
   boot set of Android is saved. The merge takes the saved one with it (a copy
   is on the laptop), so the page is gone.

Steps, in TWRP:

    RELEASE=1 tools/make-install-zip.sh USER [SSH_PUBLIC_KEY_FILE]   # asks for the password
    adb push all-storage-for-linux-sm-x810.zip /tmp/   # flash; adb pull the saved table
    # if it says so: Reboot -> Recovery
    adb push arch-kde-sm-x810.zip /tmp/                # flash, then start the system

## As it went (2026-12-28)

- Give TWRP the install ZIP with `adb shell twrp sideload` and
  `adb sideload arch-kde-sm-x810.zip`, not from `/tmp`: TWRP's `unzip` holds
  the whole image in memory, and with the ZIP in `/tmp` as well the recovery's
  kernel ran out of memory and restarted. The image must stay below what the
  recovery has free (9.4 GiB); `tools/make-install-zip.sh` refuses a larger one.
- The storage ZIP wrote the table and the tablet restarted before the ZIP
  formatted `userdata` (cause not known). Run again it says "Already done";
  `make_f2fs -g android /dev/block/by-name/userdata` is the step it left out.
  Until the install ZIP has run, the tablet restarts in a loop when left to
  start by itself: hold Volume Up + Power for recovery.
- The display calibration needs Android's `vendor_boot`, which an installation
  over Linux does not save:
  `/usr/libexec/gts9p-display-calibration-build --image vendor_boot.img build /var/lib/gts9p-display/panel-natural.icc`
  as root, with the image from the backup on the laptop.

`tools/twrp/merge-update-binary` checks tablet, disk and table first, writes
both entries in one go and compares the 33 others. `tools/twrp/test-merge.sh`
runs it in a virtual machine with the tablet's own table (36 checks passed,
2026-12-26). On the tablet it ran as far as the table (see above).

There is no way back to One UI without `userdata` and `metadata` being made
again (Android does that from its recovery) and Android's own boot images.
Never relock the bootloader and never take a Samsung update for it.

## Copies

On the laptop, in the ignored `device/`: `backup-2026-12-23` (all small
partitions; without `super userdata cache prism`) and
`before-android-removal-2026-12-25` (`super`, and what Linux has made from the
Android side: firmware, fingerprint runtime, speaker table, display profile,
animations, Android's boot set). A second copy is kept away from the laptop.
