# Safety

Read this before you flash or write anything on the tablet. A wrong write can
make it permanently unusable.

These rules were written for one SM-X810 that runs One UI 9 firmware
(`X810XXS6FZL2`) with **only `abl` kept from One UI 7** (`X810XXS5CYG1`). Its
revision fuses, as Download Mode shows them:

    RP SWREV: B5(6,6,1,1,...)  K6(6,6,6,6)  S5      AR: 1

## Rules

1. **Never flash a stock `BL` file, a full One UI 8.x or 9 package, or take an
   OTA.** Each can replace `abl`. One UI 8 and later removed bootloader
   unlocking, and revision 6 could make the old `abl` unusable: Linux would
   never start on this tablet again.
   - Never hand a stock firmware archive, its `BL`, `AP` or `CSC` files, or the
     PIT to Odin or heimdall. This includes
     `SAMFW.COM_SM-X810_EUX_X810XXS6FZL2_fac.zip` and
     `SAMFW.COM_SM-X810_EUX_X810XXS5CYG1_fac.zip`, the source of the kept `abl`.
   - Flash single images only, by partition name, never with a repartition
     option.
   - `SAMFW.COM_SM-T860_…zip` is for a different tablet. Never use it.
2. **Back up before any write**, and copy the backup off the tablet: `abl boot
   init_boot vendor_boot dtbo vbmeta recovery persist efs sec_efs` and the
   partition table.
3. **Never write to `abl xbl* tz* hyp* imagefv persist efs sec_efs modem*`.**
   `imagefv` holds the bootloader's pictures and is signed
   ([BOOTLOADER.md](BOOTLOADER.md)).
4. **Never lock the bootloader again.**
5. Prove that Android can be restored before the first Linux start.
6. Splitting the storage erases all Android data.

The secure element has its own rules: [FINGERPRINT-TODO.md](FINGERPRINT-TODO.md)
and CLAUDE.md. One of its commands locks it irreversibly.

## Why

Samsung documents none of this; it is the likely meaning.

- Fuses only go up. `B5` fits an `abl` of revision 5. Two entries are already
  at 6; which bootloader parts they belong to is unknown.
- `K6`: Samsung kernel images below revision 6 are probably refused. Do not go
  back to One UI 7 images.
- The Fedora port was developed on a tablet at revision 5 (`RpVerOnFuse = 5`),
  so it says little about this mix.
- The stock `vbmeta` carries a hash of the One UI 9 `abl`, and the archive's
  `BL` file contains that `abl`. Rule 1 stands.
- While Android was installed, any change to a boot partition made its data
  unreadable (seen on 2026-12-23 with `init_boot` alone).

## Backups

All of these are in the ignored `device/` directory on the laptop, never in git:

| Copy | Contents |
|---|---|
| `backup-2026-12-23/` | 77 partitions including `abl persist efs sec_efs` and the partition tables, each checked by SHA-256. Without `super userdata cache prism` |
| `stock-X810XXS6FZL2/` | `boot init_boot vendor_boot dtbo vbmeta vbmeta_system recovery` and the PIT from the firmware archive |
| `before-android-removal-2026-12-25/` | `super`, and what Linux made from Android's files |

Keep a second copy away from the laptop. `persist`, `efs` and `sec_efs` belong
to this one tablet and cannot be downloaded again.
