# x810-arch-kde

Arch Linux ARM + KDE Plasma for Niklas's Galaxy Tab S9+ Wi-Fi (SM-X810), the
only system on it since 2026-12-28. Start with docs/STATUS.md (what holds now)
and docs/PLAN.md (what comes next).

- New results: a dated entry in docs/log/, and docs/STATUS.md brought up to
  date. Paraphrase the owner; no verbatim quotes in files or commit messages.

- **Read docs/SAFETY.md before touching the tablet.** Read-only commands are fine.
  Ask before every partition write, reboot into Download Mode or flash, naming
  the partition and file. Never write `abl`, `xbl*`, `tz*`, `persist`, `efs`, `sec_efs`.
- Never commit firmware, partition dumps, calibration or serial numbers.
  Tablet data goes to `device/` (ignored).
- "Works" means seen on the tablet. Keep VM, upstream and on-device results
  apart in docs/STATUS.md and docs/log/.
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
  only these. Read-only: `KV2_INIT 0x277B`, `KV2_DEINIT 0x277C`,
  `KV2_GET_APP_INFO 0x2778`, `WEAVER_GET_CONFIG 0x2726`,
  `WEAVER_GET_THROTTLE_TIME 0x2730`. For the slot tests of stage 4 (owner,
  2026-12-29): the read `0x2766` and the write `0x2767` (the trusted app's
  only ones; its table names them `KV1_ENHANCED_WEAVER_READ`/`_WRITE`; it has
  no handler for `0x2727`/`0x2728`, which are off the list again) for slots 15
  and 14 only. Slot 14 is for tests, with keys that protect nothing. While
  slot 15 holds the boot PIN's value, nothing is written to slot 14 either
  (owner, 2026-12-30): a seed sends the states of all 16 slots with every
  other one zero, and the write after it stores that as the element's
  record, so slot 15 would be left without its state and the PIN would open
  nothing. A test that writes any slot runs only after the owner has taken
  the PIN off the volume (`gts9p-encryption pin-off`); the owner sets a PIN
  again afterwards. Slot 15
  is the boot PIN's (owner, 2026-12-30): its read and write may carry the key
  made from the PIN and the secret that opens the encrypted root; neither is
  printed, logged or left in a file that outlasts the start. `WEAVER_UPDATE 0x2729`
  only while a wait is pending on our own slot; `SET_MIGRATION_DATA 0x2769`
  (owner, 2026-12-29) only to seed state 1 for slot 15 or 14: one item of
  16 state bytes, every other byte zero. The write after it then stores
  record 8 in the element's credential store, next to the fingerprint's
  credentials; the owner has accepted that (the device-encrypted path of
  docs/ENCRYPTION-PIN-BUILD.md). Everything else stays
  forbidden there too (no `WEAVER_INIT 0x2725`, no migration
  `0x2768`, no other state or slot with `0x2769`, no `0x2735`, no other
  slot) until the owner adds it to this list by name. The list is in three places that change together: here,
  `weaver_command_allowed()`, `weaver_slot_allowed()` and
  `weaver_request_allowed()` in the tool, and `check-weaver-commands`; never
  weaken that check or `test-guard` to make something build or run. The
  PIN's use of slot 15 adds no command, slot or state to that list, and the
  sender stays the program built from `tools/weaver-probe`, also where the
  early boot runs it (`packages/gts9p-early-boot`). Test runs on the tablet
  within this list need no yes of their own any more (owner, 2026-12-30,
  for this installation as a test system; until then each run needed one):
  the list is what holds, and nothing outside it is sent for a test either.
  The read at a start of the encrypted tablet and a PIN that the owner sets
  or changes are the owner's own acts.
  `KV2_PROVISION_AND_LOCK_SAKM 0x277E` is never sent by anything.
