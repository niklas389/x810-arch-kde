#!/bin/bash
# SPDX-License-Identifier: MIT
# Make the Android boot images for a kernel built by build-kernel-series.sh,
# and lay the result out as the on-tablet installer expects it.
#
#   tools/bundle-kernel.sh SERIES_OUT [RESULT]
#
# SERIES_OUT is WORKDIR/out of tools/build-kernel-series.sh, under work/.
# RESULT (default work/kernel-series) gets usr/lib/modules/<release>/ with the
# modules and android/{boot,init_boot,vendor_boot,dtbo}.img, SHA256SUMS.
#
# The images are upstream's layout (its scripts/build-android-v4-bundle.sh,
# work/upstream/kernel-931).  The initial ramdisk and the tablet's Bluetooth
# firmware come from the boot set of the last rootfs build (work/new): they
# are not in this repository, so this step runs here and not in CI.
#
# The kernel command line is ours (packages/linux-gts9p/cmdline.txt):
# upstream's with "quiet" before "loglevel=3", so that the later option wins
# and only critical messages reach the screen (upstream's order shows every
# error-level line on the text console).
#
# The device tree is the one the series builds.  It carries the One UI 9
# changes in its source (patch 0086), so nothing patches it here; this script
# fails if patch-bootset.py would still change it.
set -euo pipefail
repo=$(cd "$(dirname "$0")/.." && pwd)
export X810_BUILDER=$repo/work/kbuilder
in=$(cd "${1:?SERIES_OUT}" && pwd)
res=$(realpath -m "${2:-$repo/work/kernel-series}")
for d in "$in" "$res"; do
	case $d in "$repo"/work/*) ;; *) echo "$d is not under work/" >&2; exit 1 ;; esac
done
[ -f "$in/Image.gz" ] && [ -f "$in/kernel.release" ] || { echo "no series build in $in" >&2; exit 1; }
up=$repo/work/upstream/kernel-931
[ -f "$up/scripts/build-android-v4-bundle.sh" ] || { echo "no upstream tree in $up" >&2; exit 1; }
old=$(ls -d "$repo"/work/new/usr/lib/modules/*/android | head -1)
[ -f "$old/init_boot.img" ] || { echo "no boot set in work/new" >&2; exit 1; }

"$repo/tools/rootless-builder.sh" bash -euo pipefail -c '
in=/x810/$1 res=/x810/$2 old=/new/${3#*/work/new/} U=/x810/work/upstream/kernel-931
export UBUNTU_WORKDIR=/kwork
[ -f /kwork/tools/mkbootimg.py ] || PMOS_ROOTFS_CHROOT=/ bash $U/scripts/stage-android-tools.sh
kver=$(cat $in/kernel.release)
dtb=$in/sm8550-samsung-gts9pwifi.dtb
(cd $in && sha256sum -c --quiet SHA256SUMS)

# The device tree must already be what patch-bootset.py would make of it.
python3 -I - $dtb <<EOF
import importlib.util, pathlib, sys
spec = importlib.util.spec_from_file_location("pb", "/x810/packages/linux-gts9p/patch-bootset.py")
pb = importlib.util.module_from_spec(spec); sys.dont_write_bytecode = True; spec.loader.exec_module(pb)
blob = pathlib.Path(sys.argv[1]).read_bytes()
if bytes(pb.patch_dtb(blob)) != blob:
    sys.exit("the device tree lacks the One UI 9 changes (patch 0086)")
EOF

w=/kwork/bundle-series; rm -rf $w; mkdir -p $w/ov; cd $w
unpack_bootimg --boot_img $old/init_boot.img --out ib >/dev/null
unpack_bootimg --boot_img $old/vendor_boot.img --out vb >/dev/null
(cd ov && lz4 -dc ../vb/vendor_ramdisk00 | cpio -id --quiet)
# The ramdisk says on the screen only what went wrong.
lz4 -dc ib/ramdisk > rd.cpio
python3 -I /x810/packages/linux-gts9p/quiet-initramfs.py rd.cpio rd-quiet.cpio
lz4 -l -12 --favor-decSpeed -f -q rd-quiet.cpio ramdisk-quiet
KERNEL_OUT_DIR=$in INITRAMFS_OVERLAY_DIR=$w/ov KERNEL_DTB=$dtb \
INITRAMFS=$w/ramdisk-quiet CMDLINE_FILE=/x810/packages/linux-gts9p/cmdline.txt \
BUNDLE_OUT_DIR=$w/android bash $U/scripts/build-android-v4-bundle.sh
unpack_bootimg --boot_img android/init_boot.img --out chki >/dev/null
lz4 -dc chki/ramdisk | cmp - rd-quiet.cpio
# Both images carry exactly the built device tree.
unpack_bootimg --boot_img android/vendor_boot.img --out chk >/dev/null
cmp chk/dtb $dtb
python3 -I - android/boot.img $dtb <<EOF
import gzip, pathlib, sys
image = pathlib.Path(sys.argv[1]).read_bytes(); dtb = pathlib.Path(sys.argv[2]).read_bytes()
if image.count(dtb) != 1:
    sys.exit("boot.img does not hold the built device tree exactly once")
EOF
# The installer looks the images up by bare name.
(cd android && sha256sum boot.img init_boot.img vendor_boot.img dtbo.img > SHA256SUMS)
echo "device_tree=built from the series, One UI 9 changes in source (0086)" >> android/BUILD-METADATA.txt

rm -rf $res; mkdir -p $res/usr/lib/modules
cp -a $in/modules-root/usr/lib/modules/$kver $res/usr/lib/modules/
rm -f $res/usr/lib/modules/$kver/build $res/usr/lib/modules/$kver/source
if find $res -name "snvm.ko*" | grep -q .; then echo "snvm.ko in the module set" >&2; exit 1; fi
cp -a $w/android $res/usr/lib/modules/$kver/android
cp $in/config $res/config
echo "$kver" > $res/kernel.release
echo "bundled $kver in ${res#/x810/}"
' _ "${in#"$repo"/}" "${res#"$repo"/}" "$old"
