# Safety

This tablet: One UI 9.0 (Android 17, `X810XXS6FZL2`) with **only `abl` kept from
One UI 7** (`X810XXS5CYG1`). Download Mode:

    RP SWREV: B5(6,6,1,1,...)  K6(6,6,6,6)  S5      AR: 1

What that likely means (Samsung documents none of it):
- Fuses only go up. `B5` fits an `abl` of revision 5. Two entries are already
  at 6; which bootloader parts they belong to is unknown.
- `K6`: Samsung kernel images below revision 6 are probably refused. Do not
  "go back" to One UI 7 images.
- The Fedora port was developed on a tablet at revision 5. This mix is untested.

Rules:
1. **Never flash a stock `BL` file, a full One UI 8.x package, or take an OTA.**
   Each can replace `abl`; revision 6 could then make the old one unusable.
   One UI 8 and later removed bootloader unlocking: a One UI 8/9 `abl` on this
   tablet would end the project for good. Never hand
   `~/Downloads/SAMFW.COM_SM-X810_EUX_X810XXS6FZL2_fac.zip`, its `BL`, `AP` or
   `CSC` tars, or the PIT to Odin or heimdall. Flash single images only, by
   partition name, never with a repartition option. The same holds for
   `SAMFW.COM_SM-X810_EUX_X810XXS5CYG1_fac.zip` (One UI 7, source of the kept
   `abl`). `SAMFW.COM_SM-T860_…zip` is for a different tablet: never use it.
2. Back up before any write, and copy it off the tablet: `abl boot init_boot
   vendor_boot dtbo vbmeta recovery persist efs sec_efs` and the GPT.
3. Never write to `abl xbl* tz* hyp* imagefv persist efs sec_efs modem*`.
   `imagefv` holds the bootloader's pictures and is signed (docs/BOOTLOADER.md).
   Never lock the bootloader again.
4. Prove that Android can be restored before the first Linux boot.
5. Splitting storage erases all Android data.

Where the backups stand (2026-12-23):
- On the laptop, from the FZL2 archive (`device/stock-X810XXS6FZL2/`): `boot
  init_boot vendor_boot dtbo vbmeta vbmeta_system recovery` and the PIT. The
  tablet's vbmeta digest matches these files.
- From the tablet (`device/backup-2026-12-23/`, made by
  `tools/backup-partitions.sh`): 77 partitions including `abl persist efs
  sec_efs`, each verified by SHA-256 against the tablet, and both GPT copies of
  all six LUNs. Left out: `super userdata cache prism`. Keep a second copy
  off the laptop; `persist efs sec_efs` cannot be downloaded again.
- Root comes from Magisk v31.1 in `init_boot`; stock `init_boot` is in
  `device/magisk/stock/`.
- A changed `vbmeta` makes One UI unable to decrypt `/data`: Format Data follows.
  Seen here on 2026-12-23: a changed `init_boot` alone did the same. Treat every
  write to a boot partition as the end of Android's data.
- The archive's `BL` file contains `abl`, and the stock `vbmeta` carries a hash of
  the FZL2 `abl`. Rule 1 stands.
- Upstream's tablet had the fuse at 5 (`RpVerOnFuse = 5`); this one shows K6.
