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
# work/upstream/kernel-931).  The two initial ramdisks are ours, from the
# newest gts9p-early-boot package in work/out: init and busybox in init_boot;
# in vendor_boot the tools that open an encrypted root, next to the tablet's
# Bluetooth firmware, and the two modules of this kernel that reach the
# secure element (qcomtee and the element's rail), for init to load by hand.  That firmware comes from the boot set of the last
# rootfs build (work/new) or of the last bundle (work/kernel-series): it is not in this repository, so this step runs
# here and not in CI.
#
# The kernel command line is ours (packages/linux-gts9p/cmdline.txt):
# upstream's with "quiet" before "loglevel=3", so that the later option wins
# and only critical messages reach the screen (upstream's order shows every
# error-level line on the text console).
#
# The device tree is the one the series builds.  It carries the One UI 9
# changes in its source, so nothing patches it here; this script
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
old=
for d in "$repo"/work/new "$repo"/work/kernel-series; do
	[ -n "$old" ] || [ ! -f "$d"/usr/lib/modules/*/android/vendor_boot.img ] || old=$(echo "$d"/usr/lib/modules/*/android)
done
early=$(ls "$repo"/work/out/gts9p-early-boot-[0-9]*.pkg.tar.zst 2>/dev/null | sort -V | tail -1)
[ -n "$early" ] || { echo "no gts9p-early-boot package in work/out (tools/build-packages.sh)" >&2; exit 1; }
[ -n "$old" ] || { echo "no boot set in work/new or work/kernel-series" >&2; exit 1; }

"$repo/tools/rootless-builder.sh" bash -euo pipefail -c '
in=/x810/$1 res=/x810/$2 old=/x810/$3 early=/out/$4 U=/x810/work/upstream/kernel-931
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
    sys.exit("the device tree lacks the One UI 9 changes")
EOF

w=/kwork/bundle-series; rm -rf $w; mkdir -p $w/ov $w/early; cd $w
# Of the last boot set only the Bluetooth firmware.
unpack_bootimg --boot_img $old/vendor_boot.img --out vb >/dev/null
(cd ov && lz4 -dc ../vb/vendor_ramdisk00 | cpio -id --quiet "usr/lib/firmware/*")
[ -n "$(find ov/usr/lib/firmware -type f)" ] || { echo "no Bluetooth firmware in the last boot set" >&2; exit 1; }
[ -f ov/usr/lib/firmware/qca/hpbtfw21.tlv ] || { echo "no Bluetooth firmware in the last boot set" >&2; exit 1; }
bsdtar -xf $early -C early usr/lib/gts9p-early-boot
e=early/usr/lib/gts9p-early-boot
cp -a $e/vendor/. ov/
for f in usr/bin/cryptsetup usr/bin/unl0kr usr/bin/udevadm usr/bin/resize2fs usr/bin/gts9p-encrypt-root lib/ld-linux-aarch64.so.1; do
	[ -e ov/$f ] || { echo "$early lacks $f" >&2; exit 1; }
done
# The modules for the secure element, as plain files: busybox loads no
# compressed ones.  The signature is inside the file.
mkdir -p ov/usr/lib/gts9p-early-boot/modules
for m in qcomtee gts9p_k250a_power; do
	f=$(find $in/modules-root/usr/lib/modules/$kver -name "$m.ko*" | head -n 1)
	case $f in
		*.ko.zst) zstd -dc -q "$f" > ov/usr/lib/gts9p-early-boot/modules/$m.ko ;;
		*.ko) cp "$f" ov/usr/lib/gts9p-early-boot/modules/$m.ko ;;
		*) echo "no module $m in the series build" >&2; exit 1 ;;
	esac
	tail -c 28 ov/usr/lib/gts9p-early-boot/modules/$m.ko | grep -q "Module signature appended" ||
		{ echo "$m.ko is not signed" >&2; exit 1; }
done
lz4 -l -12 --favor-decSpeed -f -q $e/init-ramdisk.cpio ramdisk-init
KERNEL_OUT_DIR=$in INITRAMFS_OVERLAY_DIR=$w/ov KERNEL_DTB=$dtb \
INITRAMFS=$w/ramdisk-init CMDLINE_FILE=/x810/packages/linux-gts9p/cmdline.txt \
BUNDLE_OUT_DIR=$w/android bash $U/scripts/build-android-v4-bundle.sh
unpack_bootimg --boot_img android/init_boot.img --out chki >/dev/null
lz4 -dc chki/ramdisk | cmp - $e/init-ramdisk.cpio
# The vendor ramdisk unpacks to what went in, and the image keeps its size.
unpack_bootimg --boot_img android/vendor_boot.img --out chkv >/dev/null
mkdir chkv/tree && (cd chkv/tree && lz4 -dc ../vendor_ramdisk00 | cpio -id --quiet)
diff -r --no-dereference ov chkv/tree
[ "$(stat -c %s android/vendor_boot.img)" = 100663296 ] || { echo "vendor_boot.img is not 96 MiB" >&2; exit 1; }
echo "early_boot=${early##*/}" >> android/BUILD-METADATA.txt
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
echo "device_tree=built from the series, One UI 9 changes in source" >> android/BUILD-METADATA.txt

rm -rf $res; mkdir -p $res/usr/lib/modules
cp -a $in/modules-root/usr/lib/modules/$kver $res/usr/lib/modules/
rm -f $res/usr/lib/modules/$kver/build $res/usr/lib/modules/$kver/source
if find $res -name "snvm.ko*" | grep -q .; then echo "snvm.ko in the module set" >&2; exit 1; fi
cp -a $w/android $res/usr/lib/modules/$kver/android
cp $in/config $res/config
echo "$kver" > $res/kernel.release
echo "bundled $kver in ${res#/x810/}"
' _ "${in#"$repo"/}" "${res#"$repo"/}" "${old#"$repo"/}" "${early##*/}"
