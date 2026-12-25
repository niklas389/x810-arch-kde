#!/bin/bash
# SPDX-License-Identifier: MIT
# Build our own kernel for the SM-X810: upstream's pinned Linux and patches
# (work/upstream/fedora-galaxy-tab-s9-plus), cross-compiled with clang in the
# x86_64 builder system work/kbuilder, signed with our own module key.
#
#   tools/build-kernel.sh [UPSTREAM_TREE]     result in work/kernel-own/
#
# UPSTREAM_TREE is a checkout of upstream under work/upstream; the default is
# work/upstream/kernel-931, commit aee26e6: the source of upstream's kernel
# release 931, which runs on this tablet.  Build only commits upstream has
# released as a kernel: clone HEAD (935) was mid-experiment and lost the
# storage in four of six boots (docs/STATUS.md, 2026-12-24).
#   git -C work/upstream/fedora-galaxy-tab-s9-plus archive aee26e6 | tar -x -C work/upstream/kernel-931
# A different tree than last time rebuilds from scratch, with a new module
# signing key.
#
# The boot images are upstream's layout; initial ramdisk and the tablet's
# Bluetooth firmware are taken from the boot set of the last rootfs build
# (work/new).  The module signing key stays in
# work/kbuilder/kwork/build/linux-gts9uwifi/certs: never publish it, and keep
# it, because modules built later must be signed with the same key.
#
# One-time setup of the builder system:
#   X810_BUILDER=$PWD/work/kbuilder X810_STRIP=1 tools/rootless-builder.sh setup archlinux-bootstrap-x86_64.tar.zst
#   then inside: pacman -Syu base-devel clang llvm lld bc dtc pahole cpio git
#                python openssl kmod rsync lz4 libelf android-tools
set -euo pipefail
repo=$(cd "$(dirname "$0")/.." && pwd)
export X810_BUILDER=$repo/work/kbuilder
tree=$(cd "${1:-$repo/work/upstream/kernel-931}" && pwd)
case $tree in "$repo"/work/upstream/*) ;; *) echo "upstream tree must be under work/upstream" >&2; exit 1 ;; esac
[ -f "$tree/scripts/build-mainline-kernel.sh" ] || { echo "no upstream tree in $tree" >&2; exit 1; }
[ -x "$X810_BUILDER/usr/bin/clang" ] || { echo "no builder system in $X810_BUILDER" >&2; exit 1; }
old=$(ls -d "$repo"/work/new/usr/lib/modules/*/android | head -1)
[ -f "$old/init_boot.img" ] || { echo "no boot set in work/new" >&2; exit 1; }

"$repo/tools/rootless-builder.sh" bash -euo pipefail -c '
old=/new/${1#*/work/new/}
export UBUNTU_WORKDIR=/kwork LOCALVERSION=-x810
U=/x810/$2
if [ "$(cat /kwork/built-from 2>/dev/null)" != "$U" ]; then export KERNEL_CLEAN=1; fi
B=/kwork/build/linux-gts9uwifi K=/kwork/out/kernel-gts9uwifi
git config --global --add safe.directory "*"
mkdir -p /kwork
[ -d /kwork/linux-mainline/.git ] || bash $U/scripts/fetch-mainline.sh
[ -f /kwork/tools/mkbootimg.py ] || PMOS_ROOTFS_CHROOT=/ bash $U/scripts/stage-android-tools.sh
cd /
bash $U/scripts/build-mainline-kernel.sh
echo "$U" > /kwork/built-from
kver=$(cat $K/kernel.release)
mods=$K/modules-root/usr/lib/modules/$kver

# Our modules: built against this kernel, signed like the rest.
rm -rf /kwork/k250a-power; cp -r /x810/packages/linux-gts9p/k250a-power /kwork/k250a-power
make -C /kwork/build/linux-src-gts9uwifi O=$B ARCH=arm64 LLVM=1 M=/kwork/k250a-power modules
$B/scripts/sign-file sha512 $B/certs/signing_key.pem $B/certs/signing_key.x509 /kwork/k250a-power/gts9p_k250a_power.ko
install -Dm644 /kwork/k250a-power/gts9p_k250a_power.ko $mods/updates/gts9p_k250a_power.ko
# TrustZone owns the K250A bus on One UI 8/9 firmware: its driver resets the tablet.
rm -f $mods/updates/snvm.ko*
depmod -b $K/modules-root/usr $kver

rm -rf /kwork/bs; mkdir -p /kwork/bs/ov; cd /kwork/bs
unpack_bootimg --boot_img $old/init_boot.img --out ib >/dev/null
unpack_bootimg --boot_img $old/vendor_boot.img --out vb >/dev/null
(cd ov && lz4 -dc ../vb/vendor_ramdisk00 | cpio -id --quiet)
KERNEL_OUT_DIR=$K INITRAMFS_OVERLAY_DIR=/kwork/bs/ov KERNEL_DTB=$K/sm8550-samsung-gts9pwifi.dtb \
INITRAMFS=/kwork/bs/ib/ramdisk CMDLINE_FILE=$U/configs/vendor_boot/cmdline.txt \
BUNDLE_OUT_DIR=/kwork/bs/android bash $U/scripts/build-android-v4-bundle.sh
cmp android/init_boot.img $old/init_boot.img
python3 -I /x810/packages/linux-gts9p/patch-bootset.py /kwork/bs/android
# The installer looks the images up by bare name.
(cd android && sha256sum boot.img init_boot.img vendor_boot.img dtbo.img > SHA256SUMS)
echo "arch_patch=gpio-reserved-ranges 64-65, dma-channel-mask 0x1e (patch-bootset.py)" >> android/BUILD-METADATA.txt

out=/x810/work/kernel-own
rm -rf $out; mkdir -p $out/usr/lib/modules
cp -a $mods $out/usr/lib/modules/
rm -f $out/usr/lib/modules/$kver/build $out/usr/lib/modules/$kver/source
cp -a /kwork/bs/android $out/usr/lib/modules/$kver/android
cp $K/config $out/config
echo "$kver" > $out/kernel.release
echo "built $kver in work/kernel-own"
' _ "$old" "${tree#"$repo"/}"
