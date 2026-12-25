#!/bin/bash
# SPDX-License-Identifier: MIT
# Two things the image needs that are neither in a package nor on the tablet:
# the AudioReach topology (without it there is no sound card) and the socinfo
# values the sensor DSP daemon reads.  Upstream takes both from the SM-X910
# Ubuntu release at build time; so does this.  Result: work/ultra-files/, a
# tree that rootfs/build-rootfs.sh copies into the image.  Needs e2fsprogs.
set -euo pipefail
repo=$(cd "$(dirname "$0")/.." && pwd); d=$repo/work/dl/ultra; t=$repo/work/ultra-files
url=https://github.com/agcarbajo/ubuntu-galaxy-tab-s9-ultra/releases/download/v2.0.0/ubuntu-26.04-sm-x910-v2.0.0.zip
img_sha=ee600cc10b4d323b08a27629f42929a262d78cb929239530f2dd3822bc917bb7
tplg_sha=58dda02401f4190af8d4addc33f8e7dba9f662db45a97b77c4a71cadaee48b18
mkdir -p "$d/x"; z=$d/${url##*/}
curl -fL -C - -o "$z" "$url"
unzip -q -o "$z" rootfs.img -d "$d/x"; trap 'rm -f "$d/x/rootfs.img"' EXIT
echo "$img_sha  $d/x/rootfs.img" | sha256sum -c --quiet
fw=$t/usr/lib/firmware/qcom/sm8550; q=$t/usr/share/qcom/sm8550/Samsung/gts9uwifi/socinfo
rm -rf "$t"; mkdir -p "$fw" "$q"
debugfs -R "dump /usr/lib/firmware/qcom/sm8550/Samsung-Galaxy-Tab-S9-Ultra-tplg.bin $fw/Samsung-Galaxy-Tab-S9-Plus-tplg.bin" "$d/x/rootfs.img" 2>/dev/null
echo "$tplg_sha  $fw/Samsung-Galaxy-Tab-S9-Plus-tplg.bin" | sha256sum -c --quiet
for f in hw_platform platform_subtype platform_subtype_id platform_version soc_id; do
  debugfs -R "dump /usr/share/qcom/sm8550/Samsung/gts9uwifi/socinfo/$f $q/$f" "$d/x/rootfs.img" 2>/dev/null; [ -s "$q/$f" ]
done
find "$t" -type f | sort
