#!/bin/bash
# SPDX-License-Identifier: MIT
# Static checks of a built root filesystem; run on aarch64 (or with qemu-user).
set -uo pipefail
new=${1:?ROOTFS}; bad=0
err() { echo "FAIL $*"; bad=1; }
inroot() { chroot "$new" /usr/bin/env -i PATH=/usr/bin LANG=C.UTF-8 "$@"; }
[ -x "$new/usr/lib/systemd/systemd" ] || err "no systemd where the initramfs expects it"
k=("$new"/usr/lib/modules/*/); [ ${#k[@]} = 1 ] || err "expected one kernel, got ${k[*]}"
(cd "${k[0]}/android" && sha256sum --quiet -c SHA256SUMS) || err "boot set hashes"
grep -q '^LABEL=UBTS9U_UFS / ext4' "$new/etc/fstab" || err fstab
while read -r u; do [ -e "$new/usr/lib/systemd/system/$u" ] || err "preset unit missing: $u"
done < <(sed -n 's/^enable //p' "$new"/usr/lib/systemd/system-preset/80-gts9p*.preset)
# Every binary of the repackaged Fedora builds must link against Arch.
n=0
while IFS= read -r f; do
  file=$new$f; [ -f "$file" ] && [ ! -L "$file" ] || continue
  [ "$(head -c4 "$file" | tr -d '\0')" = $'\x7fELF' ] || continue
  case $f in *.ko|/usr/lib/ubuntu-gts9u/fingerprint/*|/usr/lib/firmware/*) continue;; esac # kernel / Android ABI
  r=$(inroot ldd -r "$f" 2>&1); n=$((n+1))
  echo "$r" | grep -qE 'not found|undefined symbol|version .* not' && { err "$f"; echo "$r" | grep -E 'not found|undefined|version' | head -5; }
done < <(inroot pacman -Qlq gts9p-sensors gts9p-fingerprint gts9p-camera gts9p-device qrtr rmtfs tqftpserv lv2-bankstown | sort -u)
echo "linked: $n ELF files checked"
while IFS= read -r f; do
  i=$(head -1 "$new$f" | sed -n 's/^#! *\([^ ]*\).*/\1/p'); [ -z "$i" ] || [ -e "$new$i" ] || err "$f needs $i"
done < <(inroot pacman -Qlq gts9p-device galaxy-companion-gts9p linux-gts9p | grep -E '^/usr/(libexec|bin)/.+[^/]$')
inroot systemd-analyze verify $(cd "$new/usr/lib/systemd/system" && ls | grep -E 'gts9|galaxy-companion|hexagon|pd-mapper|rmtfs|tqftp' | grep -vE '@|\.d$') 2>&1 | grep -vE 'Failed to (check|open)|man page|Unit .* not found|^$' | head -20
inroot pacman -Dk || err "pacman dependency check"
[ $bad = 0 ] && echo "rootfs checks passed"; exit $bad
