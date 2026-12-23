# Safety

This tablet: One UI 8.5 with **only `abl` kept from One UI 7**. Download Mode:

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
2. Back up before any write, and copy it off the tablet: `abl boot init_boot
   vendor_boot dtbo vbmeta recovery persist efs sec_efs` and the GPT.
3. Never write to `abl xbl* tz* hyp* persist efs sec_efs modem*`.
4. Prove that Android can be restored before the first Linux boot.
5. Splitting storage erases all Android data.
