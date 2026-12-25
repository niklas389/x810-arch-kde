#!/bin/bash
# SPDX-License-Identifier: MIT
# Read-only backup of the tablet's small partitions and partition tables over
# adb, from One UI with Magisk root (Shell must be allowed in Magisk).
# Nothing is written to the tablet: every image is streamed to the laptop and
# its SHA-256 is compared with one computed on the tablet.
#   backup-partitions.sh DIR      (DIR belongs under device/, never in git)
set -euo pipefail
out=${1:?DIR}; mkdir -p "$out"; cd "$out"
# Large or reproducible: Android's system, data and carrier files.
skip=' super userdata cache prism sda sdb sdc sdd sde sdf '
root() { adb shell "su -c '$1'" </dev/null | tr -d '\r'; }
[ "$(root 'id -u')" = 0 ] || { echo "no root over adb" >&2; exit 1; }

root 'ls -l /dev/block/by-name/' > by-name.txt
for lun in sda sdb sdc sdd sde sdf; do
  root "sgdisk --android-dump /dev/block/$lun" > "gpt-$lun.txt" || true
  size=$(root "blockdev --getsize64 /dev/block/$lun")
  # 64 blocks of 4096 bytes at each end: both GPT copies with room to spare.
  adb exec-out "su -c 'dd if=/dev/block/$lun bs=4096 count=64 2>/dev/null'" > "gpt-$lun-first.bin"
  adb exec-out "su -c 'dd if=/dev/block/$lun bs=4096 skip=$((size / 4096 - 64)) count=64 2>/dev/null'" > "gpt-$lun-last.bin"
done

: > SHA256SUMS; fail=0
for name in $(root 'ls /dev/block/by-name/'); do
  case $skip in *" $name "*) continue;; esac
  adb exec-out "su -c 'dd if=/dev/block/by-name/$name bs=1048576 2>/dev/null'" > "$name.img"
  remote=$(root "sha256sum /dev/block/by-name/$name" | cut -d' ' -f1)
  local_=$(sha256sum "$name.img" | cut -d' ' -f1)
  if [ "$remote" = "$local_" ]; then echo "$local_  $name.img" >> SHA256SUMS
  else echo "MISMATCH $name (tablet $remote, laptop $local_)" >&2; fail=1; fi
done
echo "$(wc -l < SHA256SUMS) partitions saved and verified in $PWD"
exit $fail
