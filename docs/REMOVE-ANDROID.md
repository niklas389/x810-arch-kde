# Giving Linux the whole storage

How Android was removed from this tablet and Linux installed on the whole storage,
on 2026-12-28 ([log](log/2026-12-28.md)).

> [!WARNING]
> This is a record of one tablet, not a general guide. It deletes everything in
> Android's storage. Read [SAFETY.md](SAFETY.md) first. Every write named here
> needs the owner's yes, partition by partition.

## What changes

Only two partitions change. All others stay, with their numbers, so that the
bootloader and the recovery still find what they look for.

| Partition | Before | After |
|---|---|---|
| `userdata` | Android's data, 112 GB | 256 MiB, not used |
| `linuxroot` | Linux, next to Android | 223.7 GiB |

The Linux that was installed is lost as well, because `linuxroot` begins
somewhere else. Between the two steps below, the tablet starts nothing but the
recovery.

## What Linux needs from the other partitions

| Partition | Used for | When |
|---|---|---|
| `efs` | Wi-Fi and Bluetooth addresses | Every start |
| `sec_efs` | Calibration of speakers and fingerprint reader | Every start |
| `persist` | Calibration of the sensors | Every start |
| `apnhlos`, `dsp`, `modem` | Firmware of the DSPs, trusted apps, GPS | Every start |
| `abl` | The lettering of the boot splash; only read | First start |
| `super` | Firmware, fingerprint software, Samsung's speaker table | First start of an installation |
| Android's `vendor_boot`, saved before | Colour calibration | Once |

`super` has been swap since 2026-12-30. What an installation needs from it is kept
in `/var/lib/gts9p-super`; [BUILDING.md](BUILDING.md#5-make-the-installation-zip)
says how it gets into a new image.

## The steps

On the computer, make both ZIPs. The command asks for the password of the new
system:

    RELEASE=1 tools/make-install-zip.sh USER [SSH_PUBLIC_KEY_FILE]

With the tablet in recovery (hold Volume Up and Power):

1. Give Linux the storage. The ZIP checks tablet, storage and partition table
   first, and saves the old table:

       adb push all-storage-for-linux-sm-x810.zip /tmp/      # then flash it

   If it asks for it, restart into the recovery.
2. Install the system. Use sideload; from `/tmp` the recovery runs out of
   memory:

       adb shell twrp sideload
       adb sideload arch-kde-sm-x810.zip

3. Restart.

## What went differently

- After writing the partition table the tablet restarted before `userdata` was
  formatted; why is not known. Run again, the ZIP says "Already done". The
  missing step is `make_f2fs -g android /dev/block/by-name/userdata`.
- Until the system is installed, the tablet restarts in a loop when left alone.
  Hold Volume Up and Power for the recovery.
- The first try ran out of memory with the ZIP in `/tmp`. The image must be
  smaller than the recovery's free memory (9.4 GiB); `make-install-zip.sh` refuses
  a larger one.
- An installation over Linux does not save Android's `vendor_boot`, so the colour
  calibration was made by hand from the copy saved before:

      sudo /usr/libexec/gts9p-display-calibration-build --image vendor_boot.img \
          build /var/lib/gts9p-display/panel-natural.icc

## No way back

Returning to One UI would need Android's own boot images and new `userdata` and
`metadata`. It must not be done by locking the bootloader or taking a Samsung
update: see [SAFETY.md](SAFETY.md).
