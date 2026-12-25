#!/bin/bash
# SPDX-License-Identifier: MIT
# Run a command as "root" inside the aarch64 builder system without sudo: a
# user namespace (needs /etc/subuid, util-linux >= 2.39) and qemu-user binfmt
# with the F flag.  The repository is visible at /x810, work/out at /out and
# work/new at /new.  Without a command: unpack the builder system first.
# X810_BUILDER selects another system, e.g. work/kbuilder: x86_64 Arch for
# cross-compiling the kernel (unpack archlinux-bootstrap with X810_STRIP=1).
#   rootless-builder.sh setup TARBALL
#   rootless-builder.sh COMMAND [ARG...]
set -euo pipefail
repo=$(cd "$(dirname "$0")/.." && pwd); b=${X810_BUILDER:-$repo/work/builder}
ns=(unshare --user --map-root-user --map-auto --mount --pid --fork --kill-child)
if [ "${1:-}" = setup ]; then
  mkdir -p "$b"
  exec "${ns[@]}" bsdtar -xpf "${2:?TARBALL}" -C "$b" --strip-components "${X810_STRIP:-0}"
fi
mkdir -p "$repo/work/out" "$repo/work/new"
exec "${ns[@]}" bash -c '
  set -e; b=$1; repo=$2; shift 2
  # pacman checks free space per mount point: the root has to be one.
  mount --bind "$b" "$b"
  mount --rbind /dev "$b/dev"; mount -t proc proc "$b/proc"
  mount --rbind /sys "$b/sys"; mount -t tmpfs tmpfs "$b/run"; mount -t tmpfs tmpfs "$b/tmp"
  mkdir -p "$b/x810" "$b/out" "$b/new"
  mount --bind "$repo" "$b/x810"; mount --bind "$repo/work/out" "$b/out"; mount --bind "$repo/work/new" "$b/new"
  rm -f "$b/etc/resolv.conf"; cat /etc/resolv.conf > "$b/etc/resolv.conf"
  exec chroot "$b" /usr/bin/env -i PATH=/usr/bin HOME=/root LANG=C.UTF-8 TERM=dumb "$@"
' _ "$b" "$repo" "$@"
