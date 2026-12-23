#!/bin/bash
# SPDX-License-Identifier: MIT
# Build the Arch Linux ARM + KDE Plasma root filesystem for the SM-X810.
# Run as root inside an aarch64 Arch Linux ARM system (native, container, or
# chroot with qemu-user binfmt).  See docs/BUILDING.md.
#
#   build-rootfs.sh PKG_DIR TARGET_DIR [OUTPUT.tar.zst]
#
# The image has no user, no password and no Samsung/Qualcomm firmware: the
# installer creates the user, and the tablet provides its own firmware.
set -euo pipefail
pkgs=$(realpath "${1:?PKG_DIR}"); mkdir -p "${2:?TARGET_DIR}"; new=$(realpath "$2"); out=${3:-}
here=$(cd "$(dirname "$0")" && pwd)
[ "$(uname -m)" = aarch64 ] || { echo "needs an aarch64 Arch system" >&2; exit 1; }
[ "$new" != / ] || exit 1

(cd "$pkgs" && rm -f x810.db* x810.files* && repo-add -q x810.db.tar.zst ./*.pkg.tar.zst)
conf=$(mktemp); cleanup() { umount -R "$new"/{proc,sys,dev,run} 2>/dev/null || :; rm -f "$conf"; }
trap cleanup EXIT
cat > "$conf" <<EOF
[options]
Architecture = aarch64
ParallelDownloads = 4
DisableSandbox
SigLevel = Required DatabaseOptional
LocalFileSigLevel = Optional
[x810]
SigLevel = Optional TrustAll
Server = file://$pkgs
[core]
Include = /etc/pacman.d/mirrorlist
[extra]
Include = /etc/pacman.d/mirrorlist
[alarm]
Include = /etc/pacman.d/mirrorlist
EOF

mkdir -p "$new"/{var/lib/pacman,var/log,etc,proc,sys,dev,run,tmp}; chmod 1777 "$new/tmp"
mount -t proc proc "$new/proc"; mount -t sysfs -o ro sysfs "$new/sys"
mount --bind /dev "$new/dev"; mount -t tmpfs tmpfs "$new/run"
mapfile -t list < <(sed 's/#.*//' "$here/packages.txt" | tr -s ' ' '\n' | sed '/^$/d')
pac=(pacman --config "$conf" -r "$new" --cachedir /var/cache/pacman/pkg --noconfirm)
for try in 1 2 3 4 5; do # mirrors drop connections; finished files are kept
  "${pac[@]}" -Syw --needed "${list[@]}" && break
  [ $try -lt 5 ] || exit 1; sleep 5
done
"${pac[@]}" -S --needed "${list[@]}"

inroot() { chroot "$new" /usr/bin/env -i PATH=/usr/bin LANG=C.UTF-8 "$@"; }
cp -a "$here/overlay/." "$new/"
cp /etc/pacman.d/mirrorlist "$new/etc/pacman.d/mirrorlist"
# Our packages replace these; -Syu must not pull Arch's builds or kernel.
sed -i 's/^#\?IgnorePkg.*/IgnorePkg = linux-aarch64 linux-aarch64-rc/' "$new/etc/pacman.conf"
rm -rf "$new/etc/pacman.d/gnupg" # per-machine secret: x810-pacman-init makes it
echo 'LABEL=UBTS9U_UFS / ext4 defaults 0 1' > "$new/etc/fstab"
echo x810 > "$new/etc/hostname"; ln -sf /usr/share/zoneinfo/Europe/Berlin "$new/etc/localtime"
sed -i 's/^#\(en_US.UTF-8 UTF-8\|de_DE.UTF-8 UTF-8\)/\1/' "$new/etc/locale.gen"; inroot locale-gen >/dev/null
echo LANG=en_US.UTF-8 > "$new/etc/locale.conf"; echo KEYMAP=de > "$new/etc/vconsole.conf"
# firstboot would wait forever on a console nobody can see (no keyboard).
ln -sf /dev/null "$new/etc/systemd/system/systemd-firstboot.service"
inroot systemctl enable NetworkManager.service bluetooth.service sddm.service tuned.service tuned-ppd.service systemd-timesyncd.service x810-pacman-init.service
echo uninitialized > "$new/etc/machine-id"
inroot passwd -l root >/dev/null
rm -rf "$new"/var/cache/pacman/pkg/* "$new"/etc/ssh/ssh_host_*

"$here/check-rootfs.sh" "$new"
cleanup; trap - EXIT
[ -z "$out" ] || { tar --xattrs --acls --numeric-owner -C "$new" -cf - . | zstd -T0 -10 -f -o "$out"; sha256sum "$out"; }
