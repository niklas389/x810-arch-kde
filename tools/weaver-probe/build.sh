#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Build the read-only Weaver tool (gts9p-weaver-probe).
#
#   UPSTREAM = the tree of a gts9p-fingerprint package build (its src/
#              fedora-galaxy-tab-s9-plus-*), with the package's patches applied
#   QTEE     = that build's static QTEE client prefix (src/qtee)
#
# Two checks decide whether anything is compiled: check-hwvault-commands on
# the driver file that is included for the connection (its sender keeps the
# fingerprint allowlist), and check-weaver-commands on the tool (its own
# sender, its own allowlist: CLAUDE.md, "Weaver"). Then test-guard tries the
# tool's guard on its own; it has to run, so build where aarch64 programs run.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
UPSTREAM=${UPSTREAM:?set UPSTREAM to the patched tree of a gts9p-fingerprint build}
QTEE=${QTEE:?set QTEE to the qtee prefix of that build}
pkg=$here/../../packages/gts9p-fingerprint
CC=${CC:-gcc}

qlib=$QTEE/lib64; [ -d "$qlib" ] || qlib=$QTEE/lib
lib=$UPSTREAM/packaging/libfprint
spcom=$UPSTREAM/kernel/include/uapi/linux/spcom.h
for f in "$lib/el721-qtee.c" "$spcom" "$pkg/check-hwvault-commands"; do
	[ -f "$f" ] || { echo "missing: $f" >&2; exit 1; }
done

t=$(mktemp -d)
trap 'rm -rf "$t"' EXIT
mkdir -p "$t/include/uapi/linux"
cp "$lib"/el721-qtee.c "$lib"/el721-*.h "$t/"
cp "$spcom" "$t/include/uapi/linux/"
cp "$here/gts9p-weaver-probe.c" "$here/test-guard.c" "$t/"

grep -q 'hwvault_command_allowed' "$t/el721-qtee.c" ||
	{ echo "el721-qtee.c is not the package's patched one" >&2; exit 1; }
"$pkg/check-hwvault-commands" "$t/el721-qtee.c"
"$here/check-weaver-commands" "$t/gts9p-weaver-probe.c" "$t/test-guard.c"

build() {
	"$CC" -std=c11 -Wall -Wextra -Werror -Wno-unused-function -O2 \
		"$1" -I"$t" -I"$t/include" -I"$QTEE/include" \
		$(pkg-config --cflags glib-2.0) \
		$(pkg-config --libs glib-2.0) \
		"$qlib/libqcomtee.a" "$qlib/libqcbor.a" \
		-lpthread -o "$2"
}
# The guard, tried on its own before the tool exists. It sends nothing.
build "$t/test-guard.c" "$t/test-guard"
"$t/test-guard"
build "$t/gts9p-weaver-probe.c" "${OUT:-$here/gts9p-weaver-probe}"

echo "built: ${OUT:-$here/gts9p-weaver-probe}"
