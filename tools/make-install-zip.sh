#!/bin/bash
# SPDX-License-Identifier: MIT
# Turn the built root filesystem (work/new) into this tablet's two TWRP ZIPs:
# the storage split and the installation.  Adds the owner's account, makes the
# ext4 image, and packs it with the boot set and upstream's installers
# (configs/twrp/gts9p).  No sudo.  The result is personal (account, password
# hash, SSH key): it goes to device/install/, never into git.
#
#   [ANDROID_PERCENT=50] make-install-zip.sh USER [SSH_PUBLIC_KEY_FILE]
#
# The initial password is random and written to device/install/CREDENTIALS.txt.
#
# RELEASE=1: for the installation that stays.  Asks for the password and stores
# only its hash in the image, no automatic login, SSH with keys only (and off
# without SSH_PUBLIC_KEY_FILE), and the ZIP that gives Linux all of the storage
# (tools/make-merge-zip.py) instead of the split.
set -euo pipefail
user=${1:?USER}; key=${2:-}
repo=$(cd "$(dirname "$0")/.." && pwd); out=$repo/device/install
up=$repo/work/upstream/fedora-galaxy-tab-s9-plus
[ -x "$repo/work/new/usr/lib/systemd/systemd" ] || { echo "build the rootfs first (docs/BUILDING.md)" >&2; exit 1; }
mkdir -p "$out" "$repo/work/out/bundle"

release=${RELEASE:-0}
if [ "$release" = 1 ]; then
  read -rsp "Password for $user on the tablet: " p1; echo; read -rsp "Again: " p2; echo
  [ -n "$p1" ] && [ "$p1" = "$p2" ] || { echo "empty or not the same" >&2; exit 1; }
  hash=$(openssl passwd -6 -stdin <<< "$p1"); unset p1 p2
elif [ ! -s "$out/CREDENTIALS.txt" ]; then
  (umask 077; printf 'user: %s\npassword: %s\n' "$user" "$(openssl rand -base64 12)" > "$out/CREDENTIALS.txt")
fi
[ "$release" = 1 ] || hash=$(sed -n 's/^password: //p' "$out/CREDENTIALS.txt" | openssl passwd -6 -stdin)
pub=; [ -z "$key" ] || pub=$(cat "$key")

"$repo/tools/rootless-builder.sh" bash -s "$user" "$hash" "$pub" "$release" <<'EOF'
set -euo pipefail
user=$1; hash=$2; pub=$3; release=$4; new=/new
inroot() { chroot "$new" /usr/bin/env -i PATH=/usr/bin LANG=C.UTF-8 "$@"; }
# Groups: the ones upstream's services expect of the desktop user, where they exist.
groups=wheel; for g in video audio input render plugdev; do
  grep -q "^$g:" "$new/etc/group" && groups=$groups,$g; done
inroot id "$user" >/dev/null 2>&1 || inroot useradd -m -G "$groups" -s /usr/bin/bash "$user" || :
inroot id "$user" >/dev/null
inroot usermod -p "$hash" "$user"
# useradd under qemu does not copy all of /etc/skel ("Bad file descriptor").
cp -an "$new/etc/skel/." "$new/home/$user/"
install -Dm440 /dev/stdin "$new/etc/sudoers.d/10-wheel" <<< '%wheel ALL=(ALL:ALL) ALL'
if [ -n "$pub" ]; then
  install -d -m700 "$new/home/$user/.ssh"
  printf '%s\n' "$pub" > "$new/home/$user/.ssh/authorized_keys"; chmod 600 "$new/home/$user/.ssh/authorized_keys"
fi
inroot chown -R "$user:$user" "/home/$user"
auto=$new/etc/plasmalogin.conf.d/20-x810-autologin.conf
keys=$new/etc/ssh/sshd_config.d/10-x810-keys-only.conf
if [ "$release" = 1 ]; then
  # /new may have been used for a test image before.
  rm -f "$auto"
  printf 'PasswordAuthentication no\nKbdInteractiveAuthentication no\nPermitRootLogin no\n' |
    install -Dm644 /dev/stdin "$keys"
  if [ -z "$pub" ]; then rm -f "$new/home/$user/.ssh/authorized_keys"; inroot systemctl disable sshd.service
  else inroot systemctl enable sshd.service; fi
else
rm -f "$keys"
# No keyboard at first boot: log the owner in; the lock screen still asks.
install -Dm644 /dev/stdin "$new/etc/plasmalogin.conf.d/20-x810-autologin.conf" <<CONF
[Autologin]
User=$user
Session=plasma
CONF
fi
rm -f "$new"/etc/ssh/ssh_host_* "$new/etc/machine-id"; echo uninitialized > "$new/etc/machine-id"
# The battery's records of the installation before, if the owner copied them
# to device/battery/ (/var/lib/gts9p-battery/age.json and results.json): the
# count of cycles would otherwise start again at Android's last figure.
for f in age.json results.json; do
  rm -f "$new/var/lib/gts9p-battery/$f"
  [ ! -s "/x810/device/battery/$f" ] || install -Dm644 "/x810/device/battery/$f" "$new/var/lib/gts9p-battery/$f"
done
# What a first start reads from `super`, if that is swap now
# (gts9p-super-keep make; the copy lies in device/super-kept, private).
rm -rf "$new/var/lib/gts9p-super"
if [ -d /x810/device/super-kept ]; then
  (cd /x810/device/super-kept && sha256sum --quiet -c SHA256SUMS)
  cp -r /x810/device/super-kept "$new/var/lib/gts9p-super"
  chown -R 0:0 "$new/var/lib/gts9p-super"; chmod 700 "$new/var/lib/gts9p-super"
fi
cp "$new"/usr/lib/modules/*/android/{boot,init_boot,vendor_boot,dtbo,vbmeta}.img /out/bundle/
chmod 644 /out/bundle/*.img
EOF

# The image, with the laptop's own mke2fs (the emulated one takes minutes) in
# the builder's user namespace, where the tree's owners are the real ones.
# Size: used space plus room for the installer's saved boot sets (0.5 GiB) and
# first boot; the tablet grows it to the partition.  Whole MiB, as the
# installer requires.  No orphan_file: TWRP's 5.15 kernel has to mount it.
unshare --user --map-root-user --map-auto bash -euc '
  new=$1/work/new; img=$1/work/out/rootfs.img
  used=$(du -sxm "$new" | cut -f1); size=$((used * 115 / 100 + 1536))
  rm -f "$img"
  mke2fs -q -t ext4 -L ARCH_X810 -O ^orphan_file,^metadata_csum_seed -m 1 -d "$new" "$img" "${size}M"
  e2fsck -fn "$img" >/dev/null
  chmod 644 "$img"
  echo "rootfs.img: $size MiB ($used MiB used)"
  # TWRP unpacks the image with Android'"'"'s ziptool, which holds all of it in
  # memory; the recovery has about 9400 MiB free (seen 2026-12-28).
  [ "$size" -le 8800 ] || { echo "the image is too large for TWRP to unpack" >&2; exit 1; }' _ "$repo"

# Upstream's installer, saying "Linux" where it says "Ubuntu" on the screen,
# and with this image's label for the root file system.
installer=$repo/work/out/x810-update-binary
sed -E -e '/(ui_print|abort) "/{s/an Ubuntu/a Linux/g;s/Ubuntu/Linux/g}' \
  -e 's/^ROOTFS_LABEL=UBTS9U_UFS$/ROOTFS_LABEL=ARCH_X810/' \
  "$up/configs/twrp/gts9p/ubuntu-update-binary" > "$installer"
grep -qx 'ROOTFS_LABEL=ARCH_X810' "$installer" || { echo "the installer has no ROOTFS_LABEL line" >&2; exit 1; }
! grep -v '^[[:space:]]*#' "$installer" | grep -q Ubuntu || { echo "the installer still prints Ubuntu" >&2; exit 1; }
sh -n "$installer"

# Upstream's packer, with deflate level 1 instead of 6: the image is 8 GB.
python3 -c '
import runpy, sys, zipfile
init = zipfile.ZipInfo.__init__
def fast(self, *a, **k):
    init(self, *a, **k); self._compresslevel = 1
zipfile.ZipInfo.__init__ = fast
sys.argv = sys.argv[1:]
runpy.run_path(sys.argv[0], run_name="__main__")
' "$up/scripts/make-twrp-zip.py" "$repo/work/out/bundle" "$out/arch-kde-sm-x810.zip" \
  --project "$up" --update-binary "$installer" \
  --rootfs "$repo/work/out/rootfs.img" --label "Arch Linux ARM + KDE Plasma for SM-X810"

if [ "$release" = 1 ]; then
  python3 "$repo/tools/make-merge-zip.py" "$out/all-storage-for-linux-sm-x810.zip"
  (cd "$out" && sha256sum arch-kde-sm-x810.zip all-storage-for-linux-sm-x810.zip | tee SHA256SUMS)
  echo "Install with: adb shell twrp sideload; adb sideload arch-kde-sm-x810.zip (not from /tmp: docs/REMOVE-ANDROID.md)"
  exit 0
fi

# The storage split: GPT entries 34 and 35 of sda; formats userdata and metadata.
pct=${ANDROID_PERCENT:-50}
python3 "$up/scripts/make-repartition-zip.py" "$out/split-ufs-sm-x810-android$pct.zip" \
  --project "$up" --update-binary "$up/configs/twrp/gts9p/repartition-update-binary" --android-percent "$pct"
(cd "$out" && sha256sum arch-kde-sm-x810.zip split-ufs-sm-x810-android"$pct".zip | tee SHA256SUMS)
