#!/bin/bash
# SPDX-License-Identifier: MIT
# From a rooted One UI, over adb: go back to Linux, or put TWRP back.
#
#   tools/oneui-boot-set.sh check  DIR      compare DIR with the partitions, write nothing
#   tools/oneui-boot-set.sh linux  DIR      write DIR/{boot,init_boot,vendor_boot,dtbo}.img
#   tools/oneui-boot-set.sh recovery IMAGE  write IMAGE to recovery (One UI replaces
#                                           TWRP with its own recovery at every boot)
#
# DIR is the android/ directory of a boot set, e.g.
# work/kernel-series/usr/lib/modules/<release>/android.  Only the five
# partitions named above are ever written (docs/SAFETY.md); every image is
# checked against DIR/SHA256SUMS and the partition's size first, and every
# partition is read back afterwards.  Nothing reboots here: restart the tablet
# only after this has printed "all verified".  If a write fails, One UI keeps
# running until the restart; the way out is Download Mode and heimdall with
# the same single images.
#
# The Linux side has its own tool for the other direction
# (galaxy-companion-boot-switch); in TWRP use upstream's twrp-boot-set.sh.
set -euo pipefail
cmd=${1:?usage: oneui-boot-set.sh check|linux DIR  |  recovery IMAGE}
src=${2:?usage: oneui-boot-set.sh check|linux DIR  |  recovery IMAGE}
die() { echo "error: $*" >&2; exit 1; }

[ "$(adb get-state 2>/dev/null)" = device ] || die "no tablet in adb (Android) mode"
case "$(adb shell getprop ro.product.device | tr -d '\r')" in gts9p|gts9pwifi) ;; *) false ;; esac || die "not the SM-X810"
adb shell 'command -v twrp >/dev/null' && die "this is TWRP: use upstream's twrp-boot-set.sh"
adb shell su -c id 2>/dev/null | grep -q 'uid=0' || die "no root: allow the shell in Magisk"

root() { adb shell su -c "'$*'" | tr -d '\r'; }
node() { root "readlink -f /dev/block/by-name/$1"; }
part_sha() { root "head -c $2 $(node "$1") | sha256sum" | cut -d' ' -f1; }

case $cmd in
check|linux)
  parts="boot init_boot vendor_boot dtbo"
  [ -f "$src/SHA256SUMS" ] || die "$src has no SHA256SUMS"
  (cd "$src" && sha256sum -c --quiet SHA256SUMS) || die "$src does not match its SHA256SUMS"
  for p in $parts; do grep -q " \.\?/\?$p\.img\$" "$src/SHA256SUMS" || die "SHA256SUMS lacks $p.img"; done
  ;;
recovery)
  parts=recovery
  [ -f "$src" ] || die "no such image: $src"
  ;;
*) die "unknown command: $cmd" ;;
esac

image() { if [ "$cmd" = recovery ]; then echo "$src"; else echo "$src/$1.img"; fi; }

# Sizes and nodes first, for all of them, before anything is written.
for p in $parts; do
  n=$(node "$p"); case $n in /dev/block/sd[a-z][0-9]*) ;; *) die "$p resolves to '$n'" ;; esac
  have=$(root "blockdev --getsize64 $n"); want=$(stat -c %s "$(image "$p")")
  [ "$want" -le "$have" ] || die "$p.img ($want bytes) is larger than its partition ($have)"
  now=$(part_sha "$p" "$want"); new=$(sha256sum "$(image "$p")" | cut -d' ' -f1)
  if [ "$now" = "$new" ]; then echo "$p: already ${new:0:16}"; else echo "$p: ${now:0:16} -> ${new:0:16}"; fi
done
[ "$cmd" != check ] || exit 0

tmp=/data/local/tmp/x810-boot-set
adb shell "rm -rf $tmp && mkdir -p $tmp"
trap 'adb shell "rm -rf $tmp" >/dev/null 2>&1 || true' EXIT
for p in $parts; do
  f=$(image "$p"); want=$(stat -c %s "$f"); new=$(sha256sum "$f" | cut -d' ' -f1)
  [ "$(part_sha "$p" "$want")" != "$new" ] || { echo "$p: unchanged"; continue; }
  adb push "$f" "$tmp/$p.img" >/dev/null
  [ "$(adb shell "sha256sum $tmp/$p.img" | cut -d' ' -f1)" = "$new" ] || die "$p.img arrived damaged; nothing written for it"
  n=$(node "$p")
  root "blockdev --setrw $n; dd if=$tmp/$p.img of=$n bs=1M conv=fsync 2>/dev/null; sync" >/dev/null
  # read back from the flash, not from memory
  root "sync; echo 3 > /proc/sys/vm/drop_caches" >/dev/null
  [ "$(part_sha "$p" "$want")" = "$new" ] || die "$p does NOT hold the image after writing: do not restart, write it again"
  echo "$p: written and read back"
  adb shell "rm -f $tmp/$p.img"
done
echo "all verified"
