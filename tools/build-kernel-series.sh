#!/bin/bash
# SPDX-License-Identifier: MIT
# Build the SM-X810 kernel from pristine mainline Linux plus the patch series
# in packages/linux-gts9p/patches, with packages/linux-gts9p/config.
#
#   tools/build-kernel-series.sh WORKDIR
#
# WORKDIR must not contain a previous run (WORKDIR/linux, WORKDIR/build).
# Everything is taken from this repository, kernel.org and, for v4l2loopback,
# github.com; nothing from work/.  Result in WORKDIR/out:
#   Image.gz  sm8550-samsung-gts9pwifi.dtb  config  kernel.release  SHA256SUMS
#   modules-root/usr/lib/modules/<release>/   the module set of the port
#
# Environment:
#   X810_MODULE_SIGNING_KEY  PEM file holding the private key and its
#       certificate.  It is used where it is (CONFIG_MODULE_SIG_KEY is set to
#       its path), never copied.  Unset: kbuild generates a new key in
#       WORKDIR/build/certs/signing_key.pem.  Keep that file secret, and keep
#       it: a module built later must be signed with the same key.
#   X810_ALL_MODULES=1  also compile every module of the configuration (a
#       compile test; the installed set stays the same).
#   X810_ALLOW_CONFIG_DRIFT=1  go on when "make olddefconfig" changes the
#       configuration (another compiler version does that).
#   X810_BASE_TAG  try the series on another release, e.g. v7.4.1 or v7.5-rc1.
#       A test for the next update: the base is not pinned, patches may merge,
#       the resulting tree is not compared and the configuration may change.
#   X810_DEBUG=1  add packages/linux-gts9p/config-debug: a kernel with checks
#       for locking and memory errors and without lockdown.  Slow, for tests.
#   JOBS  parallel jobs, default: all processors.
#
# Needs: git, clang, lld, llvm, make, bc, bison, flex, perl, python3, openssl,
# pahole, kmod, zstd, cpio, and the headers of openssl and libelf.
set -euo pipefail

base_tag=v7.4
base_commit=87b69755cfd30f028f8f8822a7f1ea88036f7d88
mainline_url=https://git.kernel.org/pub/scm/linux/kernel/git/torvalds/linux.git
v4l2loopback_url=https://github.com/v4l2loopback/v4l2loopback.git
v4l2loopback_commit=9ef83fb9bc88e8f841786753c362ac52c580defc
dtb=qcom/sm8550-samsung-gts9pwifi.dtb
pinned=1
if [ -n "${X810_BASE_TAG:-}" ] && [ "$X810_BASE_TAG" != "$base_tag" ]; then
	[[ $X810_BASE_TAG =~ ^v[0-9]+\.[0-9]+(\.[0-9]+|-rc[0-9]+)?$ ]] ||
		{ echo "X810_BASE_TAG: not a kernel release: $X810_BASE_TAG" >&2; exit 1; }
	base_tag=$X810_BASE_TAG pinned=0
	# Point releases are in the stable tree only.
	[[ $base_tag =~ ^v[0-9]+\.[0-9]+\.[0-9]+$ ]] && mainline_url=${mainline_url/torvalds/stable}
fi

die() { echo "build-kernel-series: $*" >&2; exit 1; }

[ "$#" -eq 1 ] || die "usage: $0 WORKDIR"
repo=$(cd "$(dirname "$0")/.." && pwd)
pkg=$repo/packages/linux-gts9p
[ -f "$pkg/patches/series" ] && [ -f "$pkg/config" ] || die "no series or config in $pkg"
work=$(realpath -m "$1")
src=$work/linux build=$work/build out=$work/out stage=$work/stage
for d in "$src" "$build" "$out" "$stage"; do
	[ ! -e "$d" ] || die "$d exists: give a fresh work directory"
done
mkdir -p "$src" "$build" "$out" "$stage"
jobs=${JOBS:-$(nproc)}

# Nothing of the builder may leak into the result.
export LC_ALL=C TZ=UTC
export LOCALVERSION=-x810
export KBUILD_BUILD_USER=x810 KBUILD_BUILD_HOST=x810-arch-kde
export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1
export GIT_AUTHOR_NAME="x810 series" GIT_AUTHOR_EMAIL="series@x810.invalid"
export GIT_COMMITTER_NAME="x810 series" GIT_COMMITTER_EMAIL="series@x810.invalid"
export GIT_COMMITTER_DATE="2026-12-24T00:00:00Z"

kmake() { make -C "$src" O="$build" ARCH=arm64 LLVM=1 "$@"; }

echo "== mainline $base_tag"
git init -q "$src"
git -C "$src" -c safe.directory="$src" fetch -q --depth=1 "$mainline_url" \
	"refs/tags/$base_tag:refs/tags/$base_tag"
got=$(git -C "$src" -c safe.directory="$src" rev-parse "$base_tag^{commit}")
[ "$pinned" = 1 ] || base_commit=$got
[ "$got" = "$base_commit" ] || die "$base_tag is $got, expected $base_commit"
git -C "$src" -c safe.directory="$src" checkout -q --detach "$base_commit"
export SOURCE_DATE_EPOCH
SOURCE_DATE_EPOCH=$(git -C "$src" -c safe.directory="$src" log -1 --format=%ct "$base_commit")
export KBUILD_BUILD_TIMESTAMP
KBUILD_BUILD_TIMESTAMP=$(date -u -d "@$SOURCE_DATE_EPOCH")

echo "== patch series"
patches=()
while IFS= read -r p; do
	case $p in ''|'#'*) continue ;; esac
	[ -f "$pkg/patches/$p" ] || die "series names a missing patch: $p"
	patches+=("$pkg/patches/$p")
done < "$pkg/patches/series"
[ "${#patches[@]}" -gt 0 ] || die "empty series"
# git am applies exactly or not at all: no fuzz, no three-way merge (that one
# only when trying another release).
merge=--no-3way; [ "$pinned" = 1 ] || merge=--3way
git -C "$src" -c safe.directory="$src" am -q "$merge" --keep-cr "${patches[@]}" ||
	die "a patch of the series does not apply (see above)"
tree=$(git -C "$src" -c safe.directory="$src" rev-parse 'HEAD^{tree}')
want_tree=$(sed -n 's/^# tree: //p' "$pkg/patches/series")
[ "$pinned" = 0 ] || [ -z "$want_tree" ] || [ "$tree" = "$want_tree" ] ||
	die "the series gives tree $tree, patches/series says $want_tree"
echo "applied ${#patches[@]} patches, tree $tree"

echo "== configuration"
cp "$pkg/config" "$build/.config"
kmake -s olddefconfig
# Lines that describe the compiler and not a choice of ours.
tool_lines='^CONFIG_(CC_VERSION_TEXT|CLANG_VERSION|GCC_VERSION|AS_VERSION|LD_VERSION|LLD_VERSION|RUSTC_VERSION|RUSTC_LLVM_VERSION|PAHOLE_VERSION)='
if ! diff <(grep -v -E "$tool_lines" "$pkg/config") <(grep -v -E "$tool_lines" "$build/.config") > "$out/config.drift"; then
	echo "olddefconfig changed the configuration:" >&2
	cat "$out/config.drift" >&2
	[ "$pinned" = 0 ] || [ "${X810_ALLOW_CONFIG_DRIFT:-0}" = 1 ] || die "configuration drift (X810_ALLOW_CONFIG_DRIFT=1 to go on)"
else
	rm -f "$out/config.drift"
fi
required="MODULE_SIG MODULE_SIG_ALL SECURITY_LOCKDOWN_LSM LOCK_DOWN_KERNEL_FORCE_INTEGRITY"
if [ "${X810_DEBUG:-0}" = 1 ]; then
	echo "debug kernel: packages/linux-gts9p/config-debug"
	"$src/scripts/kconfig/merge_config.sh" -m -O "$build" "$build/.config" "$pkg/config-debug" >/dev/null
	kmake -s olddefconfig
	while IFS= read -r line; do
		case $line in CONFIG_*) grep -qxF "$line" "$build/.config" || die "debug option not taken: $line" ;; esac
	done < "$pkg/config-debug"
	export LOCALVERSION=-x810-debug
	required="MODULE_SIG MODULE_SIG_ALL"
fi
for s in $required; do
	grep -qx "CONFIG_$s=y" "$build/.config" || die "CONFIG_$s=y is gone"
done
# TrustZone owns the K250A bus on One UI 8/9 firmware: its driver resets the tablet.
if grep -E '^CONFIG_(STAR_K250A|SEC_SNVM)' "$build/.config"; then
	die "K250A/snvm driver in the configuration"
fi
sig_hash=$(sed -n 's/^CONFIG_MODULE_SIG_HASH="\(.*\)"$/\1/p' "$build/.config")
[ -n "$sig_hash" ] || die "no CONFIG_MODULE_SIG_HASH"

if [ -n "${X810_MODULE_SIGNING_KEY:-}" ]; then
	key=$(realpath "$X810_MODULE_SIGNING_KEY")
	[ -r "$key" ] || die "cannot read the key in X810_MODULE_SIGNING_KEY"
	"$src/scripts/config" --file "$build/.config" --set-str MODULE_SIG_KEY "$key"
	kmake -s olddefconfig
	echo "module signing key: X810_MODULE_SIGNING_KEY"
else
	key=$build/certs/signing_key.pem
	echo "module signing key: new, generated by kbuild"
fi
cert=$build/certs/signing_key.x509
printf '0\n' > "$build/.version"

echo "== kernel and device tree"
kmake -j"$jobs" Image.gz "$dtb"
release=$(kmake -s kernelrelease)
[ -s "$key" ] && [ -s "$cert" ] || die "no module signing key or certificate after the build"
chmod 600 "$build/certs/signing_key.pem" 2>/dev/null || true

echo "== modules"
if [ "${X810_ALL_MODULES:-0}" = 1 ]; then
	kmake -j"$jobs" modules
else
	kmake -j"$jobs" modules_prepare
	cp "$build/vmlinux.symvers" "$build/Module.symvers"
fi
root=$out/modules-root
mods=$root/lib/modules/$release
upd=$mods/updates
install -d "$upd/netfilter" "$upd/fs"

sign() { "$build/scripts/sign-file" "$sig_hash" "$key" "$cert" "$1"; }
# install MODULE.ko [SUBDIR]: sign it, check signature and version, install.
install_ko() {
	local ko=$1 dest=$upd/${2:+$2/}$(basename "$1")
	install -m 0644 "$ko" "$dest"
	sign "$dest"
	modinfo -F signer "$dest" | grep -q . || die "unsigned: $dest"
	[ "$(modinfo -F vermagic "$dest" | cut -d' ' -f1)" = "$release" ] || die "wrong vermagic: $dest"
}
# A directory of the kernel tree, built as it stands and installed by kbuild
# (stripped, compressed and signed as the configuration says).
build_tree_dir() {
	kmake -j"$jobs" M="$src/$1" modules
	kmake M="$src/$1" INSTALL_MOD_PATH="$root" INSTALL_MOD_STRIP=1 DEPMOD=true modules_install
}
# Sources of the kernel tree built as a module of their own in WORKDIR/stage.
stage_dir() { rm -rf "${stage:?}/$1"; mkdir -p "$stage/$1"; }

build_tree_dir drivers/net/wireless/ath/ath11k
grep -qx 'CONFIG_QCOMTEE=m' "$build/.config" || die "CONFIG_QCOMTEE=m expected"
build_tree_dir drivers/tee/qcomtee

grep -qx 'CONFIG_TUN=m' "$build/.config" || die "CONFIG_TUN=m expected"
stage_dir tun
ln -s "$src/drivers/net/tun.c" "$src/drivers/net/tun_vnet.h" "$stage/tun/"
printf 'obj-m := tun.o\n' > "$stage/tun/Makefile"
kmake M="$stage/tun" modules
install_ko "$stage/tun/tun.ko"

grep -qx 'CONFIG_EROFS_FS=m' "$build/.config" || die "CONFIG_EROFS_FS=m expected"
stage_dir erofs
ln -s "$src"/fs/erofs/* "$stage/erofs/"
kmake -j"$jobs" M="$stage/erofs" modules
[ -z "$(modinfo -F depends "$stage/erofs/erofs.ko")" ] || die "erofs.ko depends on other modules"
install_ko "$stage/erofs/erofs.ko"

# File systems of other Linux computers' disks (USB sticks, SD cards).
for s in XFS_FS BTRFS_FS F2FS_FS XOR_BLOCKS RAID6_PQ CRYPTO_LIB_BLAKE2B; do
	grep -qx "CONFIG_$s=m" "$build/.config" || die "CONFIG_$s=m expected"
done
kmake -j"$jobs" M="$src/lib/raid" modules
kmake M="$src/lib/crypto" libblake2b.ko
kmake -j"$jobs" M="$src/fs/xfs" modules
kmake -j"$jobs" M="$src/fs/f2fs" modules
kmake -j"$jobs" M="$src/fs/btrfs" \
	KBUILD_EXTRA_SYMBOLS="$src/lib/raid/Module.symvers $src/lib/crypto/Module.symvers" modules
for m in lib/crypto/libblake2b lib/raid/xor/xor lib/raid/raid6/raid6_pq fs/xfs/xfs fs/f2fs/f2fs fs/btrfs/btrfs; do
	llvm-strip --strip-debug "$src/$m.ko"
	install_ko "$src/$m.ko" fs
done

grep -qx 'CONFIG_QCOM_STATS=m' "$build/.config" || die "CONFIG_QCOM_STATS=m expected"
stage_dir qcom_stats
ln -s "$src/drivers/soc/qcom/qcom_stats.c" "$stage/qcom_stats/"
printf 'obj-m := qcom_stats.o\n' > "$stage/qcom_stats/Makefile"
kmake M="$stage/qcom_stats" modules
llvm-strip --strip-debug "$stage/qcom_stats/qcom_stats.ko"
install_ko "$stage/qcom_stats/qcom_stats.ko"

grep -qx 'CONFIG_QCOM_MEMLAT_PMU=m' "$build/.config" || die "CONFIG_QCOM_MEMLAT_PMU=m expected"
stage_dir memlat
ln -s "$src/drivers/soc/qcom/memlat-pmu.c" "$stage/memlat/"
printf 'obj-m := memlat-pmu.o\n' > "$stage/memlat/Makefile"
kmake M="$stage/memlat" modules
llvm-strip --strip-debug "$stage/memlat/memlat-pmu.ko"
install_ko "$stage/memlat/memlat-pmu.ko"

stage_dir netfilter
ln -s "$src/net/netfilter" "$stage/netfilter/nf"
ln -s "$src/net/ipv4/netfilter" "$stage/netfilter/v4"
ln -s "$src/net/ipv6/netfilter" "$stage/netfilter/v6"
printf 'obj-m += nf/ v4/ v6/\n' > "$stage/netfilter/Makefile"
kmake -j"$jobs" M="$stage/netfilter" modules
while IFS= read -r m; do
	m=${m%.o}; m=${m%.ko}.ko
	case $m in /*) ;; *) m=$stage/netfilter/$m ;; esac
	llvm-strip --strip-debug "$m"
	install_ko "$m" netfilter
done < "$stage/netfilter/modules.order"

# Secure processor (fingerprint sensor path).
for s in QCOM_SPSS RPMSG_QCOM_GLINK_SPSS QCOM_SPSS_UTILS QCOM_SPCOM QCOM_SP_HLOS_HEAP; do
	grep -qx "CONFIG_$s=m" "$build/.config" || die "CONFIG_$s=m expected"
done
stage_dir spss-irq
cp "$pkg/modules/spss-irq/qcom_spss_irq.c" "$pkg/modules/spss-irq/Makefile" "$stage/spss-irq/"
kmake M="$stage/spss-irq" modules
install_ko "$stage/spss-irq/qcom_spss_irq.ko"
kmake M="$src/drivers/rpmsg" qcom_glink_spss.ko
kmake M="$src/drivers/remoteproc" KBUILD_EXTRA_SYMBOLS="$src/drivers/rpmsg/Module.symvers" qcom_spss.ko
install_ko "$src/drivers/rpmsg/qcom_glink_spss.ko"
install_ko "$src/drivers/remoteproc/qcom_spss.ko"
kmake M="$src/drivers/soc/qcom" spss_utils.ko
install_ko "$src/drivers/soc/qcom/spss_utils.ko"
kmake M="$src/drivers/soc/qcom" KBUILD_EXTRA_SYMBOLS="$src/drivers/remoteproc/Module.symvers" spcom.ko
install_ko "$src/drivers/soc/qcom/spcom.ko"
kmake M="$src/drivers/soc/qcom" qcom_sp_hlos_heap.ko
install_ko "$src/drivers/soc/qcom/qcom_sp_hlos_heap.ko"

echo "== v4l2loopback $v4l2loopback_commit"
stage_dir v4l2loopback
git init -q "$stage/v4l2loopback"
git -C "$stage/v4l2loopback" -c safe.directory="$stage/v4l2loopback" fetch -q --depth=1 \
	"$v4l2loopback_url" "$v4l2loopback_commit"
[ "$(git -C "$stage/v4l2loopback" -c safe.directory="$stage/v4l2loopback" rev-parse FETCH_HEAD)" = "$v4l2loopback_commit" ] ||
	die "v4l2loopback: not the pinned commit"
git -C "$stage/v4l2loopback" -c safe.directory="$stage/v4l2loopback" checkout -q --detach FETCH_HEAD
git -C "$stage/v4l2loopback" -c safe.directory="$stage/v4l2loopback" apply \
	"$pkg"/modules/v4l2loopback/0001-backward-compatible-client-usage-event.patch \
	"$pkg"/modules/v4l2loopback/0002-fix-buffer-queue-management.patch \
	"$pkg"/modules/v4l2loopback/0003-preserve-output-queue-for-capture.patch
kmake -j"$jobs" M="$stage/v4l2loopback" modules
install_ko "$stage/v4l2loopback/v4l2loopback.ko"

# Ours: switches the K250A secure element's 1.8 V rail (TrustZone does the bus).
stage_dir k250a-power
cp "$pkg"/k250a-power/Makefile "$pkg"/k250a-power/*.c "$stage/k250a-power/"
kmake M="$stage/k250a-power" modules
install_ko "$stage/k250a-power/gts9p_k250a_power.ko"

if find "$mods" -name 'snvm.ko*' | grep -q .; then die "snvm.ko in the module set"; fi
install -m 0644 "$build/modules.builtin" "$build/modules.builtin.modinfo" "$mods/"
(cd "$mods" && find . -type f -name '*.ko*' -printf '%P\n' | sort > modules.order)
depmod -b "$root" "$release"
mkdir -p "$root/usr/lib"
mv "$root/lib/modules" "$root/usr/lib/modules"
rmdir "$root/lib"

install -m 0644 "$build/arch/arm64/boot/Image.gz" "$out/Image.gz"
install -m 0644 "$build/arch/arm64/boot/dts/$dtb" "$out/"
install -m 0644 "$build/.config" "$out/config"
printf '%s\n' "$release" > "$out/kernel.release"
(cd "$out" && sha256sum Image.gz "$(basename "$dtb")" config > SHA256SUMS && cat SHA256SUMS)
echo "built $release in $out"
