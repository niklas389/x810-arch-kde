#!/bin/bash
# SPDX-License-Identifier: MIT
# The repository's checks that need no tablet, no root and no firmware; the
# same here and on GitHub (.github/workflows/checks.yml).
#
#   tools/check.sh [PART...]       without a part: all of them
#   tools/check.sh needs PART      the Arch packages a part needs
#
#   static      every script parses, recipes and patches are complete, nothing
#               private is tracked (tools/check-tree.py)
#   packages    the packages' own tests
#   guards      what may be sent to the secure element: the driver as
#               gts9p-fingerprint patches it, its checks and protocol tests,
#               and the checks of the two probes in tools/.  Nothing is sent.
#   companion   Galaxy Companion's tests, with the library and icons of
#               galaxy-companion-gts9p as its recipe installs them
#
# What a part takes from other projects comes from the addresses in the
# recipes and is compared with their checksums.  It is kept in SRCDEST,
# default work/check.
# JOBS: tests side by side, default: all processors, at most 8.
set -uo pipefail
root=$(cd "$(dirname "$0")/.." && pwd)

needs() {
	case $1 in
	static) echo git python bash busybox ;;
	packages) echo python patch libarchive curl busybox cryptsetup zstd gcc ladspa ;;
	guards) echo git python patch libarchive curl gcc cmake make pkgconf glib2 glib2-devel linux-api-headers ;;
	companion) echo python patch libarchive curl dbus pyside6 qt6-declarative kirigami kirigami-addons \
		qqc2-desktop-style breeze-icons python-gobject glib2 glib2-devel dconf polkit iproute2 libpulse cryptsetup ;;
	*) echo "check.sh: no part $1" >&2; return 2 ;;
	esac
}

if [ "${1:-}" = needs ]; then needs "${2:?PART}"; exit; fi
[ $# -gt 0 ] || set -- static packages guards companion
wanted=$(for part; do needs "$part" || exit; done) || exit
# shellcheck disable=SC2086
if type pacman > /dev/null 2>&1 && ! missing=$(pacman -T $wanted); then
	echo "check.sh: not installed: $(sort -u <<< "$missing" | xargs)" >&2
	exit 1
fi

t=$(mktemp -d) && [ -n "$t" ] || exit 1
trap 'rm -rf "${t:?}"' EXIT
mkdir "$t/log"
export PYTHONDONTWRITEBYTECODE=1
cache=${SRCDEST:-$root/work/check}
most=${JOBS:-$(nproc)}
[ "$most" -le 8 ] || most=8

#   try NAME COMMAND...   runs it beside the others and tells how it went
try() {
	local name=$1
	shift
	while [ "$(jobs -rp | wc -l)" -ge "$most" ]; do wait -n; done
	{
		SECONDS=0
		(set -e; "$@") > "$t/log/$name" 2>&1 < /dev/null
		rc=$?
		if [ $rc = 0 ]; then
			echo "ok    $name (${SECONDS} s)"
		else
			echo "$rc" > "$t/log/$name.bad"
			{ echo "FAIL  $name ($rc)"; tail -n 60 "$t/log/$name" | sed 's/^/      /'; } > "$t/log/$name.told"
			cat "$t/log/$name.told"
		fi
	} &
}

#   sources PACKAGE SRCDIR PATTERN   lays out a recipe's files as makepkg
#   does; of the downloads only those whose address matches PATTERN.  The
#   recipe's functions and variables are there afterwards.
sources() {
	local i s name file new
	mkdir -p "$2" "$cache"
	cd "$root/packages/$1"
	noextract=()
	. ./PKGBUILD
	for i in "${!source[@]}"; do
		s=${source[i]}
		case $s in
		*://*)
			[[ ${s#*::} =~ $3 ]] || continue
			name=${s%%::*}; [ "$name" != "$s" ] || name=${s##*/}
			file=$cache/$name
			if ! echo "${sha256sums[i]}  $file" | sha256sum --status -c - 2> /dev/null; then
				new=$file.$BASHPID
				curl -fsSL --retry 5 --retry-all-errors --max-time 120 -o "$new" "${s#*::}"
				echo "${sha256sums[i]}  $new" | sha256sum --quiet -c -
				mv "$new" "$file"
			fi
			cp "$file" "$2/$name"
			[[ " ${noextract[*]} " = *" $name "* ]] || bsdtar -xf "$file" -C "$2" ;;
		*) cp -L "$s" "$2/" ;;
		esac
	done
}

# ---------------------------------------------------------------- packages

gnss_assist() {
	local src=$t/gnss
	sources gts9p-device "$src" '/gts9p-gnss-[0-9]'
	bsdtar -xf "$src"/gts9p-gnss-[0-9]*.rpm -C "$src" ./usr/libexec/gts9p-gnssd
	patch -d "$src" -Np1 < "$src/gts9p-gnssd-assist.patch"
	python3 "$src/gts9p-gnss-assist-test" "$src/usr/libexec/gts9p-gnssd" "$src/gts9p-gnss-assist"
}

usb_events() {
	local src=$t/usb
	sources gts9p-device "$src" '/gts9p-device-[0-9]'
	bsdtar -xf "$src"/gts9p-device-[0-9]*.rpm -C "$src" ./usr/libexec/gts9p-usb-gadget ./usr/libexec/gts9p-mtp
	patch -d "$src" -Np1 < "$src/gts9p-usb-events.patch"
	python3 "$src/gts9p-usb-events-test" "$src/usr/libexec/gts9p-usb-gadget" "$src/usr/libexec/gts9p-mtp"
}

speaker() {     # its recipe's build() runs the test
	srcdir=$t/speaker
	sources gts9p-speaker-dsp "$srcdir" '^$'
	CFLAGS= LDFLAGS=
	build
}

packages() {
	local p=$root/packages
	try auto-brightness python3 "$p/gts9p-device/gts9p-auto-brightness-test" "$p/gts9p-device/gts9p-auto-brightness"
	try gnss-assist gnss_assist
	try usb-events usb_events
	try greeter-power-key python3 "$p/gts9p-device/gts9p-greeter-power-key-test" "$p/gts9p-device/gts9p-greeter-power-key"
	try battery-age python3 "$p/gts9p-battery-health/gts9p-battery-age-test" "$p/gts9p-battery-health/gts9p-battery-age"
	try early-boot busybox sh "$p/gts9p-early-boot/test-init" "$p/gts9p-early-boot/init"
	try encryption bash "$p/linux-gts9p/test-encryption" "$p/linux-gts9p/gts9p-encryption"
	try boot-check bash "$p/linux-gts9p/test-boot-check" "$p/linux-gts9p/gts9p-boot-check"
	try switch-off python3 "$p/linux-gts9p/test-switch-off" "$p/linux-gts9p/gts9p-switch-off"
	try speaker-dsp speaker
	try restore-boot-set bash "$root/tools/twrp/test-restore.sh"
}

# ---------------------------------------------------------------- guards

guards_all() {
	local srcdir=$t/guards up qtee part
	sources gts9p-fingerprint "$srcdir" '^https://github\.com/.*\.tar\.gz$'
	# libfprint by its commit, which names every file's content: GitLab packs
	# the archive of a commit anew at times, and then its checksum is another.
	part=$srcdir/libfprint-$_libfprint-$_libfprint
	git init -q "$part"
	git -C "$part" fetch -q --depth 1 https://gitlab.freedesktop.org/libfprint/libfprint.git "$_libfprint"
	git -C "$part" checkout -q FETCH_HEAD
	[ "$(git -C "$part" rev-parse HEAD)" = "$_libfprint" ]
	# The recipe's own steps: the patches and check-hwvault-commands, later
	# the driver's protocol tests.
	(cd "$srcdir"; prepare)
	up=$srcdir/fedora-galaxy-tab-s9-plus-$_upstream qtee=$srcdir/qtee
	for part in "QCBOR-$_qcbor" "quic-teec-$_teec"; do
		cmake -S "$srcdir/$part" -B "$srcdir/build-$part" -DCMAKE_BUILD_TYPE=Release \
			-DBUILD_SHARED_LIBS=OFF -DCMAKE_POSITION_INDEPENDENT_CODE=ON \
			-DCMAKE_INSTALL_PREFIX="$qtee" -DCMAKE_INSTALL_LIBDIR=lib -DQCBOR_DIR_HINT="$qtee"
		cmake --build "$srcdir/build-$part" -j "$most"
		cmake --install "$srcdir/build-$part"
	done
	(cd "$srcdir"; check)
	# check-weaver-commands and test-guard are steps of this; the tool it makes
	# is not started.
	UPSTREAM=$up QTEE=$qtee OUT=$t/weaver-probe "$root/tools/weaver-probe/build.sh"
	"$srcdir/check-hwvault-commands" "$up/packaging/libfprint/el721-qtee.c" \
		"$root/tools/fingerprint-probe/el721-kv2-probe.c"
}

# ---------------------------------------------------------------- companion

library() {     # upstream's package as the tablet gets it
	srcdir=$t/companion pkgdir=$t/tree
	mkdir -p "$pkgdir"
	sources galaxy-companion-gts9p "$srcdir" .
	cd "$srcdir"
	package
}

#   a_test NAME TEST...   with a session of its own: no settings and no
#   services of the person who runs this.  Its bus starts no programs; on a
#   computer with Plasma, portals and a wallet would outlive the test.
a_test() {
	local home=$t/home/$1
	shift
	mkdir -p "$home/run"
	chmod 700 "$home/run"
	cat > "$home/bus.conf" <<-'BUS'
		<!DOCTYPE busconfig PUBLIC "-//freedesktop//DTD D-Bus Bus Configuration 1.0//EN"
		 "http://www.freedesktop.org/standards/dbus/1.0/busconfig.dtd">
		<busconfig>
		<type>session</type><listen>unix:tmpdir=/tmp</listen><auth>EXTERNAL</auth>
		<policy context="default"><allow send_destination="*" eavesdrop="true"/><allow eavesdrop="true"/><allow own="*"/></policy>
		</busconfig>
	BUS
	cd "$root/companion-kde"
	env -u WAYLAND_DISPLAY -u DISPLAY HOME="$home" XDG_RUNTIME_DIR="$home/run" \
		XDG_CONFIG_HOME="$home/config" XDG_CACHE_HOME="$home/cache" XDG_DATA_HOME="$home/data" \
		XDG_STATE_HOME="$home/state" GALAXY_COMPANION_LIB="$t/tree/usr/lib/galaxy-companion" \
		QT_QPA_PLATFORM=offscreen timeout 300 dbus-run-session --config-file="$home/bus.conf" -- python3 -m unittest "$@"
}

companion() {
	local m tests
	try companion-library library
	wait $!
	[ ! -e "$t/log/companion-library.bad" ] || return
	# The window's tests take longest: in six parts, first.
	while read -r m tests; do
		# shellcheck disable=SC2086
		try "$m" a_test "$m" $tests
	done < <(cd "$root/companion-kde" && python3 - <<'P'
import ast
from pathlib import Path
found = [f"tests.test_shell.{c.name}.{f.name}"
         for c in ast.parse(Path("tests/test_shell.py").read_text()).body if isinstance(c, ast.ClassDef)
         for f in c.body if isinstance(f, ast.FunctionDef) and f.name.startswith("test_")]
for part in range(6):
    print(f"test_shell-{part + 1}", *found[part::6])
for path in sorted(Path("tests").glob("test_*.py")):
    if path.stem != "test_shell":
        print(path.stem, f"tests.{path.stem}")
P
	)
}

for part; do
	case $part in
	static) try static python3 -I "$root/tools/check-tree.py" ;;
	guards) try guards guards_all ;;
	*) "$part" ;;
	esac
done
wait
bad=$(find "$t/log" -name '*.bad' | wc -l)
[ "$bad" = 0 ] && echo "all checks passed" || { echo "$bad failed"; exit 1; }
