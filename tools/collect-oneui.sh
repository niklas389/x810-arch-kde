#!/bin/bash
# SPDX-License-Identifier: MIT
# Collect, read-only, what the Linux port wants to know from a running One UI:
# how Samsung's own software drives the hardware. Needs adb and root (Magisk);
# nothing is written to the tablet except temporary files in /data/local/tmp.
#
#   tools/collect-oneui.sh base      any time after boot
#   tools/collect-oneui.sh audio     while music plays on the speakers (~50 %)
#   tools/collect-oneui.sh monitor-arm   then move the cable to the monitor, wait
#                                        for the picture plus half a minute, and
#                                        plug the tablet back into the computer
#   tools/collect-oneui.sh monitor       afterwards: fetch what was recorded
#     (the monitor takes the only USB-C port, so a recorder on the tablet
#     itself reads the state while the picture is shown)
#   tools/collect-oneui.sh gps       after a maps app has a position fix
#   tools/collect-oneui.sh camera    while the camera app shows the rear camera
#   tools/collect-oneui.sh display   any time, screen on, at a normal brightness
#
# Output: device/oneui-<date>/<step>/ (ignored by git: it holds serial numbers
# and Samsung's files, never commit it).
set -u
step=${1:?usage: collect-oneui.sh base|audio|monitor-arm|monitor|gps|camera|display}
repo=$(cd "$(dirname "$0")/.." && pwd)
out="$repo/device/oneui-$(date +%F)/$step"
mkdir -p "$out"

[ "$(adb get-state 2>/dev/null)" = device ] || { echo "no tablet in adb (Android) mode" >&2; exit 1; }
case "$(adb shell getprop ro.product.device | tr -d '\r')" in gts9p|gts9pwifi) ;; *) false ;; esac || { echo "not the SM-X810" >&2; exit 1; }
adb shell su -c id 2>/dev/null | grep -q 'uid=0' || { echo "no root: allow the shell in Magisk" >&2; exit 1; }

# run NAME COMMAND...: output of a root shell command into $out/NAME
run() {
  local name=$1; shift
  adb shell su -c "'$*'" > "$out/$name" 2>&1 || echo "  ($name: exit $?)"
}
# pull NAME PATH...: tar of files that only root can read
pull() {
  local name=$1; shift
  # One string: adb exec-out hands separate words to the tablet unquoted.
  adb exec-out "su -c 'tar -chf - $* 2>/dev/null'" > "$out/$name.tar" || echo "  ($name: exit $?)"
  tar -tf "$out/$name.tar" >/dev/null 2>&1 || echo "  ($name.tar: not a tar archive)"
}

run dmesg.txt dmesg
adb logcat -d -b all > "$out/logcat.txt" 2>&1

case $step in
base)
  run getprop.txt getprop
  run cmdline.txt cat /proc/cmdline
  adb exec-out su -c 'cat /sys/firmware/fdt' > "$out/live.dtb"
  adb exec-out su -c 'cat /proc/config.gz' > "$out/config.gz"
  for f in interrupts iomem modules meminfo cpuinfo; do run "proc-$f.txt" cat /proc/$f; done
  run lsmod.txt lsmod
  run gpio.txt cat /sys/kernel/debug/gpio
  run pinmux.txt 'cat /sys/kernel/debug/pinctrl/*/pinmux-pins'
  run clk.txt cat /sys/kernel/debug/clk/clk_summary
  run regulators.txt cat /sys/kernel/debug/regulator/regulator_summary
  run thermal.txt 'for z in /sys/class/thermal/thermal_zone*; do echo "$(cat $z/type) $(cat $z/temp)"; done'
  run power-supply.txt 'for p in /sys/class/power_supply/*; do echo "== $p"; cat $p/uevent; done'
  # The fingerprint reader's optical data for this tablet (egoptbds.dat), which
  # One UI keeps in its own data: only read here.  Upstream's Linux stack
  # falls back to a file from another S9+ without it (galaxy-companion 1.1.0).
  run fingerprint-meta.txt 'ls -laR /data/vendor/biometrics 2>&1; sha256sum /data/vendor/biometrics/meta/* 2>&1'
  pull fingerprint-meta '$(ls -d /data/vendor/biometrics/meta 2>/dev/null)'
  # Memory as One UI sees it, to compare with Linux (10.3 GiB usable).
  run meminfo.txt 'cat /proc/meminfo; echo; cat /proc/iomem'
  # Battery health as Samsung reports it, to compare with what the SM5714 fuel
  # gauge holds (docs/STATUS.md 2026-12-24): its own health figure, cycle
  # count and capacity.  Read-only; /efs is never written.
  run battery-health.txt 'for f in fg_asoc fg_full_voltage battery_cycle batt_asoc fg_cycle fg_full_capacity fg_capacity batt_full_capacity soh; do for d in /sys/class/power_supply/battery /sys/class/power_supply/sm5714-fuelgauge /sys/class/power_supply/sec-fuelgauge; do [ -r $d/$f ] && echo "$d/$f: $(cat $d/$f)"; done; done; ls /sys/class/power_supply/battery/; for f in /efs/FactoryApp/asoc /efs/FactoryApp/batt_discharge_level /efs/FactoryApp/batt_full_status_usage /efs/FactoryApp/cisd_data; do [ -r $f ] && echo "$f: $(head -c 300 $f)"; done; dumpsys battery'
  run input.txt getevent -pl
  run sensors.txt dumpsys sensorservice
  run display.txt dumpsys display
  run surfaceflinger.txt dumpsys SurfaceFlinger
  run power.txt dumpsys power
  run suspend-stats.txt 'cat /sys/power/suspend_stats/* /sys/kernel/debug/suspend_stats'
  run wakeup-sources.txt cat /sys/kernel/debug/wakeup_sources
  run usb.txt dumpsys usb
  run wifi.txt dumpsys wifi
  run bluetooth.txt dumpsys bluetooth_manager
  run battery.txt dumpsys battery
  run packages-audio.txt 'pm list packages -f | grep -iE "sound|dolby|audio"'
  # Samsung's audio, GPS, sensor and display configuration (its own files).
  pull vendor-etc /vendor/etc/audio /vendor/etc/audio*.xml /vendor/etc/mixer*.xml \
       /vendor/etc/SoundBoosterParam.txt /vendor/etc/gps*.conf /vendor/etc/gnss \
       /vendor/etc/sensors /vendor/etc/dolby /vendor/etc/audconf
  run data-snd.txt 'ls -laR /data/snd /data/vendor/audio /efs/cirrus_cal 2>&1'
  ;;
audio)
  # Which SoundBooster mode and table are live, and the mixer state behind it.
  run audio-flinger.txt dumpsys media.audio_flinger
  run audio-policy.txt dumpsys media.audio_policy
  run audio.txt dumpsys audio
  run effects.txt 'dumpsys media.audio_flinger | grep -iE -A6 "effect|soundbooster|dolby|soundalive"'
  run tinymix.txt 'tinymix 2>&1 || /vendor/bin/tinymix 2>&1'
  run asound.txt 'cat /proc/asound/cards /proc/asound/pcm; for f in /proc/asound/card*/pcm*p/sub0/hw_params; do echo "== $f"; cat $f; done'
  run data-snd.txt 'ls -laR /data/snd 2>&1; cat /data/snd/*.txt 2>&1'
  grep -iE 'soundbooster|soundalive|dolby|cs35l|cirrus|audio_hw' "$out/logcat.txt" > "$out/logcat-audio.txt"
  ;;
monitor-arm)
  # A root shell script on the tablet: waits for DisplayPort to report a
  # monitor, lets the picture settle, then writes everything into
  # /data/local/tmp/x810-monitor.  Read-only apart from that directory.
  rmdir "$out" 2>/dev/null || rm -rf "$out"
  cat > /tmp/x810-monitor-rec.$$ <<'REC'
#!/system/bin/sh
o=/data/local/tmp/x810-monitor; rm -rf $o; mkdir -p $o; cd $o
# The kernel log only holds the last 40 s on One UI: follow it from now on.
dmesg -w > dmesg-follow.txt 2>&1 &
follow=$!
dp() { cat /sys/class/drm/card*-DP-*/status 2>/dev/null | grep -qx connected; }
n=0; while ! dp && [ $n -lt 900 ]; do sleep 1; n=$((n+1)); done
echo "waited $n s; connected: $(dp && echo yes || echo no)" > state.txt
sleep 12
dumpsys usb > usb.txt 2>&1
dumpsys display > display.txt 2>&1
dumpsys SurfaceFlinger > surfaceflinger.txt 2>&1
for f in $(find /sys/class/typec/ -maxdepth 3 -type f 2>/dev/null); do echo "$f: $(cat $f 2>/dev/null)"; done > typec.txt
for p in /sys/class/typec/*; do echo "== $p -> $(readlink -f $p)"; for f in $(find $(readlink -f $p)/ -maxdepth 2 -type f 2>/dev/null); do echo "$f: $(cat $f 2>/dev/null | head -c 300)"; done; done > typec-devices.txt
for p in /sys/class/dual_role_usb/*; do cat $p/uevent; done > dual-role.txt 2>&1
for f in $(find /sys/class/dp_sec/ /sys/class/sec/switch/ -maxdepth 2 -type f 2>/dev/null); do echo "$f: $(cat $f 2>/dev/null)"; done > secdp.txt
for c in /sys/class/drm/card*-*; do echo "$c $(cat $c/status) enabled=$(cat $c/enabled) modes: $(cat $c/modes | head -40 | tr '\n' ' ')"; done > drm.txt
cat /sys/class/drm/card*-DP-*/edid 2>/dev/null | head -c 1024 > edid.bin
for p in /sys/class/power_supply/*; do echo "== $p"; cat $p/uevent; done > power-supply.txt 2>&1
dmesg > dmesg.txt 2>&1
logcat -d -b all > logcat.txt 2>&1
date > done.txt
# keep following until the cable is back on the computer, ten minutes at most
n=0; while dp && [ $n -lt 600 ]; do sleep 1; n=$((n+1)); done; sleep 5
kill $follow
date > finished.txt
REC
  adb push /tmp/x810-monitor-rec.$$ /data/local/tmp/x810-monitor-rec.sh >/dev/null; rm -f /tmp/x810-monitor-rec.$$
  adb shell su -c "'rm -rf /data/local/tmp/x810-monitor; setsid nohup sh /data/local/tmp/x810-monitor-rec.sh >/dev/null 2>&1 &'"
  sleep 1
  adb shell su -c "'pgrep -f x810-monitor-rec.sh >/dev/null'" && echo "recorder armed: move the cable to the monitor now" || { echo "recorder did not start" >&2; exit 1; }
  exit 0
  ;;
monitor)
  # How One UI gets a picture: power roles, alt mode steps, link and mode.
  # Recorded on the tablet by monitor-arm while the monitor was attached.
  adb shell su -c "'cat /data/local/tmp/x810-monitor/done.txt'" 2>/dev/null | grep -q . || echo "  (no finished recording on the tablet: only the logs of now are fetched)"
  # Keep the logs of this moment too: they still hold earlier attachments.
  mv "$out/dmesg.txt" "$out/dmesg-now.txt"; mv "$out/logcat.txt" "$out/logcat-now.txt"
  adb exec-out "su -c 'cd /data/local/tmp && tar -cf - x810-monitor 2>/dev/null'" | tar -xf - -C "$out" --strip-components 1 2>/dev/null || true
  for f in dmesg logcat; do [ -f "$out/$f.txt" ] || cp "$out/$f-now.txt" "$out/$f.txt"; done
  [ -s "$out/dmesg-follow.txt" ] && src="$out/dmesg-follow.txt" || src="$out/dmesg.txt"
  grep -iE 'displayport|secdp|msm-dp|dp_|usbpd|ccic|pdic|typec|pr_swap|hpd|edid|sm5714|pd_noti|manager_notifier' "$src" > "$out/dmesg-dp.txt"
  ;;
gps)
  run location.txt dumpsys location
  run gnss.txt 'dumpsys location | grep -iE -A20 "gnss"'
  grep -iE 'gnss|gps|LocSvc|loc_' "$out/logcat.txt" > "$out/logcat-gps.txt"
  ;;
camera)
  # Lens actuator and focus behaviour of the rear main camera.
  run camera.txt dumpsys media.camera
  grep -iE 'actuator|focus|af_|ois|hi1337|hi847' "$out/dmesg.txt" > "$out/dmesg-camera.txt"
  grep -iE 'actuator|focus|ois' "$out/logcat.txt" > "$out/logcat-camera.txt"
  ;;
display)
  # What One UI knows about this panel and does to its colours: the panel's
  # own identity and factory white point, Samsung's colour engine (mDNIe)
  # with the mode in use, brightness handling, calibration files in /efs
  # (read, never written), and the radius of the rounded screen corners.
  # Named files only: several others in /sys/class/lcd/panel run a panel
  # self-test when they are read (gct, mafpc_test, gamma_check, brightdot...).
  run lcd.txt 'cd /sys/class/lcd/panel && for f in lcd_type window_type cell_id octa_id manufacture_code manufacture_date SVC_OCTA SVC_OCTA_CHIPID SVC_OCTA_DDI_CHIPID window_color temperature lux vrr vrr_lfd irc_mode alpm brt_avg actual_mask_brightness mask_brightness night_dim siop_enable adaptive_control power_reduce dynamic_freq; do echo "$f: $(cat $f 2>&1 | head -c 600)"; done; for b in /sys/class/backlight/panel /sys/class/backlight/panel0-backlight; do for f in brightness actual_brightness max_brightness bl_power; do echo "$b/$f: $(cat $b/$f 2>&1)"; done; done'
  run mdnie.txt 'cd /sys/class/mdnie/mdnie && for f in *; do [ -f $f ] && [ -r $f ] && echo "== $f: $(cat $f 2>&1 | head -c 6000)"; done'
  run panel-debugfs.txt 'for d in /sys/kernel/debug/dsi_samsung_panel* /sys/kernel/debug/ss_dsi* /sys/kernel/debug/panel*; do [ -e $d ] && find $d -maxdepth 2 -type f | head -200; done'
  run efs-display.txt 'ls -laR /efs 2>/dev/null | grep -iE "mdnie|lcd|octa|panel|gamma|hbm|color|colour|white|display|poc|elvss|irc|cell|^/efs"'
  pull efs-display '$(ls -d /efs/FactoryApp/*mdnie* /efs/FactoryApp/*lcd* /efs/FactoryApp/*octa* /efs/FactoryApp/*hbm* /efs/FactoryApp/*color* /efs/FactoryApp/*gamma* /efs/FactoryApp/*poc* /efs/lcd /efs/etc/poc* 2>/dev/null)'
  run settings.txt 'for k in screen_mode_setting screen_mode_automatic_setting sec_display_preset_index sec_display_temperature_red sec_display_temperature_green sec_display_temperature_blue blue_light_filter screen_brightness screen_brightness_mode; do echo "$k=$(settings get system $k)"; done; settings list system | grep -iE "display|screen|color|colour|mdnie|hdr|white"; settings list secure | grep -iE "display|color|colour|night|accessibility_display"'
  run props.txt 'getprop | grep -iE "lcd|panel|mdnie|display|hdr|color|sf\\.|refresh|round"'
  run color-display.txt dumpsys color_display
  run display.txt dumpsys display
  run surfaceflinger.txt dumpsys SurfaceFlinger
  run corners.txt 'dumpsys display | grep -iE "roundedcorner|cutout|mBaseDisplay|density"; wm size; wm density; cmd overlay list | grep -iE "round|corner|cutout"'
  run vendor-display-files.txt 'find /vendor/etc /product/etc /system/etc /odm/etc -iname "*mdnie*" -o -iname "*displayconfig*" -o -iname "*display_*.xml" -o -iname "*color*mode*" -o -iname "*qdcm*" -o -iname "*.icc" -o -iname "*.icm" 2>/dev/null'
  pull vendor-display '$(find /vendor/etc /product/etc /odm/etc -iname "*mdnie*" -o -iname "*displayconfig*" -o -iname "*qdcm*" -o -iname "*.icc" -o -iname "*.icm" 2>/dev/null)'
  grep -iE 'mdnie|ss_dsi|ss_panel|samsung_panel|ana38407|brightness|gamma|elvss|octa|cell.id|color.coord|mtp|hbm|vrr' "$out/dmesg.txt" > "$out/dmesg-display.txt"
  ;;
*)
  echo "unknown step: $step" >&2; exit 2 ;;
esac

find "$out" -type f -size 0 -delete
echo "$step: $(find "$out" -type f | wc -l) files in ${out#"$repo"/}"
