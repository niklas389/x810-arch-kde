#!/bin/bash
# SPDX-License-Identifier: MIT
# Our copy of 1Password's AUR package, for ARM64 (packages/1password-updater).
#   mirror-1password.sh          compare: fails when the original changed in more
#                                than version, release number and checksums
#   mirror-1password.sh --write  take the original over, to be read and committed
# The original is read and edited as text here, never run.
set -euo pipefail
export LC_ALL=C
dir=$(cd "$(dirname "$0")/.." && pwd)/packages/1password-updater
aur=https://aur.archlinux.org/cgit/aur.git/plain
key=3FEF9748469ADBE15DA7CA80AC2D62742012EA22
case ${1:-} in ''|--write) ;; *) sed -n '3,7s/^# \{0,1\}//p' "$0" >&2; exit 1 ;; esac
tmp=$(mktemp -d)
trap 'rm -f -- "$tmp/PKGBUILD" "$tmp/1password.install" "$tmp/new"; rmdir "$tmp"' EXIT
for f in PKGBUILD 1password.install; do
  curl -fsS --proto '=https' --retry 4 --retry-all-errors --retry-delay 15 --max-time 60 \
    -o "$tmp/$f" "$aur/$f?h=1password"
done

# To ARM64.  The checksums are those of the x86_64 files; the signature is
# what makepkg checks instead, and it is not optional (validpgpkeys).
{
  echo "# Mirrored from https://aur.archlinux.org/packages/1password by tools/mirror-1password.sh."
  echo "# Do not edit.  _tarver is replaced by the newest version when the tablet builds it."
  sed -e "s/^arch=('x86_64')\$/arch=('aarch64')/" -e 's/\.x64/.arm64/g' \
      -e "/^sha256sums=(/,/^)/c\\sha256sums=('SKIP' 'SKIP')" "$tmp/PKGBUILD"
} > "$tmp/new"
# What the tablet relies on.
bad=
want() { [ "$(grep -cFx -- "$1" "$tmp/new")" = 1 ] || { echo "the AUR package has changed, no longer there: $1" >&2; bad=1; }; }
want "pkgname=1password"
want "arch=('aarch64')"
want 'source=(https://downloads.1password.com/linux/tar/stable/${CARCH}/${_tar}{,.sig})'
want "sha256sums=('SKIP' 'SKIP')"
want "validpgpkeys=('$key')"
want 'pkgver=${_tarver//-/_}'
[ "$(grep -cE '^_tarver=[0-9]+\.[0-9]+\.[0-9]+(-[0-9]+)?$' "$tmp/new")" = 1 ] || { echo "no _tarver as expected" >&2; bad=1; }
[ "$(grep -cE '^pkgrel=[0-9]+$' "$tmp/new")" = 1 ] || { echo "no pkgrel as expected" >&2; bad=1; }
! grep -nE 'x86_64|[^0-9]x64|amd64' "$tmp/new" >&2 || { echo "still for x86_64" >&2; bad=1; }
bash -n "$tmp/new" || bad=1
[ -z "$bad" ] || exit 1

if [ "${1:-}" = --write ]; then
  install -m644 "$tmp/new" "$dir/1password.PKGBUILD"
  install -m644 "$tmp/1password.install" "$dir/1password.install"
  echo "written: read the changes with git diff, raise pkgver of 1password-updater, build, publish to [x810]"
  exit
fi
plain() { sed -E 's/^(_tarver|pkgrel)=.*/\1=/' "$1"; }
diff -u --label ours --label AUR <(plain "$dir/1password.PKGBUILD") <(plain "$tmp/new") || bad=1
diff -u --label ours --label AUR "$dir/1password.install" "$tmp/1password.install" || bad=1
[ -z "$bad" ] || { echo "the AUR package has changed: tools/mirror-1password.sh --write" >&2; exit 1; }
echo "the AUR package ($(sed -n 's/^_tarver=//p' "$tmp/new")) is the one we have"
