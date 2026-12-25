#!/bin/bash
# SPDX-License-Identifier: MIT
# Build the packages, in dependency order.  Run as root in an aarch64 Arch
# Linux ARM system: makepkg itself runs as the unprivileged user `builder`.
#   build-packages.sh OUT_DIR [PACKAGE...]
set -euo pipefail
out=$(mkdir -p "${1:?OUT_DIR}" && cd "$1" && pwd); shift
root=$(cd "$(dirname "$0")/.." && pwd)
order=(qrtr rmtfs tqftpserv lv2-bankstown gts9p-wifi-firmware gts9p-sensors
  gts9p-fingerprint gts9p-camera linux-gts9p gts9p-device galaxy-companion-gts9p
  galaxy-companion-kde gts9p-screen-corners gts9p-display-calibration gts9p-battery-health networkmanager)
[ $# = 0 ] || order=("$@")
pacman -S --needed --noconfirm base-devel git meson rust zstd linux-firmware-atheros
id builder >/dev/null 2>&1 || useradd -m builder
work=/home/builder/work; mkdir -p "$work" "${SRCDEST:=/home/builder/src}"
for p in "${order[@]}"; do
  # makepkg runs with -d: what a package needs to build is installed here.
  mapfile -t need < <(source "$root/packages/$p/PKGBUILD" >/dev/null 2>&1; printf '%s\n' "${makedepends[@]}")
  [ ${#need[@]} = 0 ] || [ -z "${need[0]}" ] || pacman -S --needed --noconfirm "${need[@]}"
  rm -rf "${work:?}/$p"; cp -r "$root/packages/$p" "$work/$p"; mkdir -p "$work/out"
  chown -R builder: "$work" "$SRCDEST"
  # -d: the runtime dependencies include our own packages; pacman checks them
  # when the image is built.
  # X810_REPO: galaxy-companion-kde packages companion-kde/ of this checkout.
  runuser -u builder -- env HOME=/home/builder SRCDEST="$SRCDEST" PKGDEST="$work/out" X810_REPO="$root" \
    PKGEXT=.pkg.tar.zst bash -c "cd '$work/$p' && makepkg -df --noconfirm --nocheck"
  mv "$work/out/$p"-[0-9]*.pkg.tar.zst "$out/"
  [ "$p" != qrtr ] || pacman -U --noconfirm "$out"/qrtr-[0-9]*.pkg.tar.zst
done
