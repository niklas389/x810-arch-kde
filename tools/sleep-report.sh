#!/bin/sh
# SPDX-License-Identifier: MIT
#
# What the tablet does in sleep.  Run on the tablet as root.
#
#   sleep-report.sh            sleep settings and the SoC's sleep counters
#   sleep-report.sh sleep N    sleep N seconds (RTC alarm, through systemd so
#                              the sleep hooks run), then show how long the
#                              SoC spent in each low-power state meanwhile
#
# The counters are Qualcomm's (qcom_stats, debugfs), in timer ticks:
#   aosd  the always-on subsystem slept: the deepest state of the SoC
#   cxsd  the main logic rail (CX) was collapsed
#   ddr   memory in self-refresh
#   adsp, adsp_island, cdsp, apss: those processors asleep
# A sleep that did not reach cxsd for nearly its whole length was not a real
# sleep for the battery.
set -u

STATS=/sys/kernel/debug/qcom_stats
HZ=19200000	# arch timer

[ "$(id -u)" = 0 ] || { echo "run as root" >&2; exit 1; }

val() { cat "$1" 2>/dev/null || echo '-'; }

# name count ticks
counters() {
	for c in aosd cxsd ddr apss adsp adsp_island cdsp; do
		[ -r "$STATS/$c" ] || continue
		awk -v n="$c" '/^Count:/{c=$2} /^Accumulated Duration:/{d=$3}
			END{print n, c+0, d+0}' "$STATS/$c"
	done
}

battery() {
	for b in /sys/class/power_supply/*; do
		[ "$(val "$b/type")" = Battery ] || continue
		printf 'battery %s: %s %% %s, %s uA, %s uV\n' "${b##*/}" \
			"$(val "$b/capacity")" "$(val "$b/status")" \
			"$(val "$b/current_now")" "$(val "$b/voltage_now")"
	done
}

settings() {
	echo "kernel $(uname -r), up $(cut -d' ' -f1 /proc/uptime) s"
	echo "mem_sleep: $(val /sys/power/mem_sleep)"
	echo "sleeps since boot: $(val /sys/power/suspend_stats/success) ok," \
		"$(val /sys/power/suspend_stats/fail) failed," \
		"last wake IRQ $(val /sys/power/pm_wakeup_irq)"
	echo "gts9p-sleep-power: $(systemctl is-active gts9p-sleep-power.service 2>/dev/null)," \
		"rpmhpd synced $(val /sys/bus/platform/devices/17a00000.rsc:power-controller/state_synced)"
	echo "Wi-Fi kept in sleep: $(/usr/libexec/gts9p-wifi-sleep status 2>/dev/null || echo '?')" \
		"(ath11k drv_sleep $(val /sys/module/ath11k/parameters/drv_sleep)," \
		"background_resume $(val /sys/module/ath11k/parameters/background_resume)," \
		"pcie drv_in_suspend $(val /sys/module/pcie_qcom/parameters/drv_in_suspend))"
	for phy in /sys/class/ieee80211/*; do
		[ -e "$phy" ] || continue
		echo "${phy##*/} $(iw phy "${phy##*/}" wowlan show 2>/dev/null | tr '\n' ' ')"
	done
	battery
}

case "${1:-}" in
'')
	settings
	[ -d "$STATS" ] || { echo "no $STATS (modprobe qcom_stats)"; exit 0; }
	counters | awk -v hz=$HZ '{printf "%-12s %6d times %10.1f s\n", $1, $2, $3/hz}'
	;;
sleep)
	n=${2:?seconds}
	[ -d "$STATS" ] || modprobe qcom_stats || exit 1
	before=$(mktemp) || exit 1
	ok=$(val /sys/power/suspend_stats/success)
	battery
	journalctl --sync 2>/dev/null
	counters > "$before"
	t0=$(date +%s)
	rtcwake -m no -s "$n" >/dev/null || exit 1
	systemctl suspend || exit 1
	# this loop does not run while the tablet sleeps
	i=0
	while [ "$(val /sys/power/suspend_stats/success)" = "$ok" ]; do
		sleep 1; i=$((i + 1))
		[ $i -lt $((n + 120)) ] || { echo "did not sleep"; break; }
	done
	sleep 2
	t1=$(date +%s)
	echo "asked for $n s, away $((t1 - t0)) s, wake IRQ $(val /sys/power/pm_wakeup_irq)"
	counters | awk -v hz=$HZ -v away=$((t1 - t0)) '
		NR == FNR { c[$1] = $2; d[$1] = $3; next }
		{ s = ($3 - d[$1]) / hz
		  printf "%-12s %+5d times %8.1f s (%3.0f %%)\n", $1, $2 - c[$1], s, 100 * s / away }
	' "$before" -
	rm -f "$before"
	battery
	;;
*)
	sed -n '3,9p' "$0" >&2
	exit 2
	;;
esac
