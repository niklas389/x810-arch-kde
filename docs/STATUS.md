# Status (2026-12-23)

## Proven off the tablet
- 11 packages build; every upstream RPM passes its GPG signature and pinned hash.
- pacman resolves and installs the full image (749 packages, 4.9 GiB).
- The 32 repackaged Fedora/helper ELF files link against Arch's libraries (`ldd -r`).
- The **tablet's kernel (7.2.9) and initramfs** boot the image in `qemu -M virt`.
- KWin, plasmashell and Plasma Keyboard start there on KWin's virtual backend
  with software rendering. SDDM's service starts, but its screen was not seen.

Units that failed in the VM all need tablet hardware: firmware provisioning
(no `apnhlos` partition), modem firmware, sensor DSP, fingerprint, Wi-Fi
address, camera relays, tablet audio session.

## Not proven
Anything on real hardware: panel, touch, GPU, Wi-Fi, audio, suspend, and the
first-boot firmware provisioning, which upstream itself calls a draft.

## Expected on hardware (from upstream's notes, on GNOME)
| Works upstream | Partial or needs KDE work |
|---|---|
| Display 120 Hz, GPU, touch, S Pen | Fast charging (PPS) |
| Wi-Fi, Bluetooth, speakers, mics | Fingerprint: overlay for KDE exists, lock screen unsolved |
| Cameras, GPS, microSD, DisplayPort | Auto-brightness and flashlight tile |
| Light sleep (0.6-1.4 %/h) | Gyroscope not exposed, NPU unused |
| | Hardware video decode: works in x810-btwdroid, not in this kernel |

## Differences from the Fedora port
- Dropped: GNOME extensions, SELinux policy, dnf integration, adbd, the
  NetworkManager patches, the Mutter-only power key daemon (PowerDevil and
  logind handle the key).
- Galaxy Companion's update page and x86/Android subsystems need dnf and will not work.
- Firmware owned by linux-firmware is overridden from `/usr/lib/firmware/updates`.
