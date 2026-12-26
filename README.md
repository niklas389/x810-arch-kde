# Arch Linux + KDE Plasma for the Galaxy Tab S9+ Wi-Fi (SM-X810)

Dual boot beside One UI, on a mainline kernel. **Status: the image builds and
boots in a VM. It has never run on a tablet, and there is no installer yet.**

| | |
|---|---|
| Kernel, boot images, device services | Repackaged from the signed RPMs of [fedora-galaxy-tab-s9-plus](https://github.com/kat1ewolf/fedora-galaxy-tab-s9-plus) |
| Base and desktop | Arch Linux ARM, Plasma 6.8 (Wayland), SDDM, Plasma Keyboard |
| Samsung/Qualcomm firmware | Not included. Read from your own tablet at first boot |

- [docs/STATUS.md](docs/STATUS.md): what is proven, what is not, hardware expectations
- [docs/PLAN.md](docs/PLAN.md): next steps, in order
- [docs/SAFETY.md](docs/SAFETY.md): read before flashing anything
- [docs/BOOTLOADER.md](docs/BOOTLOADER.md): why the unlock warning stays and the bootloader stays unlocked
- [docs/BUILDING.md](docs/BUILDING.md): build it on an x86 Arch laptop

The project's own files are MIT; packaged software keeps its own licenses.
