# Architecture

How the system fits together, from the power key to the desktop, and where each
part is in this repository.

## Layers

| Layer | What runs | Where it comes from |
|---|---|---|
| Bootloader | Samsung's `abl` (One UI 7) and firmware (One UI 9), unchanged | The tablet |
| Kernel | Mainline Linux 7.4 with our patch series | [`packages/linux-gts9p`](../packages/linux-gts9p/patches/README.md) |
| Early boot | Our `init`: PIN prompt, secure element, opening the root | `packages/gts9p-early-boot`, `packages/unl0kr` |
| Base system | Arch Linux ARM with systemd | Arch Linux ARM's repositories |
| Device support | Firmware, sound, sensors, cameras, power, fingerprint | [`packages/gts9p-*`](../packages/README.md) |
| Desktop | Plasma 6.8 on Wayland, Galaxy Companion | Arch Linux ARM, [`companion-kde`](../companion-kde/README.md) |

## From the power key to the desktop

1. **`abl`** shows Samsung's logo and the unlock warning, and loads the Android
   boot images. It does not verify them, because the bootloader is unlocked.
2. **The kernel** starts. The display driver takes over the bootloader's picture
   without a flash.
3. **`init`**, in the first ramdisk, loads the modules for the secure element,
   asks for the PIN and opens the encrypted root
   ([ENCRYPTION-PLAN.md](ENCRYPTION-PLAN.md)).
4. **systemd** takes over from the root file system. At the first start of an
   installation, a service fetches Samsung's and Qualcomm's firmware from the
   tablet's own partitions.
5. **The login screen** appears. The first login takes the password; the
   fingerprint works from then on.

| Partition | Contents | Written by |
|---|---|---|
| `boot` | The kernel | `linux-gts9p` |
| `init_boot` | First ramdisk: `init` and busybox | `linux-gts9p`, from `gts9p-early-boot` |
| `vendor_boot` | Device tree, command line, second ramdisk: `cryptsetup`, on-screen keyboard, Bluetooth firmware, two modules | `linux-gts9p` |
| `dtbo`, `vbmeta` | Kept as the bootloader needs them | `dtbo` by `linux-gts9p`, `vbmeta` at the installation |
| `linuxroot` | The encrypted root file system | |
| `super` | Swap with a new key at every start | `gts9p-device` |
| `recovery` | OrangeFox | By hand |

What must never be written is in [SAFETY.md](SAFETY.md).

## How updates reach the tablet

    patches, PKGBUILDs -> packages -> signed repository -> pacman on the tablet
                                                             |
                       linux-gts9p's hook compares and writes the boot partitions

The hook checks every image, saves the partition's previous contents, writes only
what differs and reads it back. After each start, `gts9p-boot-check` compares the
partitions with the installed package and shows a notification if they do not
match.

## What stays on the tablet

This repository contains no firmware and nothing that identifies the tablet.

| Data | Used for | Read from |
|---|---|---|
| Firmware of the DSPs, Wi-Fi, video decoder and trusted apps | The hardware | Firmware partitions, and `super` at the installation |
| Calibration of speakers, sensors and fingerprint reader | Sound, sensors, fingerprint | `efs`, `sec_efs`, `persist` |
| Samsung's speaker and colour tables | Sound, colours | The kept copy in `/var/lib/gts9p-super` |

Packages and images that contain firmware or Steam are built for personal use and
are not published.

## The secure element

A chip of its own keeps the fingerprint's credentials and the secret behind the
PIN. It is reached through one of Samsung's trusted apps, which also has commands
that destroy data or lock the chip for good. Every program here therefore sends
only commands from a fixed list, and the build fails if the source contains
another one ([FINGERPRINT-TODO.md](FINGERPRINT-TODO.md), and CLAUDE.md for the
PIN).

## Security in short

- The storage is encrypted; the key needs the PIN and the secure element, or the
  recovery key.
- The kernel loads only modules signed with our key and runs with lockdown in
  "integrity" mode.
- The bootloader stays unlocked. Someone with the tablet in hand can replace the
  startup software. What follows from this is in
  [ENCRYPTION-PIN-ANALYSIS.md](ENCRYPTION-PIN-ANALYSIS.md).

## The repository

| Folder | Contents |
|---|---|
| `packages/` | One folder per package ([overview](../packages/README.md)) |
| `companion-kde/` | Galaxy Companion for Plasma, with its tests |
| `rootfs/` | Package list, files, and the scripts that build and check the image |
| `tools/` | Build, backup, recovery and test scripts ([overview](../tools/README.md)) |
| `docs/` | This documentation; `docs/log/` is the dated record |
| `work/`, `device/` | Build results and the tablet's own data; ignored by git |
