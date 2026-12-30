#!/bin/bash
# SPDX-License-Identifier: MIT
# The signed package repository [x810]: the newest build of each of our
# packages, each one signed, and a signed index.  Runs on the laptop.
#   make-repo.sh key             make the signing key (once)
#   make-repo.sh PKG_DIR REPO_DIR
# The key lives in work/keys/packages (ignored, mode 700) and has no
# passphrase; whoever has it can give the tablet packages.  Its public half is
# in packages/x810-keyring.
set -euo pipefail
root=$(cd "$(dirname "$0")/.." && pwd)
export GNUPGHOME=$root/work/keys/packages
uid='x810-arch-kde packages'
keyring=$root/packages/x810-keyring

if [ "${1:-}" = key ]; then
  [ ! -e "$GNUPGHOME" ] || { echo "there is a key in $GNUPGHOME already" >&2; exit 1; }
  mkdir -p -m 700 "$GNUPGHOME"
  gpg --batch --quiet --passphrase '' --quick-generate-key "$uid" ed25519 sign never
  mkdir -p "$keyring"
  gpg --batch --armor --export-options export-minimal --export "$uid" > "$keyring/x810.pub"
  print=$(gpg --batch --with-colons --list-keys "$uid" | awk -F: '$1 == "fpr" { print $10; exit }')
  echo "$print:4:" > "$keyring/x810-trusted"
  gpgconf --kill all
  exit
fi

pkgs=$(realpath "${1:?PKG_DIR}"); repo=$(realpath -m "${2:?REPO_DIR}")
key=$(cut -d: -f1 "$keyring/x810-trusted")
gpg --batch --list-secret-keys "$key" >/dev/null 2>&1 || { echo "no secret key for $key in $GNUPGHOME" >&2; exit 1; }
new=$(mktemp -d "$repo.XXXXXX"); trap 'rm -rf -- "$new"; gpgconf --kill all' EXIT
for dir in "$root"/packages/*/; do
  p=$(basename "$dir")
  # What only the build of the boot images reads.
  case $p in gts9p-early-boot|unl0kr) continue ;; esac
  want=$(cd "$dir" && bash -c 'source ./PKGBUILD >/dev/null 2>&1; echo "${epoch:+$epoch:}$pkgver-$pkgrel"')
  file=$(find "$pkgs" -maxdepth 1 \( -name "$p-$want-aarch64.pkg.tar.zst" -o -name "$p-$want-any.pkg.tar.zst" \) | head -n 1)
  [ -n "$file" ] || { echo "$p $want is not built" >&2; missing=1; continue; }
  # A file name with a colon is no good on many servers.
  to=$new/$(basename "$file" | tr : .)
  cp --reflink=auto "$file" "$to"
  gpg --batch --quiet --local-user "$key" --detach-sign --no-armor "$to"
done
[ -z "${missing:-}" ] || exit 1
(cd "$new" && repo-add -q --sign --key "$key" --include-sigs x810.db.tar.zst ./*.pkg.tar.zst)
# Servers without links: the names pacman asks for as files of their own.
for f in db files; do
  rm -f "$new/x810.$f" "$new/x810.$f.sig"
  cp "$new/x810.$f.tar.zst" "$new/x810.$f"; cp "$new/x810.$f.tar.zst.sig" "$new/x810.$f.sig"
done
rm -f "$new"/*.old "$new"/*.old.sig
for f in "$new"/*.pkg.tar.zst "$new/x810.db" "$new/x810.files"; do
  gpg --batch --quiet --verify "$f.sig" "$f" 2>/dev/null || { echo "bad signature: $f" >&2; exit 1; }
done
chmod 755 "$new"; chmod 644 "$new"/*
[ ! -e "$repo" ] || mv "$repo" "$new.before"
mv "$new" "$repo"; [ ! -e "$new.before" ] || rm -rf -- "$new.before"
echo "$(ls "$repo"/*.pkg.tar.zst | wc -l) packages, $(du -sh "$repo" | cut -f1)"
