# Arch Linux + KDE Plasma for the Galaxy Tab S9+ Wi-Fi (SM-X810)

Arch Linux ARM with Plasma on a mainline kernel. It runs on one tablet as the
only system since 2026-12-28; before that it ran beside One UI. The installer
can still do both.

**This is one person's project for one tablet.** Flashing the wrong file can
end a tablet for good: read [docs/SAFETY.md](docs/SAFETY.md) first.

| | |
|---|---|
| Kernel | Mainline Linux 7.4 with a patch series, largely from [fedora-galaxy-tab-s9-plus](https://github.com/kat1ewolf/fedora-galaxy-tab-s9-plus) ([patches](packages/linux-gts9p/patches/README.md)) |
| Device services | From the same project's signed RPMs, adapted |
| Desktop | Arch Linux ARM, Plasma 6.8 (Wayland), Plasma Login Manager, Plasma Keyboard, Galaxy Companion for Plasma |
| Samsung/Qualcomm firmware | Not included. Read from your own tablet at first boot |

- [docs/STATUS.md](docs/STATUS.md): what works, what does not, what was not checked
- [docs/PLAN.md](docs/PLAN.md): next steps, in order, and decisions
- [docs/SAFETY.md](docs/SAFETY.md): read before flashing anything
- [docs/BUILDING.md](docs/BUILDING.md): build it on an x86 Arch laptop
- [docs/ENCRYPTION-PLAN.md](docs/ENCRYPTION-PLAN.md): encrypted system with a PIN at boot
- [docs/FINGERPRINT-TODO.md](docs/FINGERPRINT-TODO.md): which commands the secure element may be sent
- [docs/FINGERPRINT-OVERLAY.md](docs/FINGERPRINT-OVERLAY.md): how Samsung lights the finger, and how this port does
- [docs/BOOTLOADER.md](docs/BOOTLOADER.md): why the unlock warning stays and the bootloader stays unlocked
- [docs/REMOVE-ANDROID.md](docs/REMOVE-ANDROID.md): giving Linux all of the storage
- [docs/log/](docs/log/): the dated record behind the status

The project's own files are MIT; packaged software keeps its own licenses.
