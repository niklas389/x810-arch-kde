# Giving the whole storage to Linux

A plan for the final clean install, not done yet. Every write named here still
needs the owner's yes, partition by partition (docs/SAFETY.md).

## What Linux needs from the Android side

| Partition | Used for | When |
|---|---|---|
| `efs` | Wi-Fi and Bluetooth address | every boot |
| `sec_efs` | speaker and fingerprint calibration | every boot |
| `persist` | sensor calibration, DSP file server | first boot, every boot |
| `apnhlos`, `dsp`, `modem` | firmware: DSPs, TrustZone apps, GNSS | first boot, every boot |
| `abl` | the wordmarks of the boot splash (read only) | first boot |
| `super` (10.9 GB) | firmware, the fingerprint runtime, Samsung's speaker table | first boot of an installation |
| saved Android `vendor_boot` | the display calibration | once |

So the first install after Android still reads `super`. Everything else it
gives up is `userdata` (112 GB), which holds nothing Linux uses.

## Plan

1. Only `userdata` and `linuxroot` change: both become one `linuxroot`. All
   other partitions stay, `super` included: 10.9 GB buy an installation that
   can fetch its firmware again at any time.
2. The clean install then runs as before.
3. Dual boot stays installed. Galaxy Companion shows its page only while a
   boot set of Android is saved, so it is gone after a clean install and
   comes back with such a set. The boot sets of Linux itself stay in use.

To do: `repartition-update-binary` (upstream) only splits (5-95 % Android)
and formats a new `userdata`; the merge needs a script of its own, with the
same checks and the same saved partition table.

There is no way back to One UI without `userdata` and `metadata` being made
again (Android does that from its recovery) and Android's own boot images.
Never relock the bootloader and never take a Samsung update for it.

## Copies

On the laptop, in the ignored `device/`: `backup-2026-12-23` (all small
partitions; without `super userdata cache prism`) and
`before-android-removal-2026-12-25` (`super`, and what Linux has made from the
Android side: firmware, fingerprint runtime, speaker table, display profile,
animations, Android's boot set). They need a second place before the merge.
