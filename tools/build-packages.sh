#!/bin/bash
# SPDX-License-Identifier: MIT
# Build the packages, in dependency order.  Run as root in an aarch64 Arch
# Linux ARM system: makepkg itself runs as the unprivileged user `builder`.
#   build-packages.sh OUT_DIR [PACKAGE...]
set -euo pipefail
out=$(mkdir -p "${1:?OUT_DIR}" && cd "$1" && pwd); shift
root=$(cd "$(dirname "$0")/.." && pwd)
order=(qrtr rmtfs tqftpserv lv2-bankstown gts9p-wifi-firmware gts9p-sensors
  gts9p-fingerprint gts9p-camera unl0kr gts9p-early-boot linux-gts9p gts9p-speaker-dsp gts9p-device galaxy-companion-gts9p
  galaxy-companion-kde gts9p-screen-corners gts9p-fingerprint-target gts9p-pen-cursor gts9p-display-calibration gts9p-battery-health networkmanager
  ffmpeg qqc2-desktop-style x810-keyring)
[ $# = 0 ] || order=("$@")
pacman -S --needed --noconfirm base-devel git meson rust zstd linux-firmware-atheros
id builder >/dev/null 2>&1 || useradd -m builder
work=/home/builder/work; mkdir -p "$work" "${SRCDEST:=/home/builder/src}"
for p in "${order[@]}"; do
  # makepkg runs with -d: what a package needs to build is installed here.
  # These are built against the libraries they depend on: these as well.
  mapfile -t need < <(source "$root/packages/$p/PKGBUILD" >/dev/null 2>&1; printf '%s\n' "${makedepends[@]}"
    case $p in ffmpeg|qqc2-desktop-style) printf '%s\n' "${depends[@]}" ;; esac)
  # Only what is missing: pacman -S would also put back the version of its
  # database where the builder has a newer one of a package.
  [ ${#need[@]} = 0 ] || [ -z "${need[0]}" ] || mapfile -t need < <(pacman -T "${need[@]}")
  [ ${#need[@]} = 0 ] || [ -z "${need[0]}" ] || pacman -S --needed --noconfirm "${need[@]}"
  # Its programs are copied from this system: the keyboard must be our newest.
  if [ "$p" = gts9p-early-boot ]; then
    unl0kr=$(ls -v "$out"/unl0kr-[0-9]*.pkg.tar.zst 2>/dev/null | tail -n 1)
    [ -z "$unl0kr" ] || [ "$(pacman -Qp "$unl0kr")" = "$(pacman -Q unl0kr)" ] || pacman -U --noconfirm "$unl0kr"
  fi
  rm -rf "${work:?}/$p"; cp -r "$root/packages/$p" "$work/$p"; mkdir -p "$work/out"
  chown -R builder: "$work" "$SRCDEST"
  # The keys a PKGBUILD checks its sources against, kept as Arch keeps them.
  [ ! -d "$work/$p/keys/pgp" ] || runuser -u builder -- env HOME=/home/builder gpg --import "$work/$p"/keys/pgp/*.asc
  # -d: the runtime dependencies include our own packages; pacman checks them
  # when the image is built.
  # X810_REPO: galaxy-companion-kde packages companion-kde/ of this checkout.
  # MAKEFLAGS: the builder's makepkg.conf sets none, and make then runs one job.
  # PATH: perl's tools (pod2man, for ffmpeg's manual pages) are in directories
  # that only a login shell adds.
  runuser -u builder -- env HOME=/home/builder SRCDEST="$SRCDEST" PKGDEST="$work/out" X810_REPO="$root" \
    MAKEFLAGS="${MAKEFLAGS:--j$(nproc)}" PATH="$PATH:/usr/bin/site_perl:/usr/bin/vendor_perl:/usr/bin/core_perl" \
    PKGEXT=.pkg.tar.zst bash -c "cd '$work/$p' && makepkg -df --noconfirm --nocheck"
  mv "$work/out/$p"-[0-9]*.pkg.tar.zst "$out/"
  # Built against (qrtr) or copied from (unl0kr, into gts9p-early-boot) by later ones.
  case $p in qrtr|unl0kr) pacman -U --noconfirm "$(ls -v "$out/$p"-[0-9]*.pkg.tar.zst | tail -n 1)" ;; esac
done
