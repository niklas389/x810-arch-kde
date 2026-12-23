# Building on an x86-64 Arch laptop

The steps below were run on an Ubuntu host; the Arch package names are untested.

    sudo pacman -S --needed qemu-user-static qemu-user-static-binfmt
    curl -LO https://ca.us.mirror.archlinuxarm.org/os/ArchLinuxARM-aarch64-latest.tar.gz
    curl -LO https://ca.us.mirror.archlinuxarm.org/os/ArchLinuxARM-aarch64-latest.tar.gz.sig
    # Verify with key 68B3537F39A313B3E574D06777193F152BDBE6A6, then as root:
    mkdir -p work/builder && bsdtar -xpf ArchLinuxARM-aarch64-latest.tar.gz -C work/builder

In a chroot of `work/builder` (with /proc, /sys, /dev, /run and resolv.conf, and
this repository bind-mounted at /x810):

    pacman-key --init && pacman-key --populate archlinuxarm
    # Needed under qemu-user: add `DisableSandbox` to [options] in /etc/pacman.conf
    pacman -Rns linux-aarch64; pacman -Syu
    /x810/tools/build-packages.sh /out
    /x810/rootfs/build-rootfs.sh /out /new /out/rootfs.tar.zst

The image has no user and a locked root account; the installer will add one.
