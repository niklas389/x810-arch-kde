# Arch Linux and KDE Plasma on the Galaxy Tab S9+

Arch Linux ARM with the Plasma desktop and a mainline Linux kernel, for the
Samsung Galaxy Tab S9+ Wi-Fi (**SM-X810**). It runs as the tablet's only
system: touch, S Pen, sound, cameras, fingerprint reader and an encrypted
storage that opens with a PIN.

![Plasma on the tablet, with System Settings open](docs/images/desktop.jpg)

> [!WARNING]
> **This is a personal project, built and tested on a single tablet.** There is
> no ready-made image and no support. Flashing the wrong file can make a tablet
> permanently unusable, and One UI 8 and later remove the option to unlock the
> bootloader. Read [docs/SAFETY.md](docs/SAFETY.md) before you flash anything.

## What works

| Area | State |
|---|---|
| Display | 120 Hz, smooth scrolling, touch, automatic brightness, graphics acceleration (Adreno 740) |
| S Pen | Pressure, button, hover |
| Wi-Fi and Bluetooth | Work, also after sleep |
| Sound | Speakers with Samsung's tuning, microphones |
| Cameras | All three |
| Fingerprint | Lock screen and `sudo`; the first login after a start takes the password |
| Encryption | Whole system, opened with a PIN or a recovery key at the start |
| USB-C | Monitor up to 4K at 60 Hz, storage, network to a computer |
| Video | H.264, HEVC, VP9 and AV1 decoded in hardware |
| Sleep | Works; the battery loses about 0.85 % per hour |
| Applications | Arch Linux ARM's packages, Steam for ARM64, Obsidian |

Known problems include a higher power draw than Android's, also in sleep. The
full list is in [docs/STATUS.md](docs/STATUS.md).

## Galaxy Companion

The tablet's own settings, such as pen actions, charging limit, screen colours
and encryption, are in one application. It is a Plasma version of
[Galaxy Companion](https://github.com/kat1ewolf/galaxy-companion);
see [companion-kde](companion-kde/README.md).

| | |
|---|---|
| ![S Pen page](docs/images/companion-pen.png) | ![Display and touch page](docs/images/companion-display.png) |
| ![Battery page](docs/images/companion-battery.png) | ![Encryption page](docs/images/companion-encryption.png) |

<sub>Rendered by the application's tests with made-up values.</sub>

## Encryption with a PIN

The tablet asks for a PIN before the system starts. As on Android, the
tablet's secure element limits how often a PIN can be guessed, and the storage
controller does the encrypting, so it costs little speed.

![The prompt at the start, with the number pad](docs/images/startup-pin.png)

<sub>Photographed in a virtual machine, with test data.</sub>

[docs/ENCRYPTION.md](docs/ENCRYPTION.md) explains how to set it up, what it
protects against and what it does not.

## Building and installing

Everything is built on an x86-64 Arch Linux computer, without root:

1. Read [docs/SAFETY.md](docs/SAFETY.md) and back up the tablet's partitions.
2. Build the packages, the kernel and the installation ZIP:
   [docs/BUILDING.md](docs/BUILDING.md).
3. Install from a custom recovery:
   [docs/REMOVE-ANDROID.md](docs/REMOVE-ANDROID.md). It describes how it went
   on this one tablet and is not a general guide.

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
