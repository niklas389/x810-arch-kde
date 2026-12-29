#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Build the read-only HwVault/K250A probe. Mirrors the gts9p-fingerprint
# secure-owner build (same libqcomtee static SDK, same include tree).
#
# Needs:
#   UPSTREAM = kat1ewolf/fedora-galaxy-tab-s9-plus checkout (for packaging/libfprint
#              and kernel/include/uapi/linux/spcom.h)
#   QTEE     = static QTEE client prefix (…/include and …/lib or …/lib64 with
#              libqcomtee.a and libqcbor.a), e.g. src/qtee of a gts9p-fingerprint build
# The driver code is patched exactly as the gts9p-fingerprint package patches
# it, and check-hwvault-commands must pass before anything is compiled: the
# probe cannot be built with a HwVault command that is not read-only.
#
# Usage:
#   UPSTREAM=/path/to/fedora-galaxy-tab-s9-plus QTEE=/usr/lib/gts9p-qtee ./build.sh
#
# The probe is aarch64; build it on the tablet or cross-compile (set CC).
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
UPSTREAM=${UPSTREAM:?set UPSTREAM to the fedora-galaxy-tab-s9-plus checkout}
QTEE=${QTEE:?set QTEE to the gts9p-qtee-static prefix}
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
cp "$here/el721-kv2-probe.c" "$t/"

# Apply the package's patches to the copy (never touches the upstream checkout).
# Their paths are a/packaging/libfprint/el721-qtee.c; -p3 maps them to el721-qtee.c.
# A tree that the package build has patched already (its src/ directory, which
# has every patch of the package, in its order) is taken as it is.  Either way
# check-hwvault-commands decides whether the result may be compiled.
if grep -q 'hwvault_command_allowed' "$t/el721-qtee.c"; then
	echo "el721-qtee.c is patched already (a package build's tree)"
else
	for p in "$pkg"/000[0-9]-el721-qtee-*.patch; do ( cd "$t" && patch -p3 < "$p" ); done
fi
"$pkg/check-hwvault-commands" "$t/el721-qtee.c" "$t/el721-kv2-probe.c"

"$CC" -std=c11 -Wall -Wextra -Werror -Wno-unused-function -O2 \
	"$t/el721-kv2-probe.c" -I"$t" -I"$t/include" -I"$QTEE/include" \
	$(pkg-config --cflags glib-2.0) \
	$(pkg-config --libs glib-2.0) \
	"$qlib/libqcomtee.a" "$qlib/libqcbor.a" \
	-lpthread -o "$here/el721-kv2-probe"

echo "built: $here/el721-kv2-probe"
