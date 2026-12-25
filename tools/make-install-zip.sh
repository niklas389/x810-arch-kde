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
set -euo pipefail
user=${1:?USER}; key=${2:-}
repo=$(cd "$(dirname "$0")/.." && pwd); out=$repo/device/install
up=$repo/work/upstream/fedora-galaxy-tab-s9-plus
[ -x "$repo/work/new/usr/lib/systemd/systemd" ] || { echo "build the rootfs first (docs/BUILDING.md)" >&2; exit 1; }
mkdir -p "$out" "$repo/work/out/bundle"

if [ ! -s "$out/CREDENTIALS.txt" ]; then
  (umask 077; printf 'user: %s\npassword: %s\n' "$user" "$(openssl rand -base64 12)" > "$out/CREDENTIALS.txt")
fi
hash=$(sed -n 's/^password: //p' "$out/CREDENTIALS.txt" | openssl passwd -6 -stdin)
pub=; [ -z "$key" ] || pub=$(cat "$key")

"$repo/tools/rootless-builder.sh" bash -s "$user" "$hash" "$pub" <<'EOF'
set -euo pipefail
user=$1; hash=$2; pub=$3; new=/new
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
# No keyboard at first boot: log the owner in; the lock screen still asks.
install -Dm644 /dev/stdin "$new/etc/plasmalogin.conf.d/20-x810-autologin.conf" <<CONF
[Autologin]
User=$user
Session=plasma
CONF
rm -f "$new"/etc/ssh/ssh_host_* "$new/etc/machine-id"; echo uninitialized > "$new/etc/machine-id"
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
  mke2fs -q -t ext4 -L UBTS9U_UFS -O ^orphan_file,^metadata_csum_seed -m 1 -d "$new" "$img" "${size}M"
  e2fsck -fn "$img" >/dev/null
  chmod 644 "$img"
  echo "rootfs.img: $size MiB ($used MiB used)"' _ "$repo"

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
  --project "$up" --update-binary "$up/configs/twrp/gts9p/ubuntu-update-binary" \
  --rootfs "$repo/work/out/rootfs.img" --label "Arch Linux ARM + KDE Plasma for SM-X810"

# The storage split: GPT entries 34 and 35 of sda; formats userdata and metadata.
pct=${ANDROID_PERCENT:-50}
python3 "$up/scripts/make-repartition-zip.py" "$out/split-ufs-sm-x810-android$pct.zip" \
  --project "$up" --update-binary "$up/configs/twrp/gts9p/repartition-update-binary" --android-percent "$pct"
(cd "$out" && sha256sum arch-kde-sm-x810.zip split-ufs-sm-x810-android"$pct".zip | tee SHA256SUMS)
