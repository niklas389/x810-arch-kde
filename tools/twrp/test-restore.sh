#!/bin/bash
# SPDX-License-Identifier: MIT
# restore-boot-set.sh against a stand-in for adb and partitions in files:
# what it compares, what it writes, what it refuses, and that a failed write
# is undone.  No tablet, no root.  The recovery's own dd, blockdev and
# sha256sum are NOT tested by this.
#   test-restore.sh
set -u
here=$(cd "$(dirname "$0")" && pwd)
t=$(mktemp -d); trap 'rm -rf "$t"' EXIT
bad=0
mkdir -p "$t/by-name" "$t/bin" "$t/pkg/usr/lib/modules/9.9.9-test/android" "$t/tmp"

# A package with four images of the partitions' sizes.
a=$t/pkg/usr/lib/modules/9.9.9-test/android
for p in boot init_boot vendor_boot dtbo; do
	head -c 65536 /dev/urandom > "$a/$p.img"
done
head -c 4096 /dev/urandom > "$a/vbmeta.img"
(cd "$a" && sha256sum ./*.img > SHA256SUMS)
tar -C "$t/pkg" -cf - usr | zstd -q > "$t/good.pkg.tar.zst"

# The stand-in: the shell's commands run here, /tmp is a directory of ours.
cat > "$t/bin/adb" <<FAKE
#!/bin/bash
t=$t
FAKE
cat >> "$t/bin/adb" <<'FAKE'
PATH=$t/bin:$PATH
run() {
	local c=${1//\/tmp\/restore-/$t/tmp/restore-} spoil=
	if [ -e "$t/fail-write" ]; then
		# a write that leaves something else in the partition, once
		case "$c" in *"of=$t/by-name/$(cat "$t/fail-write") "*)
			spoil=$t/by-name/$(cat "$t/fail-write")
			rm -f "$t/fail-write" ;;
		esac
	fi
	bash -c "$c"
	[ -z "$spoil" ] || echo spoiled | dd of="$spoil" conv=notrunc 2>/dev/null
}
case "$1" in
	get-state) cat "$t/state" ;;
	shell|exec-out) run "$2" ;;
	push) cp "$2" "${3//\/tmp\/restore-/$t/tmp/restore-}" ;;
	*) exit 1 ;;
esac
FAKE
cat > "$t/bin/getprop" <<FAKE
#!/bin/bash
case "\$1" in
	ro.product.device) cat $t/device ;;
	ro.boot.em.model) cat $t/model ;;
	ro.bootloader) echo X810TEST ;;
esac
FAKE
cat > "$t/bin/blockdev" <<'FAKE'
#!/bin/bash
[ "$1" = --getsize64 ] && stat -c %s "$2"
FAKE
chmod 755 "$t/bin/"*
echo recovery > "$t/state"; echo gts9pwifi > "$t/device"; echo SM-X810 > "$t/model"
reset_parts() { for p in boot init_boot vendor_boot dtbo; do cp "$a/$p.img" "$t/by-name/$p"; done; }
tool() { ADB=$t/bin/adb RESTORE_BY_NAME=$t/by-name "$here/restore-boot-set.sh" "$@"; }
#   run INPUT ARGUMENT... -> $out $rc
run() { local in=$1; shift; out=$(printf '%s\n' "$in" | tool "$@" 2>&1); rc=$?; }
want() {
	local what=$1 status=$2 text; shift 2
	[ "$rc" = "$status" ] || { echo "FAIL $what: status $rc, expected $status: $out" >&2; bad=1; }
	for text in "$@"; do
		case "$out" in *"$text"*) ;; *) echo "FAIL $what: no '$text' in: $out" >&2; bad=1 ;; esac
	done
}
same() { cmp -s "$1" "$2" || { echo "FAIL $3: $1 and $2 differ" >&2; bad=1; }; }
differs() { ! cmp -s "$1" "$2" || { echo "FAIL $3: $1 and $2 are the same" >&2; bad=1; }; }

reset_parts
run "" compare "$t/good.pkg.tar.zst";  want "compare, all the same" 0 "Nothing to restore" "init_boot: the partition holds"
run "" write "$t/good.pkg.tar.zst" "$t/save0"; want "write, nothing to do" 0 "Nothing to restore"
[ ! -e "$t/save0" ] || { echo "FAIL write, nothing to do: a save directory" >&2; bad=1; }

# Two partitions hold something else.
head -c 65536 /dev/urandom > "$t/by-name/init_boot"; cp "$t/by-name/init_boot" "$t/old-init_boot"
head -c 65536 /dev/urandom > "$t/by-name/vendor_boot"
run "" compare "$t/good.pkg.tar.zst";  want "compare" 0 "init_boot: DIFFERS" "vendor_boot: DIFFERS" "To restore: init_boot vendor_boot" "boot: the partition holds"
same "$t/by-name/init_boot" "$t/old-init_boot" "compare writes nothing"
run "yes" write "$t/good.pkg.tar.zst" "$t/save1"; want "write, another answer" 1 "nothing written"
run "" write "$t/good.pkg.tar.zst" "$t/save1";    want "write, no answer" 1 "nothing written"
same "$t/by-name/init_boot" "$t/old-init_boot" "declined write"
[ ! -e "$t/save1" ] || { echo "FAIL declined write: a save directory" >&2; bad=1; }
run "init_boot vendor_boot" write "$t/good.pkg.tar.zst" "$t/save1"
want "write" 0 "init_boot: written and read back" "vendor_boot: written and read back" "saved first"
same "$t/by-name/init_boot" "$a/init_boot.img" "write"
same "$t/by-name/vendor_boot" "$a/vendor_boot.img" "write"
same "$t/save1/init_boot.img" "$t/old-init_boot" "the copy made first"
[ -z "$(ls "$t/tmp")" ] || { echo "FAIL write: files left in the recovery's /tmp" >&2; bad=1; }

# A write that goes wrong is undone.
head -c 65536 /dev/urandom > "$t/by-name/boot"; cp "$t/by-name/boot" "$t/old-boot"
echo boot > "$t/fail-write"
run "boot" write "$t/good.pkg.tar.zst" "$t/save2"; want "failed write" 1 "THE WRITE FAILED; what it held before is back"
same "$t/by-name/boot" "$t/old-boot" "failed write"

# The rehearsal: one partition although it is the same.
reset_parts
run "dtbo" rewrite "$t/good.pkg.tar.zst" dtbo "$t/save3"; want "rewrite" 0 "dtbo: written and read back"
same "$t/by-name/dtbo" "$a/dtbo.img" "rewrite"
run "vbmeta" rewrite "$t/good.pkg.tar.zst" vbmeta "$t/save4"; want "rewrite of another partition" 1 "vbmeta is not one of"
run "abl" rewrite "$t/good.pkg.tar.zst" abl "$t/save4";       want "rewrite of abl" 1 "abl is not one of"

# What it refuses before it looks at a partition.
echo device > "$t/state"
run "" compare "$t/good.pkg.tar.zst"; want "not in recovery" 1 "not in recovery"
echo recovery > "$t/state"; echo gts9 > "$t/device"
run "" compare "$t/good.pkg.tar.zst"; want "another tablet" 1 "not a gts9p"
echo gts9p > "$t/device"; echo SM-X816B > "$t/model"
run "" compare "$t/good.pkg.tar.zst"; want "another model" 1 "expected SM-X810"
echo SM-X810 > "$t/model"
head -c 32768 /dev/urandom > "$t/by-name/dtbo"
run "" compare "$t/good.pkg.tar.zst"; want "a partition of another size" 1 "dtbo: the partition has 32768 bytes"
reset_parts
echo x >> "$a/boot.img"; tar -C "$t/pkg" -cf - usr | zstd -q > "$t/bad.pkg.tar.zst"
run "" compare "$t/bad.pkg.tar.zst";  want "a package with a changed image" 1 "do not match its SHA256SUMS"
run "" compare "$t/none";             want "no package" 1 "no package"
run "" frobnicate x;                  want "usage" 2 "restore-boot-set.sh compare"

[ $bad = 0 ] && echo "test-restore: restore-boot-set compares, writes, undoes and refuses as described"
exit $bad
