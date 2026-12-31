# Kernel patch series for the SM-X810

Base: mainline Linux **v7.4**, commit `87b69755cfd30f028f8f8822a7f1ea88036f7d88`
(signed tag object `bff023e2cc93e997327b43f4526eafbdf1b62eb8`,
git.kernel.org/pub/scm/linux/kernel/git/torvalds/linux.git).

`series` lists the patches in order. `tools/build-kernel-series.sh` applies
them with `git am` (exact match only) and builds with `../config`. The series
gives tree `310de12930e76595b13d78a980c307efa1431768`; the script checks that.

What has run on the tablet is recorded in docs/STATUS.md.

## The groups

| Patches | What | Origin |
|---|---|---|
| 0001–0085 | The port | kat1ewolf/fedora-galaxy-tab-s9-plus, commit aee26e6 (kernel release 931) |
| 0086–0087 | Ours: leave the K250A bus to TrustZone, in the device tree source; touchscreen IRQ off during system sleep | this repository |
| 0088–0091 | Qualcomm fixes not in mainline v7.4 | github.com/qualcomm-linux/kernel-topics |
| 0092 | Ours: USB-C controller signals SinkTxOK (monitors that swap power roles) | this repository |
| 0093 | Ours: display pipeline cleaned up when the panel is switched off (monitor as the only display) | this repository |
| 0104–0109 | Ours: USB controller runtime suspend: no NULL HCD in the USB controller's runtime suspend (crash with a monitor attached) | this repository |
| 0110–0111, 0113 | Ours: memory: drop the uH regions the bootloader adds itself; return about 300 MiB of unused virtual-machine and tag regions and the 173 MiB ramdump region | this repository |
| 0112 | Ours: a visible lowest panel brightness (`min_brightness`) | this repository |
| 0114–0119 | Ours: the fingerprint mode's darkening in the kernel, in the frame of the panel's high brightness (`fod_dim`, off by default); 0117 also changes how `fod_mode` 0 ends without it | this repository |
| 0120–0121 | Ours: the 43 MiB of the bootloader's splash picture: the region stays reserved until msm has taken the display over and is then freed (`memory-region` on the MDSS node).  On the tablet with the whole series since |
| 0122–0123 | Ours: `fod_dim` after the first reads on the tablet: the fingerprint mode's commands in Samsung's order, and the 35 ms before the panel fades again on the way out. On the tablet with the whole series since | this repository |
| 0124–0125 | Ours: `fod_dim`: the 8 bpc output dithered while the picture is darkened (`msm.dpu_dither`, 1 by default), and the darkening computed for this panel's 557 cd/m² in the fingerprint mode (the 634 was the Ultra's panel). On the tablet with the whole series since | this repository |
| 0126–0129 | Ours: `fod_dim`: a darkening curve of this panel's own, fitted by eye on the tablet, and a round light instead of the reader's rectangle (`fod_dim_round`, on by default). On the tablet since 2026-12-25, confirmed by the owner | this repository |
| 0130 | Ours: serial: qcom-geni: an interrupt between "suspended" and the port's shutdown is handled, not refused; refused, the kernel switched the Bluetooth UART's interrupt off until the next boot. Fit for upstream. On the tablet since 2026-12-25; 30 of 30 timed sleeps without the fault | this repository |
| 0131 | Ours: the bootloader's picture is copied into the console's framebuffer and shown again at once, the panel held in reset meanwhile (no static, no white flash); with `FRAMEBUFFER_CONSOLE_DEFERRED_TAKEOVER`. On the tablet with 0132: the picture comes back after a dark gap, with some static | this repository |
| 0132 | Ours: the panel is switched on with the second frame, not before the first (noise in its memory), as Samsung's `samsung,delayed-display-on`; new `drm_panel_funcs.frame_sent`. On the tablet since 2026-12-26 (r18) | this repository |
| 0133 | Ours: the panel's link is parked (ULPS) after the bootloader's last frame; the panel driver then keeps a panel that is still awake as it is (`take_over`, on by default) and sets up one that is not. Without 0135 the panel was found asleep (r20) | this repository |
| 0134 | Ours: SM8550's PCIe port no longer claims hot-plug, and `pcie_qcom.d3cold_in_suspend` (off by default) switches link and Wi-Fi chip off in sleep. Works on the tablet (one timed sleep) | this repository |
| 0135 | Ours: the bootloader's picture stays readable through the SMMU until the display driver takes over (Samsung: `qcom,handoff-smrs`). On the tablet since 2026-12-26 (r22) | this repository |
| 0136 | Ours: the display clocks are not switched to 19.2 MHz when their driver registers them, which froze the bootloader's picture. Works on the tablet (r23): with 0131-0135 the logo stays until Linux takes over | this repository |
| 0137 | Ours: `mode-switch` for the USB controller, without which 0090 does nothing: USB failed after a monitor was unplugged. On the tablet since 2026-12-26 (r24): the laptop's network works again after the monitor, a USB stick did not yet | this repository |
| 0138 | Ours: the USB PHY leaves DP-only mode as soon as DisplayPort has stopped; it stayed there and a USB stick after a monitor failed. Works on the tablet (r27): the stick is mounted after a monitor | this repository |
| 0139 | Ours: the DisplayPort link is stopped for system sleep and plug events wait until the resume. Needed for sleeps in which the monitor goes to standby: without it (r30) the monitor stayed dark after 60 s sleeps, three of three, and one more reset the tablet; with it (r29, r31) the picture came back after 60, 60 and 180 s. Does not cure the reset in every sleep, that is 0142 | this repository |
| 0140 | Ours: a monitor is accepted right after boot, without upstream's wait for the first sleep (0048). Works on the tablet (r25) | this repository |
| 0141 | Ours: 0097 no longer lowers the display clock below what another display needs; with both screens on a 4K monitor turned solid blue. On the tablet since r27: clock stays at 514 MHz with both on | this repository |
| 0142 | Ours: the PS5169 redriver is put in its safe state for system sleep and programmed again at the resume. Cures the reset in every sleep with a monitor in DisplayPort mode. Works on the tablet (r31): 8 of 8 sleeps in CXSD, sound on, picture back each time | this repository |
| 0143 | Ours: the USB device controller is stopped and started after its PIPE clock was switched under it. A computer plugged in two to four seconds after a monitor charged the tablet but never saw it (two of two). On the tablet since 2026-12-27 (r32); the plug test with it is NOT done yet | this repository |
| 0144 | Ours: the audio DSP's graphs are stopped for system sleep. They ran on for any open stream and the SoC did not reach CX power collapse. Works on the tablet (r34) together with 0145: 17 of 17 sleeps in CXSD with a stream playing, stopped by an underrun, only prepared, just closed, or recording; streams go on after the wake | this repository |
| 0145 | Ours: the sound card is suspended for system sleep (`snd_soc_pm_ops`), which the machine driver did not do. See 0144 | this repository |
| 0146 | Ours: QRTR does not try to prepare its channels while the Wi-Fi chip is still powered down; ath11k's background resume (0018) calls it again. Removes two error lines at every wake. Works on the tablet (r34): no such line in 17 sleeps, Wi-Fi back after each | this repository |
| 0147 | Ours: the sm5714 gauge records its state of charge (1/256 %) and current when a system sleep starts and ends, in `last_sleep` of the device. For drain measurements without a meter. Works on the tablet (r35-r40); no measurement taken with it yet | this repository |
| 0148 | Ours: for a sleep with the Wi-Fi link handed to the ADSP ("stay connected") the mux of the PCIe pipe clock is held where it is. Gating the clock parked the mux on the reference clock under the running link, and the link was down at the wake: first connected sleep after 2 of 2 restarts (r35). Works on the tablet (r36-r40): link up after 41 of 41 connected sleeps, 10 of them the first after a restart; with the hold switched off in the same boot (r37) the next sleep lost it | this repository |
| 0149 | Ours: the controller's L1 substate timeout event is unmasked while the ADSP has the link. Masked, as the driver leaves it at boot, connected sleeps reached no CX power down at all (14 of 14) until an ordinary sleep had reset the controller. Works on the tablet (r40): 15 of 15 connected sleeps in CXSD for 98 % of the sleep or more, over 3 restarts | this repository |
| 0150 | Ours: the Iris video decoder is enabled in the tablet's device tree, with Samsung's firmware name (`qcom/vpu/vpu30_4v.mbn`, copied from the tablet's vendor partition by gts9p-device, not in any package). The config builds the driver and its clock controller in. Works on the tablet (r41-r43): H.264 and HEVC decode through V4L2, 2160p60 HEVC at under 1 % CPU, deep sleep still reached | this repository |
| 0151 | Ours: a GPR service gets its callback before its driver's probe, not after. The sound card can be bound inside q6apm's probe, which a restart of the ADSP always does, and the DSP's answer to the first command was dropped: no sound card until a reboot. See 0157 for the result | this repository |
| 0152 | Ours: q6apm's probe asks the DSP for its framework's state every 200 ms until it says ready (10 s at most). Right after a restart the DSP refuses commands for about 230 ms. At boot the first query is answered: the 5 s that 0096 removed the query for were the answer dropped by the bug 0151 fixes | this repository |
| 0153 | Ours: the clocks of the DSP's clock service (q6prm) are registered once and outlive the device that talks to the DSP. Their consumers (the LPASS macros, the LPI pin controller) held dead handles after a restart of the ADSP and went on to write registers without a clock, which reset the tablet (twice, r42). What is still prepared is requested again when the DSP is back | this repository |
| 0154 | Ours: the LPI pin controller writes its pins again after a restart of the ADSP, which resets them to inputs: the microphones recorded silence | this repository |
| 0155 | Ours: the VA macro asks for the high-pass filter's cut-off at every start of a decimator. The filter takes the register only on a request, the driver sent one only at the first capture after boot, and a restart of the ADSP resets the filter: every recording started with half a second of the microphones' DC step at full scale | this repository |
| 0156 | Ours: wm_adsp gives the controls of a loaded firmware to a new sound card. After the card was bound again the 378 firmware controls of the four speaker amplifiers were gone, the calibration state the Companion shows among them | this repository |
| 0157 | Ours: the headset jack is set up again when the card is bound again. 0151-0157 work on the tablet (r46): over 3 restarts of the ADSP the card is back each time with all 543 controls, playback runs, the microphones record without the step, the pins read as before, no error in the kernel log beyond those of a boot; 2 sleeps after them reached CXSD. A person has not listened yet | this repository |
| 0158 | Ours: the S Pen digitiser's supply is switched off and on once when its I2C controller times out at the first query, instead of 9 more queries of 1.3 s each that held up everything probed after it (a boot of 2026-12-27 stalled for 10 s that way; the retry after the supply had been off answered at once). Seen on the tablet with a kernel that pretends one timeout; a real one not again | this repository |
| 0159 | Ours: the battery's charge voltage can be read and lowered (`constant_charge_voltage`, 4.20 V to the rating; `constant_charge_voltage_max`), and the direct charger stops at the same voltage. For gts9p-battery-health, which lowers it with the pack's age as Samsung's kernel does. Reading and writing seen on the tablet (r47), a charge ending at a lowered voltage not | this repository |
| 0160 | Ours: mainline's Gunyah watchdog driver also binds to a `qcom,gh-watchdog` node, and the tablet's device tree has one. The tablet's hypervisor takes the watchdog calls but answers the UID query with another UUID, so the SCM driver registered no device. On the tablet (r47) an unfed watchdog resets it after 32 s while a core is busy; the hypervisor starts the count again when all cores idle | this repository |
| 0161–0194 | Not ours: fixes to the Iris video decoder driver. `UPSTREAM:` 0161 and 0165–0168 are mainline commits after v7.4 (the colour format kept over a restart, OPP votes released when power-on fails, the PAS id, a revert of the refusal of `open()` at the session limit, a runtime PM count). `FROMLIST:` 0162–0164 are "Fix issues exposed during decoder seek" v4 and 0169–0194 are "fix decoder firmware crashes and stalls" v2, both from the linux-media list and taken whole, also the parts for other chips (Gen1 firmware, Agatti). With them a stop and restart of the queues (a seek in GStreamer) resumes for VP9, AV1 and 2160p HEVC, a change of the frame size inside a stream ends in neither an early end nor a second "last" buffer, old reference frames are kept until the firmware no longer reads them, and the interrupt thread leaves the registers alone after power-off. Each patch names its commit or its message on the list. Drop them as they reach the base release. On the tablet (r51): see docs/STATUS.md | mainline; linux-media list |
| 0195 | Ours: when the capture queue restarts for a change of size while the bitstream queue is stopped, the driver no longer hands the firmware the decoder's internal input buffers; the bitstream queue's own start does that. Before, the firmware got two sets and ended the session with a fatal error. GStreamer does this when a seek arrives while a change of size is pending (H.264 and VP9 streams that change their size, "Could not read from resource"). Written against the two list series above | this repository |
| 0196 | Ours: with `msm.dpu_idle_release` the display clock, its power corner and the bus votes are released only when the picture has been still for `msm.dpu_idle_release_ms` (60 ms by default; 0: after every frame, as before). Samsung's kernel waits 58 ms before its idle power collapse. Seen on the tablet: the clock stays up while frames follow each other and drops about 70 ms after the last; fewer missed refreshes while scrolling are not shown | this repository |
| 0197 | Ours: the core clock of the UFS inline crypto engine is set to 100 MHz in the device tree. Its driver sets no rate, the clock stayed at the 19.2 MHz of the boot, and the engine, which every request passes, held the storage at 307 MB/s (16 bytes per cycle) | this repository |
| 0198 | Ours: the crypto engine `1dfa000.crypto` is disabled in the device tree. Its driver cannot be built in this release (`CRYPTO_DEV_QCE` depends on `BROKEN`), and as a device without a driver it kept two interconnect providers from reaching `sync_state`. With the bandwidth monitors built in (`QCOM_ICC_BWMON=y`) the buses can leave the bandwidth of the boot | this repository |
| 0199 | Ours: the inline crypto engine's core clock follows the UFS controller's clock scaling: its highest rate (403 MHz) once the controller is at its highest operating point, its lowest (100 MHz) before the controller leaves it. The engine has no vote for a power corner, hence the order. Lifts the 1.6 GB/s that 0197's fixed 100 MHz allows | this repository |
| 0200 | Ours: clock scaling to the highest operating point returns the highest gear host and device share, whatever the UniPro clock rate there is. The driver's table ties HS-G5 to 403 MHz; on SM8550 the clock tops at 300 MHz, so the link, brought up at HS-G5, came back from its first scale-down at HS-G4 | this repository |
| 0201 | Ours, under test, off by default (`msm.dpu_idle_pm`): an enabled CRTC holds a runtime PM reference, so the display controller never suspends while the display is on. With the switch the idle release drops it once the picture is still and the next commit takes it back; vblank interrupts hold a reference of their own. The display subsystem stays powered for the DSI host, so this gates the controller's own clocks and votes only. |
| 0202 | Ours, under test, off by default (`msm.dsi_idle_link_off`): the DSI byte, pixel and escape clocks, their PLL and the performance vote of the byte clock go when the encoder enters its idle state and come back before the next frame or panel command. Only for one command-mode host with a non-continuous clock lane. Adds a lock around panel commands and the error worker, switch on or off. |
| 0203 | Ours, under test, off by default (`msm.dsi_idle_ulps`, needs 0202's switch): the idle lanes go into ULPS before the clocks go, with the sequence of the parked boot link (0131-0136). |
| 0204 | Ours, test switches, nothing changes by default: `ns_min_brightness` (the threshold of the panel's own 60 Hz drive, 320), `ns_seq` (the differences between our writes of that drive and Samsung's, bit by bit), `ns_glut=3` (a marker row to see whether gamma offsets act) and `panel_glut` (the drive's registers read back, root only). |
| 0205 | Ours, test files, nothing changes by default: `panel_cmd` (root, write) sends rows of bytes to the panel as DCS or generic long writes, `panel_reg` (root) reads a register at an offset. Both refuse every register outside those of Samsung's refresh, gamma offset and brightness sequences, the two level keys and the older revisions' update command. |
| 0206 | Ours: at 60 and 30 Hz the panel's own 60 Hz drive at every brightness (`ns_min_brightness=0`), without Samsung's gamma offsets and their selectors (`ns_glut=4`). Seen by the owner at backlight 20, 100 and 400: right without the offsets, tinted with them, also once the panel uses the level's row. 0.6 W less on a still picture than repeated frames. The other `ns_glut` values stay for tests. |
| 0207 | Ours: `dm-inlinecrypt` (the device-mapper target that has the storage controller encrypt) printed the bytes of its key in its table also when the key came from the kernel keyring; it now shows the reference it was given, as dm-crypt does, so the table of the running root does not give the volume's key away. | this repository |
| 0208 | Ours, off by default in the kernel, switched on by gts9p-device (`msm.cmd_flip_at_te`): the page flip event of a command mode panel is sent at the panel's next TE signal, with its time. Before, it went out when the transfer was triggered, 1.1 to 3.0 ms ahead of the refresh, with the time of the refresh before. With it 92 % of the pictures are shown when KWin planned them, and the kernel refuses none (docs/log/2026-12-31.md). On the tablet since -55. |
| 0209 | Ours, off by default in the kernel, switched on by gts9p-device (`msm.commit_thread`): nonblocking display commits run on a `SCHED_FIFO` thread per display, not on the common workqueue, so that a picture handed over shortly before the refresh does not wait for a CPU. Late frames in Steam 2.7 to 0.6 % (docs/log/2026-12-31.md). On the tablet since -56. |
| 0094–0103 | The port's update: Wi-Fi power save and link recovery, audio probe, display idle release, refresh rates, touch | kat1ewolf/fedora-galaxy-tab-s9-plus, commit 200e349 (kernel release 982) |

### 1. The port (0001–0085)

Upstream has no kernel git tree. Its `scripts/build-mainline-kernel.sh`
prepares one from Linux 7.2.9: 71 patches from `kernel/patches`, drivers
copied in from `kernel/drivers` with Kconfig and Makefile lines added by the
script, the device tree, one edit of `sm8550.dtsi`, two built-in overlays.
That tree was first turned into commits on v7.2.9, in the script's order: one
commit per patch (subject = patch name), then one per driver with its glue,
then the device trees and overlays. The series was then rebased onto v7.4
commit by commit.

Differences from upstream's tree, all deliberate:

- No K250A bus driver (`kernel/drivers/snvm`, `CONFIG_STAR_K250A_LEGO`): on
  One UI 8/9 firmware TrustZone owns that bus, and the driver resets the tablet.
- No `*.orig` files. Upstream's tree has 22 of them, backups GNU patch left behind.
- Six patches are gone because mainline v7.4 contains the change:
  `ufs-qcom-balance-lane-clocks`, `fastrpc-publish-after-session-init`,
  `lpass-va-macro-release-votes-when-idle`, `geni-serial-release-in-sleep`,
  `qcom-geni-cancel-before-abort`, `qcom-q6v5-mask-completed-handover-irq`.
  With them go the module parameters `ufs_qcom.balance_lane_clocks`,
  `ufs_qcom.lane_clock_leaks`, `snd_soc_lpass_va_macro.release_votes_when_idle`
  and `qcom_geni_serial.release_in_sleep`; mainline behaves as if they were on.

A commit that needed more than a context change for v7.4 says so in a last
paragraph of its message, starting `[x810, rebase to v7.4:`.

The two overlay commits (0084, 0085) carry the compiled overlays as C arrays,
as upstream's script generates them. Their sources are
`kernel/dts/gts9u-performance.dtso` and `gts9u-displayport-audio.dtso` in
upstream's repository. Both overlays apply only on `samsung,gts9uwifi` (the
S9 Ultra), not on this tablet.

### 2. Ours (0086, 0087)

`patch-bootset.py` edits the compiled device tree of a boot set for One UI 9
firmware. 0086 makes the same three changes in the source, so a device tree
built from this series needs no patching: GPIO 64–65 added to the TLMM
`gpio-reserved-ranges`, channel 5 masked out of `dma-channel-mask` of
`dma-controller@800000`, `i2c@888000` disabled.

0087 keeps the touchscreen's IRQ disabled between `fts_suspend()` and
`fts_resume()`. Without it a touch during a suspend/resume cycle is handled
by I2C reads into the suspended controller, thousands of times a second
(`geni_i2c a90000.i2c: error turning SE resources:-13`): seen in the cycle
that runs early in every boot.

0092 (at the end of the series, it was written after the Qualcomm group):
the port's SM5714 USB-C driver put one fixed Rp on the wire whatever TCPM
asked for. In a PD 3.0 contract Rp 3.0 A means SinkTxOK, the permission for
the partner to start a message sequence. A monitor that wants to become the
power source before it raises HPD never asked, and no picture came. The patch
selects Rp 3.0 A when TCPM asks for it and leaves the other values alone.

0093: mainline's command mode encoder only unbinds its interface when it is
disabled; the CTL keeps the interface and the DSC encoders active. When the
panel is switched off while a monitor stays on, the monitor's CRTC is given
the panel's CTL and pingpongs, with that state still in them, and no frame
completes. The patch calls the cleanup the video and writeback encoders
already use. Mainline (checked 2026-12-24) has the same gap.

### 3. Qualcomm (0088–0091)

Each keeps author and subject of Qualcomm's branch; `Origin:` in the message
names branch and commit. A paragraph starting `[x810:` describes what differs
from the original.

- 0088, 0089, 0090 from `tech/bus/usb/all`: dwc3-qcom, VBUS override during
  system suspend, UTMI clock as PIPE clock after CX collapse and in
  DisplayPort-only modes. 0090 acts only when the controller node has
  `mode-switch`, which this tablet's device tree does not set.
- 0091 from `tech/net/ath`: ath11k, halt the radio when WoW resume fails.
- Left out: `drm/msm/dp: Skip external DP detection when PHY is off`
  (`tech/mm/drm` 7531f6914d7d). On v7.4 the detect callback initialises the
  PHY itself, and the port's `msm-dp-check-phy-init` relies on that to retry a
  failed PHY init. The pick returns the cached state instead.

### 4. The port's update (0094–0103)

What upstream added to its kernel between aee26e6 (release 931) and 200e349
(release 982, its v1.2.0), as commits of the same form as group 1. Every
switch is a module parameter that is off in the kernel; upstream's device
package turns `seamless_refresh`, `dpu_idle_release` and `display_lowpower`
on at boot (`tmpfiles.d/gts9p-display.conf`) and sets `ps_timeout_ms=500`.

| Patch | What | Switch |
|---|---|---|
| 0094 ath11k-ps-timeout | Wi-Fi power save: how long the radio stays awake after traffic | `ath11k.ps_timeout_ms` |
| 0095 pcie-qcom-drv-relink | A sleep with Wi-Fi kept on whose PCIe link comes back down: train the link again and count it, for `gts9p-wifi-recover` | `pcie_qcom.drv_relinks` (count), `drv_test_relink` |
| 0096 q6apm-no-probe-state-query | No ADSP state query in the sound card probe: it cost 5 s in every boot. 0152 puts a query back: the 5 s were an answer that 0151 no longer drops | — |
| 0097, 0100 msm-dpu-idle-release(-race) | Drop the display's clock and bandwidth votes while a command mode panel shows a still picture | `msm.dpu_idle_release` |
| 0098, 0099 drm-panel-switch-mode, msm-dpu-seamless-refresh | Refresh rate changes without a mode-set | `msm.seamless_refresh` |
| 0101 | Panel driver: the refresh rates through the panel's own modes, its 60 Hz drive, `panel_refresh`, `panel_drive` | needs `seamless_refresh` |
| 0102, 0103 | Touch driver: low-power mode while the display is off, increased sensitivity; device tree: the touchscreen follows the panel | `stm_fts1ba90a.display_lowpower`, `high_sensitivity` |

Left out:

- `pcie-qcom-drv-idle`, `ath11k-drv-idle-test`: Qualcomm DRV while the system
  is awake, an experiment upstream does not use by default. 0095 was written
  on top of the first and is applied by hand here.
- `lpass-va-macro-sleep-runtime-pm`: fixes upstream's own
  `release-votes-when-idle` patch. v7.4 does that through the PM clock
  framework, and this series' system resume always undoes its forced suspend.

Changed for v7.4: 0096 (context), 0098 (the panel bridge is in `drm_panel.c`
there). 0102 carries this series' 0087 over into the new suspend and resume
code. The 60 Hz gamma table the panel driver asks for
(`samsung/ana38407-amsa24vu05-glut60.bin`) comes with upstream's device
package; without it the 60 Hz drive is not used.

### 5. Ours, after the update (0104–0109)

With runtime PM of the USB controller set to "auto" (upstream's
`80-gts9p-usb-autosuspend.rules`), attaching a USB-C monitor crashed the
kernel: `dwc3_qcom_suspend()` asks the xHCI root hub for the port's speed
in host role, and the xHCI device was not bound at that moment. 0104
returns an unknown speed then. Mainline v7.4 has the same code.

0105–0109 are for the same setting, written from the log of a failed
attach after a monitor session (docs/STATUS.md, 2026-12-25) and from the
source; NOT yet proven on the tablet:

| Patch | Change |
|---|---|
| 0105 | qmp-combo: no second disable of the pipe clock when the USB3 PHY does not start |
| 0106 | qmp-combo: do not start the USB3 PHY in DP-only mode (it is held in reset) |
| 0107 | qmp-combo: remember a mode the Type-C mux asked for while the PHY was off or DisplayPort was still powered; without it the next start after a 4-lane monitor used DP-only mode and the USB3 PHY never came up |
| 0108 | sm5714_usbpd: resync TCPM when it is back in toggling while the chip still reports an attachment (cable present at boot) |
| 0109 | dwc3-qcom: suspend the glue again when the core's runtime resume fails |

### 6. Ours: the fingerprint mode's darkening (0114–0119)

The reader under the display needs the whole panel at 634 cd/m2
(`fod_mode`).  User space hid that with a dark layer of its compositor, which
cannot be made to meet the panel's command: a flash at the start and end of
every read.  Works on the tablet with 0126–0129; `fod_dim` is off in the
kernel by default.

| Patch | Change |
|---|---|
| 0114 | DPU layer mixer: a constant colour as a blend stage (the registers of Qualcomm's "dim layer") |
| 0115 | `drm_panel`: the panel driver asks the display driver for one frame with a darkening and is called back right before that frame is started (`drm_panel_dim_sync`) |
| 0116 | DPU: that operation. The darkening is CRTC state, set by a blocking commit of the kernel's own; the callback runs between the wait for the frame before and the start of this one; the command mode encoder can wait for the panel's vertical sync |
| 0117 | Panel: `fod_mode` 0 wrote DCS 0x53 = 0x28, with which the panel fades to the normal level over several frames. Samsung's panel data uses 0x20 (at once) there. Also without `fod_dim` |
| 0118 | Panel: with `panel_samsung_ana38407.fod_dim=1`, `fod_mode` darkens everything but the reader in the frame of the brightness command, at Samsung's timing for this panel (two vertical syncs, 600 µs at 120 Hz, the command, the frame). Read-only `fod_kernel_dim`, `fod_dim_rect`, `fod_dim_alpha`, `fod_dim_stats`; parameters `fod_dim_gain`, `fod_dim_margin`, `fod_dim_te_us`, `fod_dim_vsyncs` |
| 0119 | Device tree: `samsung,fod-rect`, the reader in the panel's 2800x1752 |
| 0126 | Panel: a table per panel for what the darkening lets through. The AMSA24VU05's is a power curve through two points the owner found with `fod_dim_gain` (levels 308 and 1085), not Samsung's data |
| 0127 | `drm_panel`: a request can ask for a bright disc in the middle of the bright rectangle |
| 0128 | DPU: that disc: the corners are covered by a small picture of the CRTC's own, on a DMA SSPP reserved while the picture is darkened and staged in the same commit as the fill. With no SSPP free the rectangle stays bright |
| 0129 | Panel: uses it. Parameter `fod_dim_round` (0: the rectangle), read-only attribute `fod_dim_round` (1: the corners are darkened in the kernel) |

Sources read for it: Qualcomm's `sde_hw_lm.c`, `sde_crtc.c` and
`sde_encoder_phys_cmd.c` (CodeLinaro `display-drivers`, branch
`display-kernel.lnx.5.15.r1-rel`), and Samsung's `sde_connector.c`,
`ss_dsi_panel_common.c` and `GTS9P_ANA38407_AMSA24VU05_panel.c` in its SM8550
kernel source.  No code is copied; the register values of 0114 are theirs.

## Licence and provenance

The patches are derivative works of Linux, GPL-2.0-only unless a file's SPDX
line says otherwise (the device tree sources are BSD-3-Clause). Where each
driver and patch of the port comes from (Samsung's and Qualcomm's published
GPL sources, mainline mailing list patches, upstream's own work) is recorded
file by file in `kernel/PROVENANCE.md` of kat1ewolf/fedora-galaxy-tab-s9-plus.
The port's authors use placeholder addresses in their patches; commits
without an author line carry the placeholder
`port@fedora-galaxy-tab-s9-plus.invalid`.

`../modules/` holds what is built outside the kernel tree: `spss-irq`
(upstream's `kernel/drivers/qcom_spss_irq.c`, GPL-2.0-only) and upstream's
three patches for v4l2loopback (`packaging/v4l2loopback/patches`).

## Regenerating

The series is `git format-patch` output of a branch on v7.4:

    git format-patch --zero-commit --no-signature -N --full-index \
        -o packages/linux-gts9p/patches v7.4..BRANCH

With these options the same branch always gives the same files. To change
the series: apply it to v7.4 with `git am` (set `GIT_COMMITTER_NAME`, `_EMAIL`
and `_DATE` as `tools/build-kernel-series.sh` does and the commit ids repeat
too), change the branch, delete the old `00*.patch`, export again, update the
file names and the `# tree:` line in `series`
(`git rev-parse BRANCH^{tree}`).

`../config` is `work/kernel-own/config` of the 7.2.9 build after
`make olddefconfig` on this tree. After a change of the series or the
compiler run `make olddefconfig` again and store the result; the build script
stops when the two differ.
