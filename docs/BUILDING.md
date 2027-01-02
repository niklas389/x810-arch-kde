# Building

How to build the packages, the kernel, the system image and the installation
ZIP on an x86-64 Arch Linux computer. No step needs root on the computer. The
result is personal: it contains your account and, with some packages, firmware
that must not be passed on.

1. [Set up the builder](#1-set-up-the-builder)
2. [Build the kernel](#2-build-the-kernel)
3. [Build the packages](#3-build-the-packages)
4. [Build and check the image](#4-build-and-check-the-image)
5. [Make the installation ZIP](#5-make-the-installation-zip)

Then: [updating an installed tablet](#updating-an-installed-tablet),
[tests in a virtual machine](#tests-in-a-virtual-machine),
[access without screen or Wi-Fi](#access-without-screen-or-wi-fi),
[a recovery for One UI 8 and 9 firmware](#a-recovery-for-one-ui-8-and-9-firmware).

## 1. Set up the builder

ARM packages are built in an Arch Linux ARM system that runs under emulation.
You need `qemu-user-static-binfmt`, a range for your user in `/etc/subuid`, and
util-linux 2.39 or later.

    sudo pacman -S --needed qemu-user-static qemu-user-static-binfmt
    curl -LO https://ca.us.mirror.archlinuxarm.org/os/ArchLinuxARM-aarch64-latest.tar.gz
    curl -LO https://ca.us.mirror.archlinuxarm.org/os/ArchLinuxARM-aarch64-latest.tar.gz.sig
    # Verify with key 68B3537F39A313B3E574D06777193F152BDBE6A6
    tools/rootless-builder.sh setup ArchLinuxARM-aarch64-latest.tar.gz

`tools/rootless-builder.sh COMMAND` runs a command in it. There, this repository
is `/x810`, `/out` is `work/out` and `/new` is `work/new`. Prepare it once:

    tools/rootless-builder.sh bash
    pacman-key --init && pacman-key --populate archlinuxarm
    # Under emulation: add `DisableSandbox` to [options] in /etc/pacman.conf
    pacman -Rns linux-aarch64; pacman -Syu

On the computer, fetch the speaker files. Without them the image has no sound:

    tools/fetch-ultra-files.sh

## 2. Build the kernel

`linux-gts9p` is mainline Linux at a pinned tag with the
[patch series](../packages/linux-gts9p/patches/README.md) and
`packages/linux-gts9p/config`. It is cross-compiled with clang in a second,
x86-64 builder.

    # once: an x86-64 Arch system in work/kbuilder
    X810_BUILDER=$PWD/work/kbuilder X810_STRIP=1 tools/rootless-builder.sh setup archlinux-bootstrap-x86_64.tar.zst
    X810_BUILDER=$PWD/work/kbuilder tools/rootless-builder.sh pacman -Syu base-devel clang llvm lld bc dtc pahole cpio git python openssl kmod rsync lz4 libelf android-tools

    # kernel, device tree and modules
    X810_BUILDER=$PWD/work/kbuilder tools/rootless-builder.sh bash -c \
      'X810_MODULE_SIGNING_KEY=KEY.pem /x810/tools/build-kernel-series.sh /kwork74/NAME'
    # boot images, into work/kernel-series
    tools/bundle-kernel.sh work/kbuilder/kwork74/NAME/out

- `KEY.pem` is your module signing key, as a path inside the builder. Keep it
  secret, and keep the same one: modules built earlier load only with it. Without
  `X810_MODULE_SIGNING_KEY`, the build makes a new key in its work directory.
- `bundle-kernel.sh` takes the initial ramdisk and the Bluetooth firmware from
  the last image build (`work/new`), so it needs one.
- GitHub Actions runs `build-kernel-series.sh` for every change of the series,
  and on Mondays against newer kernel releases. It needs no secrets; each run
  signs its modules with its own key. Started by hand, it can also build another
  release or the debug kernel (locally `X810_DEBUG=1`).
- `tools/build-kernel.sh` is the older way, with upstream's build script and
  Linux 7.2.9. It is kept as a fallback.

## 3. Build the packages

    tools/rootless-builder.sh bash -c '/x810/tools/build-packages.sh /out'           # all
    tools/rootless-builder.sh bash -c '/x810/tools/build-packages.sh /out NAME ...'  # some

The script installs what each package needs. Run one build at a time in a
builder. These packages need attention:

| Package | What to know |
|---|---|
| `networkmanager` | Needs `openresolv`, which conflicts with `systemd-resolvconf`; if the builder has that, run `pacman -Rdd systemd-resolvconf` first. Linking needs a lot of memory: limit the processors, for example with `taskset -c 0-5` in front |
| `ffmpeg` | About 45 minutes on 12 threads. If a dependency is gone from the mirror, run `pacman -Sy` in the builder and install that one |
| `linux-gts9p` | Needs the boot images of step 2. Its build also tests the encryption commands against volumes in files |

When upstream's RPMs change, `tools/verify-upstream.sh DIR` checks their hashes
and signatures. It needs `rpmkeys` (Arch: `rpm-tools`).

## 4. Build and check the image

    tools/rootless-builder.sh bash -c '/x810/rootfs/build-rootfs.sh /out /new /out/rootfs.tar.zst'
    tools/rootless-builder.sh /x810/rootfs/check-rootfs.sh /new

The image has no user and a locked root account. The next step adds yours.

## 5. Make the installation ZIP

    RELEASE=1 tools/make-install-zip.sh USER [~/.ssh/id_ed25519.pub]

This adds the account, makes the file system, and packs it with the boot images
and upstream's installer into `device/install/`, which git ignores.

- With `RELEASE=1` it asks for the password, stores only its hash, allows SSH
  with keys only, and makes the ZIP that gives Linux the whole storage.
- Without it, Android and Linux share the storage (`ANDROID_PERCENT=50`), and
  the initial password is written to a file next to the ZIP.
- A tablet whose `super` partition is already swap needs a copy of its files for
  the first start. `gts9p-super-keep make` makes it on the tablet; the script puts
  it into the image as `/var/lib/gts9p-super`. It is private.

How the installation went is in [REMOVE-ANDROID.md](REMOVE-ANDROID.md). Read
[SAFETY.md](SAFETY.md) first.

## Updating an installed tablet

    tools/make-repo.sh work/out work/repo

makes a signed package repository. Copy it to the tablet's `/var/lib/x810-repo`;
the command `x810-repo` from `x810-keyring` sets it up in `pacman.conf`, before
Arch's own repositories. Keep its signing key private. Do not
publish the repository: some packages contain firmware or Steam.

Installing `linux-gts9p` writes the boot partitions that differ, after checking
and saving them (`gts9p-kernel-install`).

## Tests in a virtual machine

These run the tablet's kernel under `qemu-system-aarch64` in the kernel builder
(there: `pacman -S qemu-system-aarch64 cpio`).

**The early boot**, about a quarter of an hour:

    X810_BUILDER=$PWD/work/kbuilder tools/rootless-builder.sh \
        /x810/packages/gts9p-early-boot/test-vm /kwork74/NAME/out/Image.gz \
        /out/gts9p-early-boot-VERSION-aarch64.pkg.tar.zst /kwork74/vmtest

It covers plain and encrypted roots, encrypting in place, interruptions, damaged
headers, a wrong clock, and the PIN with everything that can go wrong with it.
Stand-ins play the secure element, so the real one is not tested. The head of
the script says what else it cannot show.

- Add `ui` to test the real on-screen keyboard by touch. It has to be named, and
  needs `dtc`. Look at the pictures in `WORKDIR/ui/`.
- `X810_VM_SECTOR=4096` gives the disk the tablet's sector size,
  `X810_VM_RTC=1970-02-15T17:30:00` the tablet's clock at the start.
- The machine has no storage engine. `test-vm` starts with
  `gts9p.inline=software`, so the kernel encrypts in its place (build r61 or
  later).

**The swap**, about five minutes:

    X810_BUILDER=$PWD/work/kbuilder tools/rootless-builder.sh \
        /x810/packages/gts9p-device/test-swap /kwork74/NAME/out/Image.gz /x810/work/new /kwork74/swaptest

**The way back through recovery**, against a stand-in for adb:
`tools/twrp/test-restore.sh`.

## Access without screen or Wi-Fi

USB is for file transfer. For repairs the tablet can offer a network over the
cable instead, for it has only one USB device controller:
`sudo systemctl disable --now gts9p-usb-gadget` and
`sudo systemctl enable --now x810-usb-net` on the tablet, before it is needed.
The computer gets an address by DHCP; then `ssh USER@10.66.0.1`.

## A recovery for One UI 8 and 9 firmware

The stock TWRP image restarts the tablet on this firmware
([log](log/2026-12-23.md)). The patched one is made with magiskboot, from the
Magisk APK:

    magiskboot unpack TWRP-gts9p-V2.img          # in an empty directory
    tools/patch-twrp-tzfix.py .
    magiskboot repack TWRP-gts9p-V2.img TWRP-gts9p-V2-tzfix.img

The tablet now runs OrangeFox with the same fix.
