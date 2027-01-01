# Packages

Everything the tablet needs beyond Arch Linux ARM. How to build them is in
[docs/BUILDING.md](../docs/BUILDING.md#3-build-the-packages). The versions on the
tablet are in [docs/STATUS.md](../docs/STATUS.md).

"Port" is
[fedora-galaxy-tab-s9-plus](https://github.com/kat1ewolf/fedora-galaxy-tab-s9-plus)
by kat1ewolf. Its signed RPMs are repacked, or its sources built for Arch.

## Kernel and start

| Package | What it is | Origin |
|---|---|---|
| [`linux-gts9p`](linux-gts9p/patches/README.md) | Kernel, modules and boot images; `gts9p-encryption`; the check after each start | Mainline with the port's patches and ours |
| `gts9p-early-boot` | The ramdisks: `init`, encryption, access to the secure element | Ours |
| `unl0kr` | On-screen keyboard and number pad for the PIN | postmarketOS, with our changes |

## Hardware

| Package | What it is | Origin |
|---|---|---|
| `gts9p-device` | Services, firmware from the tablet, sound setup, power, GPS, swap | Port, with our additions |
| `gts9p-sensors` | Sensor DSP and `iio-sensor-proxy` | Port; `libssc` and the proxy built here with patches |
| `gts9p-camera` | `libcamera` with the tablet's sensors, and its PipeWire part | Port |
| `gts9p-fingerprint` | `libfprint` and `fprintd` with the reader under the display | Port, changed for One UI 9's firmware |
| `gts9p-fingerprint-target` | The target on the screen | Ours |
| `gts9p-speaker-dsp` | Speaker processing for PipeWire | Ours |
| `gts9p-battery-health` | Capacity, charge cycles, charge voltage by age | Ours |
| `gts9p-display-calibration` | Colour profile, from Samsung's tables on the tablet | Ours |
| `gts9p-wifi-firmware` | The Wi-Fi firmware that takes Samsung's calibration | Port |
| `lv2-bankstown` | Bass effect | Its own project |
| `qrtr`, `rmtfs`, `tqftpserv` | Services the DSPs need | Linux on Qualcomm |

## Desktop

| Package | What it is | Origin |
|---|---|---|
| `galaxy-companion-kde` | Galaxy Companion for Plasma | Ours, in [`companion-kde`](../companion-kde/README.md) |
| `galaxy-companion-gts9p` | The background services it uses | Port |
| `gts9p-pen-cursor` | Circle under the hovering pen; bound to one KWin version | Ours |
| `gts9p-screen-corners` | Rounded corners | Ours |

## Changed packages of Arch

These replace Arch's package of the same name. Each PKGBUILD says what differs.

| Package | Why |
|---|---|
| `networkmanager` | Keeps a Wi-Fi connection that stayed up during sleep |
| `ffmpeg` | Hands over the hardware decoder's pictures without a copy; AV1 |
| `vulkan-freedreno` | A fix from Mesa's main branch for wrong pictures in GTK 4; goes when Arch has it |
| `qqc2-desktop-style` | Lets the S Pen drag scroll bars in KDE's touch-friendly apps |
| `gtk2` | Needed by Steam; no longer in Arch's repositories |

## Applications

| Package | What it is |
|---|---|
| `steam-arm64` | Valve's Steam client for ARM64; downloaded at its first start |
| `steam-guest-mesa` | Graphics drivers for x86 Linux games in Steam |
| `obsidian` | The publisher's ARM64 build |
| `1password-updater` | Installs 1Password's ARM64 build and keeps it up to date: `sudo 1password-update --install` |

## Repository

| Package | What it is |
|---|---|
| `x810-keyring` | The key of our signed repository, and `x810-repo`, which sets it up |
