# Arch Linux and KDE Plasma on the Galaxy Tab S9+

A full desktop on the Samsung Galaxy Tab S9+ Wi-Fi (**SM-X810**): Arch Linux
ARM with KDE Plasma and a mainline Linux kernel. Touch, S Pen, speakers,
cameras and the fingerprint reader work, and a PIN protects your encrypted
data from the moment the tablet starts.

![Plasma on the tablet, with System Settings open](docs/images/desktop.jpg)

> [!WARNING]
> **This is a personal project, built and tested on a single tablet.** There is
> no ready-made image and no support. Flashing the wrong file can make a tablet
> permanently unusable, and One UI 8 and later remove the option to unlock the
> bootloader. Read [docs/SAFETY.md](docs/SAFETY.md) before you flash anything.

## What works

| Area | State |
|---|---|
| Display | 120 Hz with adaptive refresh rate, touch, automatic brightness, hardware-accelerated graphics (Adreno 740) |
| S Pen | Pressure, tilt, button, hover |
| Wi-Fi and Bluetooth | Reliable, including after sleep |
| Sound | Four speakers with Samsung's sound tuning, microphones |
| Cameras | All three |
| Fingerprint | Unlocks the screen and confirms `sudo`; the first sign-in after a restart needs the password |
| Encryption | The whole system, unlocked at startup with a PIN or recovery key |
| USB-C | Monitors up to 4K at 60 Hz, storage devices, network connection to a computer |
| Video | Hardware decoding for H.264, HEVC, VP9 and AV1 |
| Sleep | Uses less than 0.3 % of the battery per hour |
| Applications | Everything in Arch Linux ARM, plus Steam for ARM64 and Obsidian |

While the screen is on, the tablet still uses more power than with Android.
For details and all known limitations, see [docs/STATUS.md](docs/STATUS.md).

## Galaxy Companion

Everything that makes the tablet special, in one app: S Pen actions, battery
protection, screen mode, sound, fingerprints and encryption. It brings
[Galaxy Companion](https://github.com/kat1ewolf/galaxy-companion) to KDE
Plasma. [Learn more](companion-kde/README.md).

| | |
|---|---|
| ![S Pen page](docs/images/companion-pen.png) | ![Display and touch page](docs/images/companion-display.png) |
| ![Battery page](docs/images/companion-battery.png) | ![Encryption page](docs/images/companion-encryption.png) |

<sub>Simulated screens with sample data.</sub>

## Encryption with a PIN

Your data stays locked until you enter your PIN at startup. As on Android, the
tablet's secure element slows down anyone who tries to guess it, and the
storage controller handles the encryption, so the tablet stays fast.

![The prompt at the start, with the number pad](docs/images/startup-pin.png)

<sub>Captured in a virtual machine with sample data.</sub>

To set it up, and to learn what it protects against and what it doesn't, see
[docs/ENCRYPTION.md](docs/ENCRYPTION.md).

## Building and installing

You need a computer with Arch Linux (x86-64). Root access isn't required.

1. Read [docs/SAFETY.md](docs/SAFETY.md) and back up the tablet's partitions.
2. Build the packages, the kernel and the installation ZIP:
   [docs/BUILDING.md](docs/BUILDING.md).
3. Install from a custom recovery:
   [docs/REMOVE-ANDROID.md](docs/REMOVE-ANDROID.md). This describes the
   installation on one tablet and isn't a general guide.

Samsung's and Qualcomm's firmware is not included. The system reads it from
the tablet itself at the first start.

## How it is put together

| Part | What it is |
|---|---|
| Kernel | Mainline Linux 7.4 with a [patch series](packages/linux-gts9p/patches/README.md), built by `packages/linux-gts9p` |
| Early boot | Own start-up environment that opens the encrypted storage: `packages/gts9p-early-boot` |
| Device support | Sound, sensors, cameras, fingerprint and power: the `packages/gts9p-*` [packages](packages/README.md) |
| Desktop | Arch Linux ARM with Plasma 6.8 on Wayland |
| Image | `rootfs/` lists the packages, builds the system image and checks it |
| Tools | [`tools/`](tools/README.md) holds the build, backup and recovery scripts |

[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) shows how these parts work together.

## Documentation

| Document | Contents |
|---|---|
| [STATUS](docs/STATUS.md) | What works, known problems, what is installed |
| [ARCHITECTURE](docs/ARCHITECTURE.md) | How the parts fit together, from the power key to the desktop |
| [PLAN](docs/PLAN.md) | Open tasks and decisions |
| [SAFETY](docs/SAFETY.md) | What must never be flashed, and what to save first |
| [BUILDING](docs/BUILDING.md) | Building packages, kernel and image |
| [ENCRYPTION](docs/ENCRYPTION.md) | Using the encryption, the PIN and the recovery key |
| [REMOVE-ANDROID](docs/REMOVE-ANDROID.md) | Giving Linux the whole storage |
| [STORAGE-SPEED](docs/STORAGE-SPEED.md) | Measurements with and without encryption |

Background, for work on the internals:

| Document | Contents |
|---|---|
| [Kernel patches](packages/linux-gts9p/patches/README.md) | What each group of patches is for |
| [Packages](packages/README.md) | What each package is and where it comes from |
| [Tools](tools/README.md) | What each script does |
| [ENCRYPTION-PLAN](docs/ENCRYPTION-PLAN.md) | Design of the encryption |
| [ENCRYPTION-PIN-ANALYSIS](docs/ENCRYPTION-PIN-ANALYSIS.md) | Why the PIN goes through the secure element |
| [ENCRYPTION-PIN-BUILD](docs/ENCRYPTION-PIN-BUILD.md) | The secure element's interface for the PIN |
| [FINGERPRINT-TODO](docs/FINGERPRINT-TODO.md) | Which commands the secure element may be sent |
| [FINGERPRINT-OVERLAY](docs/FINGERPRINT-OVERLAY.md) | How the under-display reader is lit |
| [BOOTLOADER](docs/BOOTLOADER.md) | Why the unlock warning stays |
| [Logs](docs/log/) | The dated record behind all of this |

## Credits

The port builds on
[fedora-galaxy-tab-s9-plus](https://github.com/kat1ewolf/fedora-galaxy-tab-s9-plus)
by kat1ewolf, which most of the kernel patches and device services come from,
and on
[postmarketos-galaxy-tab-s9-ultra](https://github.com/agcarbajo/postmarketos-galaxy-tab-s9-ultra)
by agcarbajo. The on-screen keyboard at the start is postmarketOS's
[unl0kr](https://gitlab.postmarketos.org/postmarketOS/buffybox).

## License

The project's own files are under the [MIT License](LICENSE); kernel patches
are GPL-2.0-only. Packaged software keeps its own licenses. The wallpaper in
the first picture is KDE's.

Not affiliated with Samsung, Qualcomm, Arch Linux or KDE.
