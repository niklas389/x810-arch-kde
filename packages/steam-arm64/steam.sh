#!/bin/bash
# SPDX-License-Identifier: MIT
# steam: start Valve's ARM64 Steam client (the build Valve makes for the Steam
# Frame).  Valve's own launcher on the Frame starts steamrtarm64/steam of a
# client that its system image brings along; here the first start fetches that
# client from Valve's update server (steam-arm64-fetch), after which the client
# downloads the rest and keeps itself up to date, as on every other system.
#
#   steam [client options or a steam:// address]
#
# Options that are always given are read from ~/.config/steam-arm64/flags.conf
# (one per line, # starts a comment).
set -u
if [ "$(id -u)" = 0 ]; then
	echo "steam: do not run the Steam client as root" >&2
	exit 1
fi
data=${XDG_DATA_HOME:-$HOME/.local/share}/Steam
client=$data/steamrtarm64

note() {	# the message on the terminal and, in a desktop session, in a window
	echo "steam: $*" >&2
	[ -z "${DISPLAY-}${WAYLAND_DISPLAY-}" ] || zenity --error --title=Steam --text="$*" 2>/dev/null || true
}

# The client and its scripts reach the Steam folder through these links.
mkdir -p "$HOME/.steam" "$data/logs" || { note "cannot create $data"; exit 1; }
for link in steam root; do
	[ -e "$HOME/.steam/$link" ] || ln -sfn "$data" "$HOME/.steam/$link"
done

if [ ! -x "$client/steam" ]; then
	if [ -n "${DISPLAY-}${WAYLAND_DISPLAY-}" ] && command -v zenity >/dev/null; then
		# zenity --progress reads a percentage per line; PROGRESS lines become those.
		/usr/lib/steam/steam-arm64-fetch "$data" 2>"$data/logs/steam-arm64-fetch.log" |
			sed -un 's/^PROGRESS //p' |
			zenity --progress --auto-close --no-cancel --title=Steam \
				--text="Downloading the Steam client from Valve (about 120 MB)…" 2>/dev/null
	else
		/usr/lib/steam/steam-arm64-fetch "$data" 2>&1 | tee "$data/logs/steam-arm64-fetch.log"
	fi
	if [ ! -x "$client/steam" ]; then
		note "The Steam client could not be downloaded. Details: $data/logs/steam-arm64-fetch.log"
		exit 1
	fi
fi

flags=()
conf=${XDG_CONFIG_HOME:-$HOME/.config}/steam-arm64/flags.conf
if [ -r "$conf" ]; then
	while IFS= read -r line; do
		line=${line%%#*}
		for word in $line; do flags+=("$word"); done
	done <"$conf"
fi

# The client is an X11 program: in a Wayland session it runs through Xwayland.
# Status 42 is its request to be started again, after it has updated itself.
cd "$client" || exit 1
while :; do
	./steam "${flags[@]}" "$@"
	rc=$?
	[ "$rc" = 42 ] || exit "$rc"
done
