# Plan

1. **Read-only inventory** (laptop + adb): partition table, `abl` version, backups
   listed in SAFETY.md, `gts9p-firmware-provision --check` against One UI 8.5.
   Done on 2026-12-23 (STATUS.md, SAFETY.md): One UI 9.0 still has every
   file, and the backups are on the laptop. Open: the `--check` run itself.
2. **Boot chain test**: does this `abl` accept TWRP and the unsigned boot set at K6?
   TWRP: yes (2026-12-23), with the device-tree fix in STATUS.md; stock TWRP V2
   loops on One UI 9 firmware. Open: the Linux boot set, which needs the same fix.
3. **Installer**: reuse upstream's TWRP ZIP scripts (`configs/twrp/`). They save
   Android's boot images, check sizes and read every write back. Put our root
   filesystem in the ZIP and add user creation (SDDM autologin, no keyboard).
   Requires the ext4 label of the kernel's command line on partition `linuxroot`
   (`ARCH_X810`; upstream's `UBTS9U_UFS` until linux-gts9p 7.4.0-17).
4. **First boot**: SSH in over USB/Wi-Fi, collect logs, go through the hardware list.
5. **KDE gaps**: fingerprint on the lock screen, auto-brightness, flashlight, S Pen dock.
6. **Own kernel build**: hardware video decode (from x810-fedroid), then charging.
7. **Boot splash** (owner, 2026-12-24, for later): Plymouth with a KDE theme
   (`plymouth`, `breeze-plymouth`). The initial ramdisk is a nine-file stub,
   so the splash can only start from the root file system; add `splash` back
   to `packages/linux-gts9p/cmdline.txt`; upstream's
   `ubuntu-gts9u-refresh-plymouth` already runs after the panel cycle.

Upstream updates: bump the RPM names and hashes in the PKGBUILDs, run
`tools/verify-upstream.sh`, rebuild, run `rootfs/check-rootfs.sh`.
