#!/bin/bash
# SPDX-License-Identifier: MIT
# Run merge-update-binary in a small virtual machine, on an empty disk of the
# tablet's size with 4096-byte sectors and the tablet's own partition table.
#
#   test-merge.sh TOOLS_ROOT GPT_FIRST GPT_LAST
#
# TOOLS_ROOT: a directory with Arch's busybox, gptfdisk, f2fs-tools and
# qemu-system-x86 (pacman -r).  GPT_FIRST/GPT_LAST: the first and last 256 KiB
# of sda from tools/backup-partitions.sh, taken before the split.  Uses the
# host's kernel.  TWRP's own shell and sgdisk are NOT tested by this.
set -euo pipefail
root=$(realpath "${1:?TOOLS_ROOT}"); first=$(realpath "${2:?GPT_FIRST}"); last=$(realpath "${3:?GPT_LAST}")
here=$(cd "$(dirname "$0")" && pwd); kver=$(uname -r)
w=$(mktemp -d); trap 'rm -rf "$w"' EXIT
mkdir -p "$w"/in/{bin,lib64,proc,sys,dev,tmp,t,mnt}
cp "$root/usr/bin/busybox" "$w/in/bin/"
libs() { readelf -d "$1" | sed -n 's/.*(NEEDED).*\[\(.*\)\]/\1/p'; }
add() { local n; for n in $(libs "$1"); do [ -e "$w/in/lib64/$n" ] && continue
  cp -L "$root/usr/lib/$n" "$w/in/lib64/$n"; add "$root/usr/lib/$n"; done; }
for b in sgdisk mkfs.f2fs mke2fs; do cp -L "$root/usr/bin/$b" "$w/in/bin/"; add "$root/usr/bin/$b"; done
cp -L "$root/usr/lib/ld-linux-x86-64.so.2" "$w/in/lib64/"
for m in $(modprobe -S "$kver" --show-depends ext4 | sed -n 's/^insmod //p'); do
  n=$(printf %02d $((${i:-0} + 1))); i=$((10#$n)); mkdir -p "$w/in/mod"
  case $m in *.zst) zstd -dqc "$m" ;; *) cat "$m" ;; esac > "$w/in/mod/$n.ko"; done
cp "$here/merge-update-binary" "$w/in/t/update-binary"; cp "$first" "$w/in/t/first"; cp "$last" "$w/in/t/last"
cat > "$w/in/bin/getprop" <<'G'
#!/bin/busybox sh
case $1 in ro.product.device) echo gts9pwifi ;; ro.boot.em.model) cat /tmp/model ;; esac
G
cat > "$w/in/init" <<'INIT'
#!/bin/busybox sh
/bin/busybox mkdir /bb; /bin/busybox --install -s /bb
export PATH=/bin:/bb LD_LIBRARY_PATH=/lib64
mount -t proc p /proc; mount -t sysfs s /sys; mount -t devtmpfs d /dev; mount -t tmpfs t /tmp
for k in /mod/*.ko; do [ -e "$k" ] && insmod "$k"; done
echo SM-X810 > /tmp/model
D=/dev/vda; mkdir -p /dev/block/by-name; ln -s $D /dev/block/sda
ln -s ${D}34 /dev/block/by-name/userdata; ln -s ${D}35 /dev/block/by-name/linuxroot
bad=0; ok() { echo "PASS $1"; }; no() { echo "FAIL $1"; bad=1; }
check() { n=$1; shift; if "$@"; then ok "$n"; else no "$n"; cat /tmp/out; fi; }
run() { sh /t/update-binary x 1 "${1:-/tmp/m.zip}" > /tmp/out 2>&1; }
says() { grep -q "$1" /tmp/out; }
table() { sgdisk --print $D | tail -n +2; sgdisk -i 34 $D; sgdisk -i 35 $D; }
same() { table > /tmp/now; cmp -s /tmp/before /tmp/now; }
fails() { table > /tmp/before; run "$3"; r=$?; check "$1" test $r = 1; check "$1: says why" says "$2"; check "$1: table unchanged" same; }
split() { sgdisk --delete=34 --new=34:3568128:32921599 --typecode=34:1B81E7E6-F50D-419B-A739-2AEEF8DA3335 --partition-guid=34:1B81E7E6-F50D-419B-A739-2AEEF8DA3335 --change-name=34:userdata --new=35:32921600:62275574 --typecode=35:0FC63DAF-8483-4772-8E79-3D69D8477DE4 --change-name=35:linuxroot $D >/dev/null; blockdev --rereadpt $D; sleep 1; }

dd if=/t/first of=$D bs=4096 conv=notrunc 2>/dev/null
dd if=/t/last of=$D bs=4096 seek=$((62275584 - 64)) conv=notrunc 2>/dev/null
blockdev --rereadpt $D; sleep 1
check "the tablet's table is readable" sh -c "sgdisk -i 34 $D | grep -q 'First sector: 3568128 '"
fails "never split" "never split"
split
echo SM-X910 > /tmp/model; fails "another tablet" "expected SM-X810"; echo SM-X810 > /tmp/model
fails "ZIP on userdata" "lies on userdata" /sdcard/m.zip
sgdisk --change-name=34:other $D >/dev/null; fails "unknown entry 34" "entry 34 is not"; sgdisk --change-name=34:userdata $D >/dev/null
sgdisk --disk-guid=11111111-1111-1111-1111-111111111111 $D >/dev/null; fails "another disk" "not the internal"; sgdisk --disk-guid=98101B32-BBE2-4BF2-A06E-2BB33D000C20 $D >/dev/null
blockdev --rereadpt $D; sleep 1
/bin/mke2fs -q -t ext4 ${D}35 64M && mount -t ext4 ${D}35 /mnt && ok "old Linux mounted" || no "mount"
(cd /mnt && exec sleep 100) & sleep 1
fails "linuxroot in use" "cannot unmount"
kill $!; sleep 1
sgdisk --print $D | awk '$1 ~ /^[0-9]+$/ && $1 != 34 && $1 != 35' > /tmp/o1; for n in $(seq 1 33); do sgdisk -i $n $D; done > /tmp/g1
u=$(sgdisk -i 35 $D | grep unique)
run; r=$?; cat /tmp/out | grep -v '^ui_print$' | sed 's/^ui_print /   | /'
check "merge succeeds" test $r = 0
check "it says done" says "Done. Do not start"
check "it unmounted the old Linux" sh -c '! grep -q " /mnt " /proc/mounts'
check "userdata is 256 MiB" test "$(blockdev --getsize64 ${D}34)" = 268435456
check "linuxroot has the rest" test "$(blockdev --getsize64 ${D}35)" = $(( (62275574 - 3633664 + 1) * 4096 ))
check "linuxroot keeps its GUID" test "$(sgdisk -i 35 $D | grep unique)" = "$u"
sgdisk --print $D | awk '$1 ~ /^[0-9]+$/ && $1 != 34 && $1 != 35' > /tmp/o2; for n in $(seq 1 33); do sgdisk -i $n $D; done > /tmp/g2
check "the 33 others are the same" sh -c 'cmp /tmp/o1 /tmp/o2 && cmp /tmp/g1 /tmp/g2'
check "table verifies" sh -c "sgdisk --verify $D | grep -q '^No problems'"
check "linuxroot starts empty" sh -c "[ \$(dd if=${D}35 bs=1M count=16 2>/dev/null | tr -d '\\000' | wc -c) = 0 ]"
check "userdata is f2fs" sh -c "[ \$(dd if=${D}34 bs=1 skip=1024 count=4 2>/dev/null | od -An -tx1 | tr -d ' \n') = 1020f5f2 ]"
echo KEEP | dd of=${D}35 bs=1M seek=5 conv=notrunc 2>/dev/null
table > /tmp/before; run; r=$?
check "a second run changes nothing" test $r = 0; check "and says so" says "Already done"; check "table the same" same
check "and leaves the installation" test "$(dd if=${D}35 bs=1M skip=5 count=1 2>/dev/null | head -c4)" = KEEP
sgdisk --load-backup=/tmp/gpt-sda-before-merge.bin $D >/dev/null
check "the saved table restores the split" sh -c "sgdisk -i 35 $D | grep -q 'First sector: 32921600 '"
[ $bad = 0 ] && echo "ALL PASSED" || echo "SOME FAILED"
poweroff -f
INIT
chmod +x "$w/in/init" "$w/in/bin/getprop"
(cd "$w/in" && find . | cpio -o -H newc --quiet) > "$w/initrd"
truncate -s $((62275584 * 4096)) "$w/disk"
kvm=; [ -w /dev/kvm ] && kvm="-enable-kvm -cpu host"
LD_LIBRARY_PATH=$root/usr/lib timeout 120 "$root/usr/bin/qemu-system-x86_64" -L "$root/usr/share/qemu" $kvm \
  -m 1024 -nographic -no-reboot -nic none -kernel "/usr/lib/modules/$kver/vmlinuz" -initrd "$w/initrd" \
  -append "console=ttyS0 quiet panic=-1" \
  -drive "file=$w/disk,format=raw,if=none,id=d,cache=unsafe,discard=unmap" \
  -device virtio-blk-pci,drive=d,logical_block_size=4096,physical_block_size=4096 < /dev/null | tee "$w/log" | tr -d '\r'
grep -q "ALL PASSED" "$w/log"
