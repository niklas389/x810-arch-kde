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

# The client and what it starts reach the Steam folder through these links,
# which Valve's steam.sh makes on x86: a game is started with
# ~/.steam/sdkarm64/steam-launch-wrapper.  The x86 folders of bin32 and bin64
# need not exist.
mkdir -p "$HOME/.steam" "$data/logs" || { note "cannot create $data"; exit 1; }
while read -r link folder; do
	ln -sfn "$data${folder:+/$folder}" "$HOME/.steam/$link"
done <<'LINKS'
steam
root
sdk32 linux32
sdk64 linux64
sdkarm64 linuxarm64
bin32 ubuntu12_32
bin64 ubuntu12_64
binarm64 steamrtarm64
LINKS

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

# Proton plays a game's videos with the FFmpeg of the x86 Steam client, which
# the ARM64 client does not bring.  Fetched in the background (12 MB), at the
# first start and again when a week has passed, in case Valve replaced them;
# a failure only leaves videos unplayed, so it is not reported.
codecs=$data/ubuntu12_32/.fetched-by-steam-arm64
if [ ! -e "$codecs" ] || [ -n "$(find "$codecs" -mtime +7 2>/dev/null)" ]; then
	/usr/lib/steam/steam-arm64-fetch --codecs "$data" >"$data/logs/steam-arm64-codecs.log" 2>&1 &
fi

flags=()
conf=${XDG_CONFIG_HOME:-$HOME/.config}/steam-arm64/flags.conf
if [ -r "$conf" ]; then
	while IFS= read -r line; do
		line=${line%%#*}
		for word in $line; do flags+=("$word"); done
	done <"$conf"
fi

# A game's video (through Proton, which converts the picture with OpenGL: zink
# on Turnip, all of it under FEX) stops after a few seconds here, and the game
# with it.  Without an OpenGL context for GStreamer the video is not played
# and the game goes on.  What the client is started with reaches its games.
# To try the videos again: GST_GL_PLATFORM=egl steam
export GST_GL_PLATFORM="${GST_GL_PLATFORM-none}"

# The client is an X11 program: in a Wayland session it runs through Xwayland.
# Status 42 is its request to be started again, after it has updated itself.
cd "$client" || exit 1
while :; do
	./steam "${flags[@]}" "$@"
	rc=$?
	[ "$rc" = 42 ] || exit "$rc"
done
