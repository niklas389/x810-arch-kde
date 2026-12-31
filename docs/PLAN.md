# Plan

Open tasks and the decisions behind them, 2026-12-31. What works today is in
[STATUS.md](STATUS.md); what was done, and when, is in the [logs](log/). Before
working on the tablet, read [SAFETY.md](SAFETY.md) and CLAUDE.md.

## Next

- [ ] Look at the larger buttons in the power dialog at the start (`linux-gts9p`
      -54, installed).
- [ ] See the security features at work on the tablet: notifications, password
      dialogs, and the wake-up for switching off from sleep.
- [ ] Look at GTK 4 programs after the restart (`gts9p-device` -29, installed).
- [ ] A new installation ZIP, tried once from start to end. A new installation
      also needs the package repository; the image has its key and the command
      `x810-repo`, but not the packages.
- [ ] A complete `pacman -Syu` with the signed repository.

## Power and display

- [ ] Standby drain of 0.85 % per hour.
- [ ] Idle power with the screen on. Next is a look at the 60 Hz mode below
      brightness 20 and above 400, then a refresh rate that follows a still
      picture, if the change can be made invisible.
- [ ] Stuttering while scrolling: patch 0208 (`msm.cmd_flip_at_te`) gives KWin the
      right time of a refresh; late frames in Steam 7.0 to 5.2 %. The rest is lost
      between KWin's handover and the trigger. Next: a margin of 3 ms with the
      patch on, then the owner's judgement, then both by default. After
      that, if needed: commits on a real-time thread, as in Samsung's kernel.
- [ ] Look at a logout and a start with `gts9p-device` -30: no status text of the
      start any more.
- [ ] Power key at the login screen while the display is off.
- [ ] The time from the power key to the picture: `gts9p-device` -24 saves 0.6 s
      of about 3 s; not tried with a real press.
- [ ] A long load on processor and graphics together. The processor zones have
      only the hardware's own limiter, which works under full processor load.

## Encryption and security

- [ ] Try `lockdown=confidentiality` and `init_on_free=1`: what they break and
      what they cost.
- [ ] Overwrite the secure element's old value after a PIN was removed. Needs
      the owner's word first.
- [ ] Take the self-tests out of the early boot that stays installed.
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
- When upstream's RPMs change: new names and hashes in the PKGBUILDs,
  `tools/verify-upstream.sh`, rebuild, `rootfs/check-rootfs.sh`.
- [ ] The kernel is built on GitHub (`.github/workflows/kernel.yml`), but
      `tools/bundle-kernel.sh` cannot run there while it takes the Bluetooth
      firmware from the last image build.
- [ ] Tag what is installed; releases have no git tags so far.
- [ ] A short automatic check on GitHub: the static checks and the Companion's
      tests.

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
