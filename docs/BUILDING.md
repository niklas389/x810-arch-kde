# Building on an x86-64 Arch laptop

The steps below were run on an Ubuntu host; the Arch package names are untested.

    sudo pacman -S --needed qemu-user-static qemu-user-static-binfmt
    curl -LO https://ca.us.mirror.archlinuxarm.org/os/ArchLinuxARM-aarch64-latest.tar.gz
    curl -LO https://ca.us.mirror.archlinuxarm.org/os/ArchLinuxARM-aarch64-latest.tar.gz.sig
    # Verify with key 68B3537F39A313B3E574D06777193F152BDBE6A6, then as root:
    mkdir -p work/builder && bsdtar -xpf ArchLinuxARM-aarch64-latest.tar.gz -C work/builder

In a chroot of `work/builder` (with /proc, /sys, /dev, /run and resolv.conf, and
this repository bind-mounted at /x810):

    pacman-key --init && pacman-key --populate archlinuxarm
    # Needed under qemu-user: add `DisableSandbox` to [options] in /etc/pacman.conf
    pacman -Rns linux-aarch64; pacman -Syu
    /x810/tools/build-packages.sh /out
    /x810/rootfs/build-rootfs.sh /out /new /out/rootfs.tar.zst

The image has no user and a locked root account; the installer will add one.

`build-packages.sh` installs what each package needs to build. Two things it
does not do:

- `networkmanager` (Arch's package with one patch, see its PKGBUILD) needs
  `openresolv` to build, which conflicts with `systemd-resolvconf`: if the
  builder has that, remove it first (`pacman -Rdd systemd-resolvconf`). The
  build takes long under qemu, and its LTO links need memory: on the laptop
  (16 threads, 30 GB) the unrestricted build ran out. Limit it, for example
  `taskset -c 0-5 tools/rootless-builder.sh bash -c '/x810/tools/build-packages.sh /out networkmanager'`.
- `ffmpeg` (Arch Linux ARM's package with patches for the tablet's video
  decoder, see its PKGBUILD) is built against everything it depends on, so
  the script installs those packages in the builder too. Its source comes
  from FFmpeg's mirror on GitHub (the same signed tag; `git.ffmpeg.org` did
  not answer from the laptop), and the release key is in
  `packages/ffmpeg/keys/pgp`, which the script imports for makepkg's check.
  If the builder's package database is older than its mirror, a package may
  be gone from the mirror (`frei0r-plugins`, 2026-12-28): `pacman -Sy` and
  install that one, or `pacman -U` its newer file; the script only installs
  what is missing. The build takes about 45 minutes under qemu on 12 threads:
  `taskset -c 0-11 tools/rootless-builder.sh bash -c '/x810/tools/build-packages.sh /out ffmpeg'`.
- When upstream's RPMs change: `tools/verify-upstream.sh DIR` checks each
  one's hash and signature. It needs `rpmkeys` (Arch: `rpm-tools`), which the
  x86_64 kernel builder can have installed.

## Without sudo (used on the Arch laptop, 2026-12-23)

Needs `qemu-user-static-binfmt`, an `/etc/subuid` range and util-linux 2.39+.

    tools/rootless-builder.sh setup ArchLinuxARM-aarch64-latest.tar.gz
    tools/rootless-builder.sh bash      # "root" in work/builder; repo at /x810

Inside, run the same commands as above; `/out` is `work/out`, `/new` is `work/new`.
Run `tools/fetch-ultra-files.sh` on the laptop first: without it the image has no sound.

## Kernel

`linux-gts9p` is our own build: mainline Linux at a pinned tag plus the patch
series in `packages/linux-gts9p/patches` (see its README.md), configured by
`packages/linux-gts9p/config`. It is cross-compiled with clang in a second,
x86-64 builder system and packaged afterwards; makepkg does not compile it.

    # once: an x86-64 Arch system in work/kbuilder
    X810_BUILDER=$PWD/work/kbuilder X810_STRIP=1 tools/rootless-builder.sh setup archlinux-bootstrap-x86_64.tar.zst
    X810_BUILDER=$PWD/work/kbuilder tools/rootless-builder.sh pacman -Syu base-devel clang llvm lld bc dtc pahole cpio git python openssl kmod rsync lz4 libelf android-tools

    # kernel, device tree and modules, from a clean checkout of the pinned tag
    X810_BUILDER=$PWD/work/kbuilder tools/rootless-builder.sh bash -c \
      'X810_MODULE_SIGNING_KEY=/x810/work/keys/x810-module-signing.pem /x810/tools/build-kernel-series.sh /kwork74/NAME'
    # boot images, into work/kernel-series
    tools/bundle-kernel.sh work/kbuilder/kwork74/NAME/out
    # the package
    tools/rootless-builder.sh bash -c '/x810/tools/build-packages.sh /out linux-gts9p'

- The module signing key (`work/keys/x810-module-signing.pem`, ignored by
  git) must stay secret and must stay the same for as long as modules built
  earlier are to load. Without `X810_MODULE_SIGNING_KEY` the build makes a new
  one in its work directory.
- GitHub Actions (`.github/workflows/kernel.yml`) runs the same script: for
  every change of the series, and on Mondays against newer kernel releases,
  if there are any. By hand it can build another release or the debug kernel
  (`packages/linux-gts9p/config-debug`, locally `X810_DEBUG=1`). It needs no
  secrets; each run signs its modules with a key of its own.
- `tools/build-kernel-series.sh` needs nothing outside the repository and is
  what a CI job can run. `tools/bundle-kernel.sh` cannot run there yet: the
  initial ramdisk and the tablet's Bluetooth firmware in the vendor ramdisk
  come from the boot set of the last image build (`work/new`).
- On the tablet the package's install step writes only the boot partitions
  that differ, after checking and saving them (`gts9p-kernel-install`).
- `tools/build-kernel.sh` is the earlier route: upstream's own build script
  on Linux 7.2.9 (the kernel of upstream's release 931), kept as the known
  good fallback in `work/kernel-own`.

`packages/linux-gts9p/test-encryption` runs at every build of the package:
the command `gts9p-encryption` against LUKS volumes in files.
`X810_VM_SECTOR=4096` in front of `test-vm` gives the root's disk the
tablet's sector size, `X810_VM_RTC=1970-02-15T17:30:00` the clock that the
tablet has when `init` runs. The machine has no storage engine: `test-vm`
boots with `gts9p.inline=software`, so volumes that go to the engine on
the tablet go to `dm-inlinecrypt` there too and the block layer encrypts
(a kernel from r61 on: `CONFIG_DM_INLINECRYPT` and
`CONFIG_BLK_INLINE_ENCRYPTION_FALLBACK`). `tools/twrp/test-restore.sh` runs `tools/twrp/restore-boot-set.sh` (the boot
set put back through recovery) against a stand-in for adb.

## The early boot in a virtual machine

    X810_BUILDER=$PWD/work/kbuilder tools/rootless-builder.sh \
        /x810/packages/gts9p-early-boot/test-vm /kwork74/rNN/out/Image.gz \
        /out/gts9p-early-boot-VERSION-aarch64.pkg.tar.zst /kwork74/vmtest

The tablet's kernel and both ramdisks under `qemu-system-aarch64` (in the
kernel builder: `pacman -S qemu-system-aarch64 cpio`), with made-up disks: a
plain root, an encrypted one, a recovery key typed another way, encrypting
in place, an encryption that was begun and goes on, one that was cut in the
middle of a step (cryptsetup is killed until that happens), one whose record in
the header was rewritten without a key (`test-luks-header`; it must be left
alone), a file system that the check refuses, the clock in 1970, and the boot PIN: opened by it, wrong ones and a wait, set,
changed, set while the element has a wait pending, refused by the element, the
self-test's volume with a PIN and beside a root that has one, prompts that
nobody answers (`gts9p.idle=` sets the seconds; the tablet has 300), also while
the element makes the next PIN wait, and a number pad that fails. For the secure element there are stand-ins
that speak the Weaver tool's lines, so `init` is tried there and the tool
and the element are not; `openssl` makes the PIN's key a second way. About
a quarter of an hour without hardware acceleration. What it cannot show is in
the script's head.

The on-screen keyboard is a stand-in there as well, except in the scenario `ui`,
which has to be named (`... /kwork74/vmtest-ui ui`, two minutes, needs `dtc`):
the real `unl0kr` on a 2800x1752 framebuffer in the machine's memory, touched
through a virtio touchscreen by `test-ui`. Look at the pictures it leaves in
`WORKDIR/ui/`. The panel, its brightness and its touch layer are the tablet's
alone.

## The swap in a virtual machine

    X810_BUILDER=$PWD/work/kbuilder tools/rootless-builder.sh \
        /x810/packages/gts9p-device/test-swap /kwork74/rNN/out/Image.gz /x810/work/new /kwork74/swaptest

runs `gts9p-swap` with the real kernel in two machines side by side, one
for each way of encrypting: what it refuses, more data than memory and
back, no plain text on the partition, and the swap in memory kept when a
step fails. About five minutes. The storage controller's engine and
systemd's order of things are the tablet's alone.

## Installation ZIP for TWRP

If `device/super-kept/` is there (made on the tablet by `gts9p-super-keep
make`, fetched as root, private), the image gets it as
`/var/lib/gts9p-super`: a tablet whose `super` is swap needs it for the
first start.

    [ANDROID_PERCENT=50] tools/make-install-zip.sh USER [~/.ssh/id_ed25519.pub]

adds the account to `work/new`, makes the ext4 image, packs it with the boot
set and upstream's installer, and makes the storage-split ZIP, in `device/install/` (personal, not in git).
The initial password is in `device/install/CREDENTIALS.txt`.

## Getting in without screen or Wi-Fi

The image runs a USB network gadget: plug the tablet into a computer, which
gets an address by DHCP, then `ssh USER@10.66.0.1`. It replaces upstream's
adb/MTP gadget (`gts9p-usb-gadget`, masked): the tablet has one USB device
controller. `touch /etc/x810/no-usb-net` turns it off.

## TWRP for One UI 8/9 firmware

The stock TWRP image resets on this firmware (docs/log/2026-12-23.md). The patched one
is made from it with magiskboot (from the Magisk APK) and
`tools/patch-twrp-tzfix.py`:

    magiskboot unpack TWRP-gts9p-V2.img          # in an empty directory
    tools/patch-twrp-tzfix.py .
    magiskboot repack TWRP-gts9p-V2.img TWRP-gts9p-V2-tzfix.img
