#!/bin/bash
# SPDX-License-Identifier: MIT
# Download every upstream RPM the PKGBUILDs use into DIR, check its hash and
# its signature against packages/RPM-GPG-KEY-gts9p.  Needs curl and rpm(-tools).
#   verify-upstream.sh DIR     (use DIR as SRCDEST for makepkg)
set -euo pipefail
dir=$(mkdir -p "${1:?DIR}" && cd "$1" && pwd); root=$(cd "$(dirname "$0")/.." && pwd)
db=$(mktemp -d); trap 'rm -rf "$db"' EXIT
rpmkeys --dbpath "$db" --import "$root/packages/RPM-GPG-KEY-gts9p"
for pb in "$root"/packages/*/PKGBUILD; do
  (
    source "$pb"
    i=0
    for u in "${source[@]}"; do
      h=${sha256sums[$((i++))]}; case $u in *.rpm) ;; *) continue;; esac
      f=$dir/${u##*/}; [ -f "$f" ] || curl -fsSL --retry 3 -o "$f" "$u"
      echo "$h  $f" | sha256sum --quiet -c -
      rpmkeys --dbpath "$db" -K "$f" | grep -q 'signatures OK' || { echo "BAD SIGNATURE $f" >&2; exit 1; }
      echo "ok ${f##*/}"
    done
  )
done
