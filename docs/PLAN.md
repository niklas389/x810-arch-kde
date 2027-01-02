# Plan

Open tasks and the decisions behind them, 2026-12-31. What works today is in
[STATUS.md](STATUS.md); what was done, and when, is in the [logs](log/). Before
working on the tablet, read [SAFETY.md](SAFETY.md) and CLAUDE.md.

## Next

- [ ] `linux-gts9p` -59: sound.
- [ ] Look at the larger buttons in the power dialog at the start (`linux-gts9p`
      -54, installed).
- [ ] See the security features at work on the tablet: notifications, password
      dialogs, and the wake-up for switching off from sleep.
- [ ] Look at GTK 4 programs in everyday use.
- [ ] A new installation ZIP, tried once from start to end. A new installation
      also needs the package repository; the image has its key and the command
      `x810-repo`, but not the packages.
- [ ] A complete `pacman -Syu` with the signed repository.

## Power and display

The aim since 2026-12-31: no more power than One UI needs, asleep and awake. It comes
before the frame pacing test below. One UI on this model, as measured by the port:
under 0.09 % per hour asleep, 45 to 68 mA awake with the screen off.

- [ ] Asleep: a night with `linux-gts9p` -59, which switches off the panel's LDO and the
      UFS PHY's rail (0194, 0196). Both stayed on until then.
- [ ] Asleep, smaller: the secure element's 1.8 V rail (L2G), which our module keeps on.
- [ ] Awake, screen off: 70 mA since -59, One UI 45 to 68 mA. The SoC as a whole still
      never reaches its deepest state awake: PCIe, USB/DisplayPort PHY, storage PHY and
      Bluetooth hold it. Handing over the Wi-Fi link comes after these.
- [ ] Awake, screen on: the graphics core off between frames (0195); what the panel
      needs at which brightness and refresh rate.
- [x] Regulators: the small ones behave about as on stock; three converters without
      forced PWM bring nothing measurable (2026-12-31).
- [x] Awake, screen off: Galaxy Companion woke the processor 25 times a second, now about
      once (2026-12-31). What remains is Steam, see below.
- [ ] S Pen dead or stuck in a window: wait for KDE (bugs 522419 and 526831, KWin merge request
      9883), then check again. The scroll bar fix (`qqc2-desktop-style` 6.33.0-1.1) goes when KDE has its own.
- [ ] Compass turned by the gyroscope (Galaxy Companion 0.6.3): to be seen on the tablet.
- [x] GPS page (Galaxy Companion 0.6.4): GPS finds the position (2027-01-02).
- [x] A-GPS: the modem gets the time and predicted orbits (`gts9p-device` -39).
- [ ] A-GPS: time to the first position outdoors, with and without it.
- [ ] Automatic brightness in dim light: look at it with the filter of `gts9p-sensors` 0.4.4-5.
- [ ] Fingerprint light: the rest of the screen still changes its colours slightly. 0239 (-68) can
      correct it; left: photos for the table, load it at the start, try it.
- [x] `linux-gts9p` -70 and `gts9p-battery-health` 0.3.0 on the tablet: health, cycles, power and time
      left in UPower; the gauge's current needs no factor.
- [x] Fast charging with the PPS charger that fell back to 5 V (0244, -71): works, 5.5 A.
- [ ] The charging limits with a warm and a cool battery (0240).
- [x] The fingerprint reader's real place (0245, `gts9p-fingerprint` -9, `galaxy-companion-gts9p` -31).
- [ ] Count the first tries at the lock screen again after some days (7 of 8 on the first evening).
- [ ] `linux-gts9p` -74 and `gts9p-fingerprint-target` -3 (running since 2027-01-02), to check:
      the Sensors page open for some minutes brings no `HFI_H2F_MSG_GX_BW_PERF_VOTE … timed out`
      (0249); a hand on the screen is ignored while the S Pen is near, and not with the switch
      off (0248); no "not recognised" after a wake without a finger.
- [ ] `linux-gts9p` -73 on the tablet, one fast charge from below 80 to 90 %: no line every second in the
      kernel log (0246), and the chip stays near 50 °C to the end (0247; before, 82.5 °C).
- [ ] `gts9p-mtp.service` starts again every minute while no computer is connected: needless wakeups.
- [x] Fingerprint light: `acl=0` does not stop the change of colours (blind test, 2027-01-01).
- [ ] Fingerprint light at the stock system's brightness (`fod_level` 1975) against misses, after the
      reader's place is right.
- [ ] What `acl=1` and `elvss_temp` save. If `acl` stays on, switch it off while the reader is lit.
- [ ] Device tree, comment only: the Bluetooth chip is a WCN6855, not a WCN7850.
- [ ] Battery capacity: one measured discharge with `gts9p-battery-measure`; it replaces the estimate.
- [ ] Extra brightness for sunlight: the panel's 650 instead of 420 cd/m². The owner's decision.
- [x] 60 Hz by itself on a still picture (0229, 0230, 0238; `gts9p-still-rate`): on the tablet since 2027-01-01.
      Three choices in Galaxy Companion: always, only when bright (from level 170; the default), off.
      Up to level 145 each change shows a very slight flicker, whatever the timing.
- [ ] Wi-Fi link handed over while awake (0221 to 0227) works on the tablet, as does Bluetooth's port off when idle
      (0213 to 0220); no certain saving yet, as storage keeps CX on. Next: storage (0233 to 0237), with the owner's word.
- [ ] `linux-gts9p` -63 on the tablet: no display hardware left on after a monitor, the panel at 60 Hz on a still picture, a lower
      display controller clock, the USB/DisplayPort PHY off without a cable, the charger
      read less often, memory clock module. Installed and started 2027-01-01; not all of it checked.
- [ ] Storage PHY and encryption engine off in idle: patches exist, left out until the Wi-Fi
      link no longer holds the same supply.
- [x] The two large converters (BOB) without a desktop: no difference (2026-12-31).
- [x] Rotation: the accelerometer runs only during motion (`gts9p-sensors` -4).
- [x] Memory clock from the counters of waiting for memory (stock: memlat): 97 mA less while
      scrolling, but 17 % instead of 4 % late frames, nothing gained otherwise. Left off (2027-01-01).
- [x] Steam, or other chosen applications, frozen while the screen is off, not during a
      game or a download (Companion 0.5.0, 2026-12-31).
- [ ] `scx_lavd` for games only, together with the frame pacing test, once its open faults
      on 7.4 are settled. Not as the default: it wakes an idle system 100 times a second.
- [ ] Idle power with the screen on. Next is a look at the 60 Hz mode below
      brightness 20 and above 400, then a refresh rate that follows a still
      picture, if the change can be made invisible.
- [ ] Frame pacing in a game, with the real-time thread for display commits on and
      off (`msm.commit_thread`), at a limit of 60 frames a second. In Steam 0.6 %
      of the frames are late with normal flicks, 2.0 % with fast ones; the rest is
      KWin handing over a refresh later.
- [ ] Power key at the login screen while the display is off: built
      (on the tablet with `gts9p-device` -42), to be seen at the login screen.
- [ ] The time from the power key to the picture: `gts9p-device` -24 saves 0.6 s
      of about 3 s; not tried with a real press.
- [ ] A long load on processor and graphics together. The processor zones have
      only the hardware's own limiter, which works under full processor load.

## Encryption and security

- [ ] Try `lockdown=confidentiality` and `init_on_free=1`: what they break and
      what they cost.
- [ ] Overwrite the secure element's old value after a PIN was removed. Needs
      the owner's word first.
- [x] The self-tests are out of the early boot (`gts9p-early-boot` -26, in
      `linux-gts9p` -75).
- [ ] See the power-off after five minutes without input at the prompt.

## Recovery

- [ ] A write from OrangeFox. So far it was only used to compare.

## Games

- [ ] Is ntsync used by Proton? The kernel has had it since r65.
- A launcher that keeps a game's main thread on the fastest core made one game a
  quarter faster. It is built only if a second game shows the same.

## Upkeep

- After building packages: `tools/make-repo.sh`, then copy the repository to the
  tablet. It is not public, because some packages carry firmware or Steam.
- With every KWin update: rebuild `gts9p-pen-cursor`.
- When Arch's Mesa has commit 2fae1d0db80: drop our `vulkan-freedreno`.
- When Linux 7.5 is out: 25 patches can go, about 15 need work and the DisplayPort
  driver a new test ([details](#the-move-to-linux-75)). 7.4 is the newest
  release (2026-12-20); stable updates of it (7.4.1 and later) should be taken.
- [ ] Six patches of the port that this tablet may not need, each after a test of
      its own: 0003, 0004, 0011, 0030, 0053 and one of the Wi-Fi switches (0009).
- When upstream's RPMs change: new names and hashes in the PKGBUILDs,
  `tools/verify-upstream.sh`, rebuild, `rootfs/check-rootfs.sh`.
- GitHub builds the kernel (`.github/workflows/kernel.yml`) and checks every push
  (`checks.yml`: scripts, recipes and patches, private data, the packages' tests,
  the guards of the secure element, the Companion's tests). `tools/check.sh` runs
  the same checks on the computer. The boot images are made here: they hold the
  tablet's Bluetooth firmware, which is not to be published. The tests in
  virtual machines run here as well.
- [ ] `gts9p-fingerprint`: take libfprint by its git commit. GitLab packed the
      archive anew, and the recipe's checksum no longer fits a fresh download
      (the content is the same).
- [ ] Tag what is installed; releases have no git tags so far.

## The move to Linux 7.5

Read from the merge window of 2026-12-29; nothing was built.

| | Patches |
|---|---|
| Contained in 7.5 | 0007, 0008, 0023, 0024, 0083–0096, 0097, 0101, 0105–0108, 0158; the driver part of 0035 |
| Need work | 0016 and 0075, 0169, 0170 (PCIe), 0035 (device tree), 0098, 0099, 0162, 0166 (USB), 0148 (panel), 0167 |
| Need a new test | 0155: the DisplayPort driver changed for several monitors on one cable |
| Everything else | Applies, or needs new context only |

## Decisions

| Date | Decision |
|---|---|
| 2026-12-25 | The first login after a start takes the password; the finger works from then on |
| 2026-12-25 | Android goes with the release installation (done 2026-12-28) |
| 2026-12-25 | Vivid, the uncalibrated panel, stays the default for colours |
| 2026-12-28 | Firefox stays as it is, with software decoding where it wants it |
| 2026-12-28 | Plasma's automatic brightness replaces ours if it proves good |
| 2026-12-29 | Encrypted root with a PIN at the start, kept in a device-encrypted slot of the secure element |
| 2026-12-29 | Slot 15 is the only slot used for the root |
| 2026-12-29 | PIN of six digits or more; recovery key made by `systemd-cryptenroll` |
| 2026-12-30 | The PIN is changed at a start only, not from the running system |
| 2026-12-30 | OrangeFox replaces TWRP as the recovery |
| 2026-12-30 | `systemd-oomd` stays out for now |
