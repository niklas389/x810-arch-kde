# Kernel patch series for the SM-X810

249 patches on mainline Linux **v7.4** (commit
`87b69755cfd30f028f8f8822a7f1ea88036f7d88`). `series` lists them in order, by
topic. `tools/build-kernel-series.sh` applies them with `git am`, exact matches
only, checks that the result is tree
`a06dff456e524fddf02842dc1a45617cf388b34d`, and builds it with `../config`.

Each patch explains itself in its message. This page is the overview: where the
patches come from, what they are for and which switches they add. What has been
seen on the tablet is in [docs/STATUS.md](../../../docs/STATUS.md) and
[docs/log/](../../../docs/log/); measurements are in the messages.

| Group | Patches | Origin |
|---|---|---|
| 1. The port | 0001–0071 | [fedora-galaxy-tab-s9-plus](https://github.com/kat1ewolf/fedora-galaxy-tab-s9-plus) `aee26e6` |
| 2. For One UI 9 firmware | 0072–0073 | Ours |
| 3. The port's update | 0074–0082 | The same, `200e349` |
| 4. Fixes from Linux 7.5 | 0083–0096 | Mainline |
| 5. Qualcomm: USB and Wi-Fi | 0097–0100 | [kernel-topics](https://github.com/qualcomm-linux/kernel-topics) |
| 6. Iris video decoder | 0101–0135 | Mainline, the linux-media list, one of ours |
| 7. Display pipeline and panel | 0136–0138 | Ours |
| 8. Fingerprint mode | 0139–0144 | Ours |
| 9. The bootloader's picture | 0145–0150 | Ours |
| 10. Refresh rate, idle, frame pacing | 0151–0154 | Ours |
| 11. DisplayPort, USB-C, USB | 0155–0166 | Ours |
| 12. Wi-Fi link in sleep | 0167–0170 | Ours |
| 13. Bluetooth port and sound | 0171–0180 | Ours |
| 14. Storage and encryption | 0181–0183 | Ours |
| 15. Battery, pen, watchdog | 0184–0187 | Ours |
| 16. Device tree | 0188–0193 | Ours |
| 17. Power | 0194–0249 | Ours; 0231 from linux-scsi, 0232 from linux-arm-msm, 0195 from [ROCKNIX](https://github.com/ROCKNIX/distribution), 0199 from the linux-phy list, 0213 to 0215 from linux-next |

The series was put in this order on 2026-12-31. Logs and documents written before
that use the old numbers: see [the table at the end](#old-numbers).

## 1 and 3. The port

The port has no kernel git tree; its script prepares one from Linux 7.2.9. That
tree was turned into commits in the script's order, one per patch (the subject is
the patch's name), driver and device tree, and rebased to v7.4. A commit that
needed more than new context says so in a paragraph starting `[x810, rebase to
v7.4:`. The patches are kept one to one, so that a new release of the port can be
compared.

Left out:

| What | Why |
|---|---|
| K250A bus driver | TrustZone owns that bus since One UI 8; the driver resets the tablet |
| Gunyah virtual machine manager (5 patches) | Its device exists only on the S9 Ultra |
| Ultra overlays, UFS PCS reset, IPCC summary mask | Act only on the S9 Ultra |
| `sleep_auto`, `sleep_off`, `sleep_lpm` of the regulators | Switches for measurements that were finished without a result |
| DisplayPort plug events held back until the first sleep | A monitor should work right after the start |
| Unpreparing the display's AHB clock while idle | Could deadlock; mainline's fix is 0083 |
| No state query in the sound card's probe | 0174 asks properly |
| Wi-Fi DRV while awake | An experiment the port does not use either |
| Seven changes that mainline has | `ufs-qcom-balance-lane-clocks`, `fastrpc-publish-after-session-init`, `lpass-va-macro-release-votes-when-idle` and its follow-up, `geni-serial-release-in-sleep`, `qcom-geni-cancel-before-abort`, `qcom-q6v5-mask-completed-handover-irq` |

Kept although this tablet makes little use of them: 0003 and 0004 (Samsung's
bootloader log), 0011 (WAKE# interrupt), 0030 (Wi-Fi reset time), 0053 (separate
GPU device) and 0020, 0021, 0026 (compute DSP). Each needs a test of its own
before it can go.

## 2. For One UI 9 firmware

0072 leaves what TrustZone uses to TrustZone: GPIO 64 and 65, channel 5 of
`dma-controller@800000` and `i2c@888000`, the bus of the secure element. Without
it the tablet resets. 0073 keeps the touchscreen's interrupt off during system
sleep.

## 4. Fixes from Linux 7.5

Mainline commits after v7.4 that repair something this tablet uses. They go when
the base moves to 7.5.

| Patch | Repairs |
|---|---|
| 0083 | Display clock stayed on in sleep, without the deadlock of the port's version |
| 0084 | Memory of the panel's commands was pinned again with every command |
| 0085 | A frame finished before it was counted kept the display busy |
| 0086–0091 | Audio DSP messages: use after free, length checks, answers during the probe |
| 0092 | A paused stream could stop the audio DSP until a restart |
| 0093 | Read past the end of a short Wi-Fi frame |
| 0094 | The PCIe driver looked for sleeping devices at the wake |
| 0095 | A regulator's mode was replaced by the one of the boot |
| 0096 | The table of `dm-inlinecrypt` could not be loaded again |

## 5. Qualcomm

Author and subject are Qualcomm's; `Origin:` names branch and commit, `[x810:`
says what differs. 0097 to 0099 keep USB working over sleep and with DisplayPort
(0099 needs `mode-switch`, see 0163); 0100 stops the Wi-Fi radio when a wake
fails.

## 6. The Iris video decoder

`UPSTREAM:` patches are mainline commits after v7.4. `FROMLIST:` patches are two
series from the linux-media list, taken whole: "Fix issues exposed during decoder
seek" v4 and "fix decoder firmware crashes and stalls" v2. With them seeking and
changes of the frame size work. 0135 is ours, for a seek during such a change.

## 7 to 10. Display

| Patch | What |
|---|---|
| 0136 | Leaves nothing of the panel in the pipeline when a monitor takes it over |
| 0137 | Keeps the display clock high enough for both displays |
| 0138 | A lowest brightness that can still be seen |
| 0139–0144 | The fingerprint mode raises the whole panel's brightness. The kernel darkens everything but a disc over the reader in the same frame, so nothing flashes ([background](../../../docs/FINGERPRINT-OVERLAY.md)) |
| 0145–0150 | The bootloader's picture stays until the first picture of Linux: memory, clocks, SMMU and panel are taken over as they are |
| 0151 | Clock and bus votes go only when the picture has been still for a while |
| 0152 | The panel's own 60 Hz drive at every brightness, 0.6 W less on a still picture |
| 0153 | A page flip is reported at the refresh that shows it |
| 0154 | Display commits run on a real-time thread |

Sources read for 0139 to 0144, without copying code: Qualcomm's display driver
(CodeLinaro, `display-kernel.lnx.5.15.r1-rel`) and Samsung's published kernel
source for the SM8550.

## 11 to 16. The rest

| Patch | What |
|---|---|
| 0155 | DisplayPort link stopped for system sleep |
| 0156, 0157 | USB-C: monitors that swap power roles; a cable present at the start |
| 0158–0162, 0164 | USB controller and PHY: no crash with a monitor, right mode after one |
| 0163, 0166 | USB devices and computers work after a monitor |
| 0165 | Redriver in its safe state for sleep; without it a monitor reset the tablet |
| 0167 | PCIe link and Wi-Fi chip off in sleep (`d3cold_in_suspend`) |
| 0168–0170 | "Stay connected" in sleep: the link survives and the SoC reaches its deepest state |
| 0171 | Bluetooth port keeps its interrupt around sleep |
| 0172, 0173 | Sound stopped for sleep, so that the SoC reaches its deepest state |
| 0174–0179 | Sound survives a restart of the audio DSP |
| 0180 | Two wrong reset values in the port's speaker protection (0035) |
| 0181, 0182, 0192 | Storage at full speed: clock of the crypto engine and link gear |
| 0183 | The encryption table shows where a key came from, not the key |
| 0184, 0185 | Battery: charge over a sleep; a charge voltage that can be lowered |
| 0186 | The pen digitiser is reset when it does not answer |
| 0187 | The hypervisor's watchdog |
| 0188, 0190 | 470 MiB and 43 MiB of reserved memory returned |
| 0189, 0191, 0193 | Place of the fingerprint reader; video decoder on; unused crypto engine off |
| 0194 | The UFS PHY gets its supply from the right rail, L1D, which goes off in sleep |
| 0195 | The graphics core is switched off between frames, as mainline does on the Adreno 741 and 750 |
| 0196 | The panel's own LDO goes off with the screen; it stayed on through every sleep |
| 0197 | The USB controller is on while a cable is plugged in and off without one, as in the stock system |
| 0198 | The Wi-Fi reception statistics are fetched 10 times a second when idle, not 100 |
| 0199–0201 | The USB/DisplayPort PHY goes off when neither USB nor DisplayPort uses it. Off switch: `on` in its `power/control` |
| 0202 | Charger and fuel gauge are read every 10 s without a cable, not every second |
| 0203, 0204 | The panel at 60 Hz while the picture hardly changes; off by default |
| 0205 | A lower clock for the display controller while frames move; off by default |
| 0206, 0207 | Off switch for 0195 and a trace event that shows whether it works |
| 0208, 0209 | `memlat-pmu`: memory clock from the counters of cache misses, as in the stock kernel. A module that nothing loads |
| 0210 | The DisplayPort controller goes off again after a monitor was used; it stayed on until the next start |
| 0211, 0212 | Several ways to change between the 120 and 60 Hz drive, to find one that does not show; off by default |
| 0213–0220 | Bluetooth's serial port off while Bluetooth is idle, woken by its RX line; off by default. 0213 to 0215 from linux-next |
| 0221–0227 | The Wi-Fi link handed to the co-processor also while awake, as the stock system does; off by default |
| 0228 | Bluetooth: the votes for the serial clock go with the power, or the port stays up after Bluetooth was off and on |
| 0229, 0230 | The change to the 60 Hz drive goes with a frame, and a table measured on the device corrects that drive's colours |
| 0231–0237 | Storage can let its power domains go while awake, with the link off only. 0231 and 0232 are fixes, 0235 prepares; the rest is off by default |
| 0238 | The change to the 60 Hz drive only from a brightness up, where it does not show |
| 0239 | Fingerprint mode: a colour table from user space (`fod_correction`) keeps the picture around the reader as it was. Without one nothing changes |
| 0240 | A warm battery (from 42 °C) is charged to 4.15 V only, a cool one (up to 15 °C) with 2.35 A at most and without the direct charger, as the stock system does |
| 0241 | Two of the stock system's panel settings, to measure what they save: `acl` and `elvss_temp`; off by default |
| 0242 | How bright the fingerprint reader is lit, as a parameter: the stock system uses more light on this panel |
| 0243 | The battery's full charge and cycles for Plasma, written by `gts9p-battery-health`; the gauge's second range for currents |
| 0244 | Fast charging with chargers that answer the kernel's questions about accessories with "not supported": that answer was taken for a refusal of the fast charging |
| 0245 | The fingerprint reader's place as the stock system has it, 4.6 mm further from the edge |
| 0246 | The direct charger's readings every second are no longer written to the kernel log |
| 0247 | The direct charger lowers the charger's voltage at the end of a charge instead of raising it, which heated its chip to 82.5 °C |
| 0248 | Touches are ignored while the S Pen is near, as the switch of the pen's driver says |
| 0249 | The GPU no longer waits a second for an answer it already had |

## Switches

Module parameters that change what the kernel does. "Set by" is empty if the
kernel's default is used.

| Parameter | Default | Set by | Meaning |
|---|---|---|---|
| `msm.cmd_flip_at_te` | Y | | 0153 |
| `msm.commit_thread` | Y | | 0154 |
| `msm.seamless_refresh` | N | `gts9p-device`: Y | Refresh rate changes without a dark picture |
| `msm.dpu_idle_release` | N | `gts9p-device`: Y | Release clock and bus votes on a still picture |
| `msm.dpu_idle_release_ms` | 60 | | How long it must be still |
| `msm.idle_refresh_ms` | 0 | | 0204: after how long without movement the panel goes to 60 Hz; 0 never |
| `msm.idle_refresh_leave_us` | 9000 | | 0229: when after the panel's sync the command back to 120 Hz is sent; -1 at any time |
| `msm.idle_refresh_lead` | 0 | | 0229: how many syncs the command is sent before its frame, to compare |
| `msm.dpu_clk_per_mixer` | N | | 0205 |
| `hci_uart.qca_idle_uart` | N | | 0219: Bluetooth's serial port off while both sides sleep |
| `qcom_ice.runtime_pm`, `phy_qcom_qmp_ufs.runtime_pm` | N | | 0234, 0236, command line only: the crypto engine and the storage PHY release their power domains |
| `ufs_qcom.hba_power_collapse`, `ufs_qcom.phy_power_collapse` | N | | 0233, 0237: the controller's domain, and the PHY's; with `rpm_lvl` 5 only |
| `ath11k.runtime_pm`, `pcie_qcom.drv_runtime` | N | | 0226, 0224: hand the Wi-Fi link over while awake; both, and `power/control` = `auto` for the Wi-Fi device and 1c00000.pcie |
| `msm.enable_ifpc` | Y | | Off switch for 0195, at boot only |
| `sm5714_battery.idle_poll_ms` | 10000 | | 0202; 1000 as before |
| `msm.dpu_dither` | 1 | | Dithering while the picture is darkened |
| `panel_samsung_ana38407.fod_dim` | N | `gts9p-device`: Y | Darkening for the fingerprint mode |
| `panel_samsung_ana38407.take_over` | Y | | Keep a panel that is already on |
| `panel_samsung_ana38407.min_brightness` | 12 | | Lowest brightness |
| `panel_samsung_ana38407.idle_min_brightness` | 170 | `gts9p-device`, by the owner's choice | 0238: lowest brightness for `msm.idle_refresh_ms`; 0 at any |
| `panel_samsung_ana38407.fod_level` | 1623 | | 0242: brightness register for the fingerprint light; the stock system has 1975 |
| `panel_samsung_ana38407.acl`, `panel_samsung_ana38407.elvss_temp` | not sent | | 0241, for measuring: current limit for bright pictures (stock: 1), panel temperature in °C. Undone by display off and on |
| `pcie_qcom.d3cold_in_suspend` | N | `gts9p-device`, if Wi-Fi is to be off in sleep | 0167 |
| `ath11k.ps_timeout_ms` | firmware's | `gts9p-device`: 500 | How long Wi-Fi stays awake after traffic |
| `stm_fts1ba90a.display_lowpower` | N | `gts9p-device`: Y | Touchscreen saves power while the display is off |

## Changing the series

The files are `git format-patch` output of a branch on v7.4:

    git format-patch --zero-commit --no-signature -N --full-index \
        -o packages/linux-gts9p/patches v7.4..BRANCH

The same branch always gives the same files. Apply the series with `git am`,
change the branch, delete the old `0*.patch`, export again, and update the names
and the `# tree:` line in `series` (`git rev-parse BRANCH^{tree}`) and the number
above. If the tree stays the same after folding or reordering, nothing was lost.

`../config` must be what `make olddefconfig` gives on this tree; the build stops
if it is not. How to try another base is in
[docs/BUILDING.md](../../../docs/BUILDING.md).

## Licence and provenance

Derivative works of Linux, GPL-2.0-only unless a file says otherwise; the device
tree sources are BSD-3-Clause. Where each driver and patch of the port comes from
is recorded in its `kernel/PROVENANCE.md`. Commits without a known author carry
the placeholder `port@fedora-galaxy-tab-s9-plus.invalid`.

`../modules/` holds what is built outside the kernel tree: `spss-irq` and the
port's patches for v4l2loopback.

## Old numbers

For logs and documents written before 2026-12-31, when the series had 209
patches.

| Old | New | Old | New | Old | New |
|---|---|---|---|---|---|
| 0001–0002 | 0001–0002 | 0109 | 0162 | 0142–0143 | 0165–0166 |
| 0003–0007 | left out | 0110–0111 | 0188 | 0144–0145 | 0172–0173 |
| 0008–0011 | 0003–0006 | 0112 | 0138 | 0146 | 0168 |
| 0012–0014 | left out | 0113 | 0188 | 0147 | 0184 |
| 0015–0024 | 0007–0016 | 0114–0116 | 0139–0141 | 0148–0149 | 0169–0170 |
| 0025 | left out | 0117–0118 | 0143–0144 | 0150 | 0191 |
| 0026–0028 | 0017–0019 | 0119 | 0189 | 0151 | 0089 |
| 0029 | left out | 0120 | 0145 | 0152–0157 | 0174–0179 |
| 0030–0047 | 0020–0037 | 0121 | 0190 | 0158 | 0186 |
| 0048 | left out | 0122–0123 | 0144 | 0159 | 0185 |
| 0049–0050 | 0038–0039 | 0124 | 0142 | 0160 | 0187 |
| 0051 | 0083 | 0125–0126 | 0144 | 0161–0195 | 0101–0135 |
| 0052–0083 | 0040–0071 | 0127–0128 | 0140–0141 | 0196 | 0151 |
| 0084–0085 | left out | 0129 | 0144 | 0197–0198 | 0192–0193 |
| 0086–0087 | 0072–0073 | 0130 | 0171 | 0199–0200 | 0181–0182 |
| 0088–0091 | 0097–0100 | 0131–0133 | 0146–0148 | 0201–0203 | left out |
| 0092 | 0156 | 0134 | 0167 | 0204 | 0152 |
| 0093 | 0136 | 0135 | 0150 | 0205 | left out |
| 0094–0095 | 0074–0075 | 0136 | 0149 | 0206 | 0152 |
| 0096 | 0174 | 0137–0138 | 0163–0164 | 0207 | 0183 |
| 0097–0103 | 0076–0082 | 0139 | 0155 | 0208–0209 | 0153–0154 |
| 0104–0107 | 0158–0161 | 0140 | 0070 |  |  |
| 0108 | 0157 | 0141 | 0137 |  |  |
