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
- Upstream clones (in `work/upstream/`, ignored): kat1ewolf/fedora-galaxy-tab-s9-plus (docs/hardware-status.md,
  docs/porting-log.md, configs/twrp/) and iamSlightlyWind/x810-btwdroid.
- After changing packages or rootfs: rebuild and run rootfs/check-rootfs.sh.
- Fingerprint: the HwVault trusted app has destructive, partly irreversible
  commands. Read docs/FINGERPRINT-TODO.md first. Only its allowlisted read-only
  commands may ever be sent; never weaken `check-hwvault-commands` or the
  allowlist patch in `packages/gts9p-fingerprint` to make something build or run.
- Weaver (the secure element's slots for a boot PIN, docs/ENCRYPTION-PLAN.md):
  the same trusted app, a rule of its own (owner, 2026-12-29). Weaver commands
  are sent only by `tools/weaver-probe`, never by the fingerprint code, and
  only these read-only ones: `KV2_INIT 0x277B`, `KV2_DEINIT 0x277C`,
  `KV2_GET_APP_INFO 0x2778`, `WEAVER_GET_CONFIG 0x2726`,
  `WEAVER_GET_THROTTLE_TIME 0x2730`. Everything else stays forbidden there
  too (no Weaver read, write, update, init or migration) until the owner adds
  it to this list by name. The list is in three places that change together:
  here, `weaver_command_allowed()` in the tool, and `check-weaver-commands`;
  never weaken that check to make something build or run. Each run on the
  tablet needs the owner's yes. `KV2_PROVISION_AND_LOCK_SAKM 0x277E` is never
  sent by anything.
