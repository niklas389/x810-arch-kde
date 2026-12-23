# x810-arch-kde

Arch Linux ARM + KDE Plasma for Niklas's Galaxy Tab S9+ Wi-Fi (SM-X810), dual
boot with One UI. Start with docs/STATUS.md and docs/PLAN.md.

- **Read docs/SAFETY.md before touching the tablet.** Read-only commands are fine.
  Ask before every partition write, reboot into Download Mode or flash, naming
  the partition and file. Never write `abl`, `xbl*`, `tz*`, `persist`, `efs`, `sec_efs`.
- Never commit firmware, partition dumps, calibration or serial numbers.
  Tablet data goes to `device/` (ignored).
- "Works" means seen on the tablet. Keep VM, upstream and on-device results
  apart in docs/STATUS.md.
- Upstream clones: kat1ewolf/fedora-galaxy-tab-s9-plus (docs/hardware-status.md,
  docs/porting-log.md, configs/twrp/) and iamSlightlyWind/x810-btwdroid.
- After changing packages or rootfs: rebuild and run rootfs/check-rootfs.sh.
