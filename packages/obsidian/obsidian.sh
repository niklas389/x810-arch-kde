#!/bin/sh
# SPDX-License-Identifier: MIT
# Obsidian as a Wayland program that asks the compositor for its on-screen
# keyboard (text-input-v3).  More switches, one per line, may be put in
# ~/.config/obsidian/user-flags.conf.
flags=
conf=${XDG_CONFIG_HOME:-$HOME/.config}/obsidian/user-flags.conf
[ ! -r "$conf" ] || flags=$(grep -v '^[[:space:]]*\(#\|$\)' "$conf" | tr '\n' ' ')
# shellcheck disable=SC2086
exec /opt/obsidian/obsidian --enable-wayland-ime --wayland-text-input-version=3 $flags "$@"
