#!/bin/bash
# SPDX-License-Identifier: MIT
# Static checks of a built root filesystem; run on aarch64 (or with qemu-user).
set -uo pipefail
new=${1:?ROOTFS}; bad=0
err() { echo "FAIL $*"; bad=1; }
inroot() { chroot "$new" /usr/bin/env -i PATH=/usr/bin LANG=C.UTF-8 "$@"; }
[ -x "$new/usr/lib/systemd/systemd" ] || err "no systemd where the initramfs expects it"
k=("$new"/usr/lib/modules/*/); [ ${#k[@]} = 1 ] || err "expected one kernel, got ${k[*]}"
(cd "${k[0]}/android" && sha256sum --quiet -c SHA256SUMS) || err "boot set hashes"
grep -q '^LABEL=ARCH_X810 / ext4' "$new/etc/fstab" || err fstab
# The kernel's command line, the image (tools/make-install-zip.sh) and the
# first boot's grow of the file system name the same label.
grep -q '^ufs_label=ARCH_X810$' "$new/usr/libexec/ubuntu-gts9u-grow-rootfs" || err "grow-rootfs label"
[ "$(dd if="${k[0]}/android/vendor_boot.img" bs=1 skip=28 count=2048 2>/dev/null | tr '\0 ' '\n\n' | sed -n 's/^root=LABEL=//p')" = ARCH_X810 ] || err "root label on the kernel command line"
while read -r u; do [ -e "$new/usr/lib/systemd/system/$u" ] || err "preset unit missing: $u"
done < <(sed -n 's/^enable //p' "$new"/usr/lib/systemd/system-preset/80-gts9p*.preset)
# Every binary of the repackaged Fedora builds must link against Arch.
n=0
while IFS= read -r f; do
  file=$new$f; [ -f "$file" ] && [ ! -L "$file" ] || continue
  [ "$(head -c4 "$file" | tr -d '\0')" = $'\x7fELF' ] || continue
  case $f in *.ko|/usr/lib/ubuntu-gts9u/fingerprint/*|/usr/lib/firmware/*) continue;; esac # kernel / Android ABI
  r=$(inroot ldd -r "$f" 2>&1); n=$((n+1))
  echo "$r" | grep -qE 'not found|undefined symbol|version .* not' && { err "$f"; echo "$r" | grep -E 'not found|undefined|version' | head -5; }
done < <(inroot pacman -Qlq gts9p-sensors gts9p-fingerprint gts9p-camera gts9p-device gts9p-speaker-dsp qrtr rmtfs tqftpserv lv2-bankstown | sort -u)
echo "linked: $n ELF files checked"
# The pen's hover circle is built for the image's KWin: KWin loads an effect
# only if its interface id ends in KWin's own version.
kv=$(sed -n 's/^#define KWIN_PLUGIN_VERSION_STRING "\(.*\)"/\1/p' "$new/usr/include/kwin/config-kwin.h")
[ -n "$kv" ] && grep -aq "org.kde.kwin.EffectPluginFactory$kv" "$new/usr/lib/qt6/plugins/kwin/effects/plugins/gts9p_pen_circle.so" ||
  err "the pen circle (gts9p-pen-cursor) is not built for KWin $kv"
# The S Pen's button reaches programs as a pen's second button (the right one).
[ "$(inroot kreadconfig6 --file kcminputrc --group ButtonRebinds --group TabletTool --group "Wacom EMR Digitizer" --key 331)" = "TabletToolButton,332" ] || err "S Pen button rebind"
# The speaker graph: its generator and its plugin (gts9p-speaker-dsp) name the
# same controls.  A made-up table that asks for nothing goes through the
# generator in the image; the tablet's own table is not in here.
flat=$new/tmp/x810-flat-table.txt
{ echo "S,1,2,0,1,1,1,1,1,0,1,1,0,0,0"
  for l in A B; do
    echo "${l}L,0,$(printf '0,%.0s' {1..73})-1,300"; echo "${l}LA,0,$(printf '0,%.0s' {1..39})0"; echo "${l}LH,0,0"
  done; } > "$flat"
inroot /usr/libexec/gts9p-speaker-tuning /tmp/x810-flat-table.txt /tmp/x810-flat.conf || err "speaker graph generator"
[ "$(grep -c 'type = ladspa plugin = "/usr/lib/ladspa/gts9p_speaker.so"' "$new/tmp/x810-flat.conf" 2>/dev/null)" = 2 ] || err "speaker graph without the plugin"
rm "$flat"; [ ! -e "$new/tmp/x810-flat.conf" ] || rm "$new/tmp/x810-flat.conf"
while IFS= read -r f; do
  i=$(head -1 "$new$f" | sed -n 's/^#! *\([^ ]*\).*/\1/p'); [ -z "$i" ] || [ -e "$new$i" ] || err "$f needs $i"
done < <(inroot pacman -Qlq gts9p-device galaxy-companion-gts9p linux-gts9p | grep -E '^/usr/(libexec|bin)/.+[^/]$')
inroot systemd-analyze verify $(cd "$new/usr/lib/systemd/system" && ls | grep -E 'gts9|galaxy-companion|hexagon|pd-mapper|rmtfs|tqftp' | grep -vE '@|\.d$') 2>&1 | grep -vE 'Failed to (check|open)|man page|Unit .* not found|^$' | head -20
for u in galaxy-companion-boot-capture galaxy-companion-charge-limit galaxy-companion-spen-pairing; do
  [ -L "$new/etc/systemd/system/multi-user.target.wants/$u.service" ] || err "$u.service is not enabled"
done
[ -L "$new/etc/systemd/system/timers.target.wants/fstrim.timer" ] || err "fstrim.timer is not enabled (freed blocks are never told to the storage)"
# Ours: the panel recovery waits for Bluetooth, Bluetooth stops after the
# sessions, and the screen corners start with every graphical session.
[ -x "$new/usr/libexec/gts9p-wait-bluetooth" ] && [ -f "$new/usr/lib/systemd/system/ubuntu-gts9u-panel-coldboot-recover.service.d/20-gts9p-bluetooth.conf" ] || err "the panel recovery does not wait for Bluetooth"
[ ! -e "$new/etc/systemd/system/sleep.target.wants/gts9p-monitor-sleep.service" ] && [ ! -L "$new/etc/systemd/system/sleep.target.wants/gts9p-monitor-sleep.service" ] || err "the monitor sleep workaround of gts9p-device 1.0.982-12 is still enabled"
[ -f "$new/usr/lib/systemd/system/bluetooth.service.d/20-gts9p-stop-order.conf" ] || err "bluetooth.service stop order drop-in is missing"
[ -L "$new/usr/lib/systemd/user/graphical-session.target.wants/gts9p-screen-corners.service" ] && [ -x "$new/usr/bin/qml6" ] && [ -d "$new/usr/lib/qt6/qml/org/kde/layershell" ] || err "screen corners are not set up"
[ -L "$new/usr/lib/systemd/user/graphical-session.target.wants/gts9p-fingerprint-target.service" ] && [ -f "$new/usr/share/gts9p-fingerprint/animations/to-unlock.json" ] || err "the fingerprint target does not start"
[ -L "$new/usr/lib/systemd/user/graphical-session.target.wants/gts9p-app-freeze.service" ] && [ -x "$new/usr/libexec/gts9p-app-freeze" ] && [ -x "$new/usr/bin/ss" ] && [ -x "$new/usr/bin/pactl" ] || err "background apps are not paused"
[ "$(inroot env GTS9P_TARGET_BACKLIGHT=/none /usr/lib/gts9p-fingerprint-target/gts9p-fingerprint-target 2>&1)" = "this kernel does not darken the picture itself: no fingerprint target" ] || err "the fingerprint target does not run"
[ ! -e "$new/usr/libexec/galaxy-companion-fingerprint-overlay" ] || err "the old fingerprint overlay is in the image"
[ ! -e "$new/usr/bin/tuned-gui" ] && [ ! -e "$new/usr/share/applications/tuned-gui.desktop" ] || err "tuned-gui is in the image"
for f in usr/bin/{qv4l2,qvidcap,vkcube,vkcubepp,lstopo} usr/share/applications/{assistant,designer,linguist,qdbusviewer}.desktop; do
  [ ! -e "$new/$f" ] || err "$f is in the image"
done
# Boot splash: the programs, the link to the tablet's own wordmarks, the option.
[ -x "$new/usr/bin/plymouthd" ] && [ -L "$new/usr/share/plymouth/themes/spinner/bgrt-fallback.png" ] &&
  [ -f "$new/usr/share/plymouth/themes/gts9p/throbber-0001.png" ] && grep -q "^Theme=gts9p" "$new/etc/plymouth/plymouthd.conf" &&
  [ -f "$new/usr/lib/systemd/system/plymouth-quit.service.d/10-gts9p.conf" ] || err "the boot splash is not set up"
[ -x "$new/usr/bin/tuned-ppd" ] || [ -x "$new/usr/sbin/tuned-ppd" ] || err "tuned-ppd is missing"
# Wi-Fi kept in sleep: the wake helper turns the display off through KWin, and
# NetworkManager is this repository's build (the connection stays up at wake).
grep -q 'kscreen-doctor --dpms off' "$new/usr/libexec/gts9p-wifi-wake" && [ -x "$new/usr/bin/kscreen-doctor" ] || err "gts9p-wifi-wake cannot turn the display off on Plasma"
grep -q 'kept its connection through sleep' "$new/usr/bin/NetworkManager" || err "NetworkManager is not the patched build (packages/networkmanager)"
# ffmpeg is this repository's build: Firefox, Qt Multimedia and mpv reach the
# tablet's video decoder through it (the text is of its last patch).
grep -q 'buffers are still with the user' "$new"/usr/lib/libavcodec.so.[0-9]* || err "ffmpeg is not the patched build (packages/ffmpeg)"
ls -d "$new"/var/lib/pacman/local/qqc2-desktop-style-[0-9]*.1 >/dev/null 2>&1 || err "qqc2-desktop-style is not the patched build (packages/qqc2-desktop-style)"
[ -x "$new/usr/libexec/gts9p-greeter-power-key" ] && [ -e "$new/usr/lib/systemd/system/multi-user.target.wants/gts9p-greeter-power-key.service" ] || err "the power key at the login screen always means sleep"
# File transfer over USB has the port, not the USB network for repairs.
[ -L "$new/etc/systemd/system/multi-user.target.wants/gts9p-usb-gadget.service" ] && [ "$(readlink "$new/etc/systemd/system/gts9p-usb-gadget.service")" != /dev/null ] || err "no file transfer over USB: gts9p-usb-gadget.service is off"
[ ! -L "$new/etc/systemd/system/multi-user.target.wants/x810-usb-net.service" ] || err "the USB network would take the port from file transfer"
[ -e "$new/usr/lib/systemd/user/graphical-session.target.wants/gts9p-mtp.path" ] && grep -q '^class Changes' "$new/usr/libexec/gts9p-usb-gadget" || err "the USB services would look for changes all the time"
[ -x "$new/usr/libexec/gts9p-gnss-assist" ] && [ -e "$new/usr/lib/systemd/system/multi-user.target.wants/gts9p-gnss-assist.path" ] && grep -q '^class Assist' "$new/usr/libexec/gts9p-gnssd" || err "GPS gets no time and no orbits"
grep -q '^RequiredForOnline=no' "$new/usr/lib/systemd/network/50-x810-usb.network.d/10-gts9p-online.conf" || err "without a computer attached timesyncd would take the tablet for offline"
[ -x "$new/usr/libexec/gts9p-still-rate" ] && [ -e "$new/usr/lib/systemd/system/multi-user.target.wants/gts9p-still-rate.service" ] || err "the choice for the screen's 60 Hz is not applied at the start"
grep -q 'av1_v4l2m2m' "$new"/usr/lib/libavcodec.so.[0-9]* || err "ffmpeg has no V4L2 decoder for AV1"
grep -q 'the decoder has stopped without a frame' "$new"/usr/lib/libavcodec.so.[0-9]* || err "ffmpeg is older than 2:9.1-4.2 (the end of a stream)"
[ ! -e "$new/usr/lib/systemd/user/galaxy-companion-idle-refresh.service" ] || err "the Mutter-only idle refresh service is in the image"
# Kernel 7.4.0-15 on: Landlock for pacman's whole download sandbox, the
# hypervisor's watchdog fed by systemd, the charge voltage that follows the
# battery's age.
grep -q '^CONFIG_SECURITY_LANDLOCK=y' "${k[0]}/config" && ! grep -q '^DisableSandbox' "$new/etc/pacman.conf" || err "pacman's sandbox: no Landlock in the kernel, or switched off in pacman.conf"
grep -q '^CONFIG_GUNYAH_WATCHDOG=y' "${k[0]}/config" && grep -q '^RuntimeWatchdogSec=30s' "$new/usr/lib/systemd/system.conf.d/10-gts9p-watchdog.conf" || err "the watchdog is not set up"
[ -L "$new/etc/systemd/system/multi-user.target.wants/gts9p-battery-age.service" ] && [ -x "$new/usr/bin/debugfs" ] || err "gts9p-battery-age.service is not enabled, or debugfs is missing"
inroot pacman -Dk || err "pacman dependency check"
[ $bad = 0 ] && echo "rootfs checks passed"; exit $bad
