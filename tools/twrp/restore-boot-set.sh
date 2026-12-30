#!/bin/bash
# SPDX-License-Identifier: MIT
# The way back when the tablet does not start any more: put the boot set of a
# kernel package that is known to start back from the laptop, with the tablet
# in recovery (TWRP: hold Volume Up + Power) and connected by USB.
#
#   restore-boot-set.sh compare PACKAGE   nothing is written: which partitions
#                                         differ from the package's images
#   restore-boot-set.sh write PACKAGE [SAVE_DIR]
#                                         write those that differ
#   restore-boot-set.sh rewrite PACKAGE PARTITION [SAVE_DIR]
#                                         write one although it is the same
#                                         (to rehearse the write)
#
# PACKAGE is a linux-gts9p-*.pkg.tar.zst.  Only boot, init_boot, vendor_boot
# and dtbo are ever looked at or written, and each only if its image has the
# partition's size and the package's own checksum.  Before the first write
# what the partitions hold is copied to SAVE_DIR on the laptop (default: a new
# directory under device/boot-restore, which git ignores) and compared; after
# each write the partition is read back, and if it differs the copy is put
# back.  The root file system is not touched: with an encrypted root this
# needs no passphrase.
#
# ADB names another adb (tests); RESTORE_BY_NAME another directory of
# partitions (tests).
set -euo pipefail

adb=${ADB:-adb}
bb=${RESTORE_BY_NAME:-/dev/block/by-name}
set_of='boot init_boot vendor_boot dtbo'
here=$(cd "$(dirname "$0")" && pwd)

die() { echo "restore-boot-set: $*" >&2; exit 1; }
usage() { sed -n '/^#   restore-boot-set/,/^#$/p' "$0" | sed 's/^# \{0,3\}//' >&2; exit 2; }
sh_() { "$adb" shell "$1" </dev/null | tr -d '\r'; }

mode=${1:-}; pkg=${2:-}
case "$mode" in
	compare|write) [ $# -ge 2 ] || usage; save=${3:-} ;;
	rewrite) [ $# -ge 3 ] || usage; one=$3; save=${4:-}
		case " $set_of " in *" $one "*) ;; *) die "$one is not one of: $set_of" ;; esac ;;
	*) usage ;;
esac
[ -f "$pkg" ] || die "no package $pkg"

w=$(mktemp -d); trap 'rm -rf "$w"' EXIT

# ---- the package's images ----
tar -xf "$pkg" -C "$w" --wildcards 'usr/lib/modules/*/android/*' 2>/dev/null ||
	die "$pkg has no boot set (usr/lib/modules/*/android)"
img=$(echo "$w"/usr/lib/modules/*/android)
[ -d "$img" ] || die "$pkg has more than one boot set, or none"
for p in $set_of; do
	grep -q "[ */]$p\.img\$" "$img/SHA256SUMS" || die "the package's SHA256SUMS lacks $p.img"
done
(cd "$img" && sha256sum -c --quiet SHA256SUMS) || die "the package's images do not match its SHA256SUMS"
echo "package: $(basename "$pkg"), kernel $(basename "$(dirname "$img")")"

# ---- this tablet, in recovery ----
state=$("$adb" get-state 2>/dev/null </dev/null | tr -d '\r') || state=
[ "$state" = recovery ] ||
	die "the tablet is not in recovery (adb says '${state:-nothing}'): hold Volume Up + Power, connect USB"
case "$(sh_ 'getprop ro.product.device')" in
	gts9p|gts9pwifi) ;;
	*) die "this is not a gts9p" ;;
esac
model=$(sh_ 'getprop ro.boot.em.model')
case "$model" in
	SM-X810) ;;
	'') case "$(sh_ 'getprop ro.bootloader')" in X810*) ;; *) die "cannot tell that this is an SM-X810" ;; esac ;;
	*) die "expected SM-X810; got '$model'" ;;
esac
for tool in dd blockdev sha256sum sync; do
	[ "$(sh_ "command -v $tool >/dev/null 2>&1 && echo yes")" = yes ] || die "this recovery has no $tool"
done

sum_file() { sha256sum "$1" | cut -d' ' -f1; }
sum_part() { sh_ "sha256sum $bb/$1" | cut -d' ' -f1; }

# ---- compare ----
differ=
for p in $set_of; do
	size=$(stat -c %s "$img/$p.img")
	psize=$(sh_ "blockdev --getsize64 $bb/$p")
	[ "$psize" = "$size" ] || die "$p: the partition has ${psize:-no} bytes, the image $size"
	want=$(sum_file "$img/$p.img"); have=$(sum_part "$p")
	[ ${#have} = 64 ] || die "$p: the partition could not be read"
	if [ "$have" = "$want" ]; then
		echo "$p: the partition holds the package's image"
	else
		echo "$p: DIFFERS"
		differ="$differ $p"
	fi
done
case "$mode" in
	compare)
		[ -z "$differ" ] && echo "Nothing to restore." || echo "To restore:$differ"
		exit 0 ;;
	rewrite) todo=" $one" ;;
	write)
		[ -n "$differ" ] || { echo "Nothing to restore."; exit 0; }
		todo=$differ ;;
esac

# ---- the yes of whoever sits at the laptop ----
echo
echo "About to write on the tablet:$todo"
printf 'Type the names as shown to go on (%s): ' "${todo# }"
IFS= read -r typed || typed=
[ "$typed" = "${todo# }" ] || die "nothing written"

# ---- what the partitions hold now, onto the laptop ----
[ -n "$save" ] || save=$here/../../device/boot-restore/$(date +%Y-%m-%d-%H%M%S)
mkdir -p "$save"
for p in $todo; do
	[ ! -e "$save/$p.img" ] || die "$save/$p.img exists already"
	"$adb" exec-out "dd if=$bb/$p bs=1048576 2>/dev/null" </dev/null > "$save/$p.img"
	[ "$(sum_file "$save/$p.img")" = "$(sum_part "$p")" ] || die "$p: the copy on the laptop differs; nothing written"
done
echo "saved first: $(cd "$save" && pwd)"

# ---- write, read back ----
#   put FILE PARTITION
put() {
	"$adb" push "$1" "/tmp/restore-$2.img" </dev/null >/dev/null 2>&1 || return 1
	sh_ "dd if=/tmp/restore-$2.img of=$bb/$2 bs=1048576 conv=fsync 2>/dev/null; sync; rm -f /tmp/restore-$2.img" >/dev/null
	[ "$(sum_part "$2")" = "$(sum_file "$1")" ]
}
bad=0
for p in $todo; do
	if put "$img/$p.img" "$p"; then
		echo "$p: written and read back"
	else
		bad=1
		if put "$save/$p.img" "$p"; then
			echo "$p: THE WRITE FAILED; what it held before is back" >&2
		else
			echo "$p: THE WRITE FAILED AND SO DID PUTTING THE COPY BACK ($save/$p.img)." >&2
			echo "Do not restart the tablet; write that file to $p again." >&2
		fi
		break
	fi
done
[ $bad = 0 ] || exit 1
echo "Done. Start the system from recovery's menu (Reboot -> System)."
