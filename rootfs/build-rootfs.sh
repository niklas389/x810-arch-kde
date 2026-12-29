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

# -p: PKG_DIR may hold several versions, and -9 sorts after -23.
(cd "$pkgs" && rm -f x810.db* x810.files* && repo-add -q -p x810.db.tar.zst ./*.pkg.tar.zst)
# tuned stays for tuned-ppd (Plasma's power profiles, the tablet's tuning);
# its GTK profile editor is not wanted on Plasma.  The others are test and
# developer tools of packages that are needed for something else (v4l-utils:
# ffmpeg, vulkan-tools: kinfocenter, hwloc: onetbb, qt6-tools): programs whose
# only use is the menu entry are left out, for Qt's just the entries.
noextract='usr/bin/qv4l2 usr/bin/qvidcap usr/bin/vkcube usr/bin/vkcubepp usr/bin/vkcube-wayland usr/bin/lstopo usr/share/applications/qv4l2.desktop usr/share/applications/qvidcap.desktop usr/share/applications/vkcube*.desktop usr/share/applications/lstopo.desktop usr/share/applications/assistant.desktop usr/share/applications/designer.desktop usr/share/applications/linguist.desktop usr/share/applications/qdbusviewer.desktop usr/bin/tuned-gui usr/share/applications/tuned-gui.desktop usr/share/man/man8/tuned-gui.8.gz usr/lib/python3*/site-packages/tuned/gtk/*'
conf=$(mktemp); cleanup() { local m; for m in proc sys dev run; do umount -R "$new/$m" 2>/dev/null || umount -R -l "$new/$m" 2>/dev/null || :; done; rm -f "$conf"; }
trap cleanup EXIT
cat > "$conf" <<EOF
[options]
Architecture = aarch64
ParallelDownloads = 4
DisableSandbox
NoExtract = $noextract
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
# In a user namespace sysfs cannot be mounted: bind the host's instead.
mount -t proc proc "$new/proc"; mount -t sysfs -o ro sysfs "$new/sys" 2>/dev/null || mount --rbind /sys "$new/sys"
mount --rbind /dev "$new/dev"; mount -t tmpfs tmpfs "$new/run"
mapfile -t list < <(sed 's/#.*//' "$here/packages.txt" | tr -s ' ' '\n' | sed '/^$/d')
pac=(pacman --config "$conf" -r "$new" --cachedir /var/cache/pacman/pkg --noconfirm)
for try in 1 2 3 4 5; do # mirrors drop connections; finished files are kept
  "${pac[@]}" -Syuw --needed "${list[@]}" && break
  [ $try -lt 5 ] || exit 1; sleep 5
done
# -u: in a TARGET_DIR from an earlier run, -S alone leaves dependencies old.
"${pac[@]}" -Su --needed "${list[@]}"
old=$("${pac[@]}" -Qu || :); [ -z "$old" ] || { echo "outdated in the image: $old" >&2; exit 1; }

inroot() { chroot "$new" /usr/bin/env -i PATH=/usr/bin LANG=C.UTF-8 "$@"; }
cp -a "$here/overlay/." "$new/"
# Sound topology and socinfo from the SM-X910 release (tools/fetch-ultra-files.sh).
if [ -d "$here/../work/ultra-files" ]; then cp -r --no-preserve=ownership "$here/../work/ultra-files/." "$new/"
else echo "WARNING: no work/ultra-files: the image will have no sound (tools/fetch-ultra-files.sh)" >&2; fi
cp /etc/pacman.d/mirrorlist "$new/etc/pacman.d/mirrorlist"
# Our packages replace these; -Syu must not pull Arch's builds or kernel.
sed -i 's/^#\?IgnorePkg.*/IgnorePkg = linux-aarch64 linux-aarch64-rc/' "$new/etc/pacman.conf"
sed -i "s|^#\\?NoExtract.*|NoExtract = $noextract|" "$new/etc/pacman.conf"
grep -q '^NoExtract = .*usr/bin/tuned-gui ' "$new/etc/pacman.conf"
# The tablet's kernel has Landlock (linux-gts9p 7.4.0-15 on), so pacman's
# download sandbox is whole: unprivileged user, file system and syscall filter.
sed -i '/^DisableSandbox\(Filesystem\)\?$/d' "$new/etc/pacman.conf"
rm -rf "$new/etc/pacman.d/gnupg" # per-machine secret: x810-pacman-init makes it
echo 'LABEL=ARCH_X810 / ext4 defaults 0 1' > "$new/etc/fstab"
echo x810 > "$new/etc/hostname"; ln -sf /usr/share/zoneinfo/Europe/Berlin "$new/etc/localtime"
sed -i 's/^#\(en_US.UTF-8 UTF-8\|de_DE.UTF-8 UTF-8\)/\1/' "$new/etc/locale.gen"; inroot locale-gen >/dev/null
echo LANG=en_US.UTF-8 > "$new/etc/locale.conf"; echo KEYMAP=de > "$new/etc/vconsole.conf"
# firstboot would wait forever on a console nobody can see (no keyboard).
ln -sf /dev/null "$new/etc/systemd/system/systemd-firstboot.service"
inroot systemctl enable NetworkManager.service bluetooth.service plasmalogin.service tuned.service tuned-ppd.service systemd-timesyncd.service x810-pacman-init.service \
  sshd.service systemd-networkd.service x810-usb-net.service
# The root file system is mounted without "discard": freed blocks are told
# to the flash storage once a week instead.
inroot systemctl enable fstrim.timer
# networkd only has the USB gadget: never wait for it at boot.
inroot systemctl disable systemd-networkd-wait-online.service 2>/dev/null || :
echo uninitialized > "$new/etc/machine-id"
inroot passwd -l root >/dev/null
rm -rf "$new"/var/cache/pacman/pkg/* "$new"/etc/ssh/ssh_host_*

"$here/check-rootfs.sh" "$new"
cleanup; trap - EXIT
[ -z "$out" ] || { tar --xattrs --acls --numeric-owner --one-file-system -C "$new" -cf - . | zstd -T0 -10 -f -o "$out"; sha256sum "$out"; }
