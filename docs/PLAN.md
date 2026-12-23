# Plan

1. **Read-only inventory** (laptop + adb): partition table, `abl` version, backups
   listed in SAFETY.md, `gts9p-firmware-provision --check` against One UI 8.5.
   This shows whether 8.5 still has the files Wi-Fi, GPU, audio, sensors and the
   fingerprint reader need. Nothing is changed on the tablet.
2. **Boot chain test**: does this `abl` accept TWRP and the unsigned boot set at K6?
3. **Installer**: reuse upstream's TWRP ZIP scripts (`configs/twrp/`). They save
   Android's boot images, check sizes and read every write back. Put our root
   filesystem in the ZIP and add user creation (SDDM autologin, no keyboard).
   Requires ext4 label `UBTS9U_UFS` on partition `linuxroot`.
4. **First boot**: SSH in over USB/Wi-Fi, collect logs, go through the hardware list.
5. **KDE gaps**: fingerprint on the lock screen, auto-brightness, flashlight, S Pen dock.
6. **Own kernel build**: hardware video decode (from x810-fedroid), then charging.

Upstream updates: bump the RPM names and hashes in the PKGBUILDs, run
`tools/verify-upstream.sh`, rebuild, run `rootfs/check-rootfs.sh`.
