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

## Seen on the tablet (read-only over adb, no root, 2026-12-23)
- Android 17 / **One UI 9.0**, build `X810XXS6FZL2`, kernel 5.15.197. Not 8.5.
- `abl` is `X810XXS5CYG1` (`ro.boot.rp=5`), bootloader unlocked (`orange`), no root.
- `vbmeta`, `dtbo`, `optics`, `prism` are stock FZL2: the AVB digest computed from
  the firmware archive equals `ro.boot.vbmeta.digest`. `boot` reports FZL2 too.
  `init_boot`, `vendor_boot`, `recovery` could not be read; assumed stock.
- Storage is not split: 87 partitions, `userdata` = sda34 (224 GiB, 71 GiB used),
  no `linuxroot`.
- Firmware the provisioner needs:
  - vendor (on the tablet): GPU, speaker protection, keyboard, Bluetooth, Wi-Fi
    (`qca6490/bdwlang.elf`, `amss20.bin`, `m3.bin`, `regdb.bin`), 35 sensor configs,
    `sns_reg_config`: all present. `bdwlang.elf` has the layout and checksum
    the Wi-Fi calibration step expects.
  - apnhlos and dsp (from the FZL2 archive, not the tablet): `adsp.mdt`,
    `cdsp.mdt`, `cdsp/fastrpc_shell_3`, the five ADSP sensor libraries: present.
  - With root: persist has the sensor registry (175 entries, `sns_reg_config`,
    `sns_reg_version`); the fingerprint sources exist (`spss1p`, the vendor
    binaries, Android 17's bootstrap libraries). Whether Android 17's libraries
    run under the port's fingerprint stack is not known.
- Not done: `gts9p-firmware-provision --check` itself, which needs Linux on the
  tablet.

## Writes to the tablet
- 2026-12-23: `init_boot` <- stock FZL2 `init_boot` patched with Magisk v31.1
  (`heimdall flash --INIT_BOOT`, nothing else). The `abl` accepted it. One UI
  then booted to recovery, called the user data unreadable and needed a factory
  reset, although `vbmeta` was not changed. Magisk then rewrote `init_boot`
  itself twice from the app. Root over adb works (Shell allowed in Magisk).
- `boot vendor_boot dtbo recovery vbmeta vbmeta_system` on the tablet are
  byte-identical to the FZL2 archive; `abl` contains `X810XXS5CYG1`.

- 2026-12-23: `recovery` <- `TWRP-gts9p-V2.img`, `vbmeta` <- upstream's disabled
  vbmeta (flags 2), with heimdall; Android keeps `vbmeta` read-only, so `dd` from
  rooted One UI is not an option. Result: **boot loop** into recovery (logo,
  unlocked warning, black screen), no USB device, no refusal message from
  `abl`. Download Mode still works. Open: whether the TWRP kernel (5.15.94,
  2024) or the disabled vbmeta is the cause.

## One UI 7 vs One UI 9 `devcfg` (analysis on the laptop, 2026-12-23)
An XDA report says kernels boot again with One UI 7's `devcfg`. The two files
(CYG1, FZL2) have identical code, including Samsung's uH hypervisor, and the
same anti-rollback version (1). The differences are configuration:
- Serial engine `0x12` = `qupv3_se10_i2c` = `i2c@888000` (Samsung's K250A
  secure element at 0x23) went from the kernel (I2C, FIFO) to TrustZone, with
  its DMA channel `0x4e`, and a `secure_i2c_dev` / `i2c_device_10` entry was added.
- One UI 9's `dtbo` gained fragments that disable that bus and `k250a@23`.
- TWRP V2's own `recovery_dtbo` (and One UI 7's `dtbo`) enable the bus.
Likely cause of the loop: a kernel that touches the bus is reset by TrustZone.
Not proven. Upstream's fingerprint stack uses `/dev/k250a`, so the mainline
device tree probably enables the bus too: check before the first Linux boot.
`TWRP-gts9p-V2-se10off.img` (only the bus set to `fail`) was flashed to
`recovery` and **looped the same way**. The full device-tree diff shows that
Samsung changed three things for One UI 9, all for this bus:
- `dtbo`: `qupv3_se10_i2c` disabled (K250A becomes a platform device);
- `dtbo`: `&tlmm qcom,gpios-reserved` gains GPIO 64 and 65 (`0x40 0x41`);
- base dtb: `gpi-dma@800000 qcom,gpii-mask` `0x3e` -> `0x1e` (channel 5).
`device/twrp/TWRP-gts9p-V2-tzfix.img` has all three. **Flashed to `recovery`
on 2026-12-23: TWRP 3.7.1 boots**, screen and adb work (kernel 5.15.94, `abl`
CYG1, disabled vbmeta accepted). So the old `abl` at K6 runs an unsigned
recovery, and the cause of the loop is confirmed. The mainline device tree
needs the same three (`gpio-reserved-ranges` for GPIO 64-65, the GPI channel
mask, `i2c10` off) before the first Linux boot; `/dev/k250a` will be missing.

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
- For One UI 8/9 firmware (TrustZone owns the K250A bus): the boot set's device
  tree reserves GPIO 64-65 and masks GPI DMA channel 5
  (`packages/linux-gts9p/patch-bootset.py`), the K250A module `snvm` is removed
  and blocked, and the fingerprint services are not enabled. Checked off the
  tablet only.
- USB: a network gadget for SSH instead of upstream's adb/MTP gadget.

## Installation ZIPs (2026-12-23, built on the laptop, not yet used)

- `tools/make-install-zip.sh` made `device/install/arch-kde-sm-x810.zip` and
  `split-ufs-sm-x810-android50.zip` with upstream's `configs/twrp/gts9p`
  installers. Checked on the laptop: image passes `e2fsck`, ZIP hashes match,
  boot images in the ZIP carry the device-tree patch.
- Checked read-only on the tablet in TWRP: device `gts9p`, `SM-X810`, sda GUID
  and `userdata` start (3568128) are what the split script expects; `sgdisk`,
  `mke2fs`, `e2fsck`, `make_f2fs`, `unzip`, `sha256sum` are present.
- Not yet seen on the tablet: the split, the install, any Linux boot.

## First Linux boot (2026-12-23, seen on the tablet)

- Split run from TWRP: `userdata` and `linuxroot` 112 GiB each; table backup in
  `device/split-2026-12-23/`. Install ZIP written and verified by the installer;
  boot partitions read back equal to the built set; Android's set saved in
  `/var/lib/gts9u-boot-sets/android` ("One UI 9").
- Kernel 7.2.9 boots with the patched device tree, no reset. Root on `sda35`,
  grown to 111G. First boot copied 350 firmware files and restarted by itself.
- Over USB: gadget `1d6b:0104`, laptop got 10.66.0.19, SSH login as the owner works.
  `systemctl is-system-running`: running, no failed units.
- SDDM failed three times starting X and left the console on screen; with
  `DisplayServer=wayland` (now in the overlay, applied by hand on the tablet) the
  autologin Plasma Wayland session starts (seen in `loginctl`/`ps`, not yet
  confirmed on the screen). GPU node present (`adreno`), `DSI-1` connected.
- Open: on the second boot the USB gadget connected twice and dropped for the
  rest of that boot (4 min); the third boot is stable. Not tested: Wi-Fi,
  Bluetooth, audio, touch, sensors, cameras, suspend.

### Hardware survey over SSH, third boot (2026-12-23, on the tablet)

- Plasma Wayland on the panel (owner saw it). EGL renderer `Adreno (TM) 740`.
- Up: 8 CPUs with cpufreq, 10 GiB RAM, zram; `modem` and `adsp` remoteprocs
  running (`cdsp` offline); Wi-Fi scan sees 2.4 and 5 GHz networks (not yet
  connected); Bluetooth powered, scan found devices; touchscreen, Wacom EMR,
  power/volume keys and vibrator as input devices; battery and USB supplies;
  backlight; 38 thermal zones; camera subsystem and three relay devices exist
  (no picture taken); `snvm` not loaded, no `/dev/k250a`.
- Broken: sound. No card: `qcom/sm8550/Samsung-Galaxy-Tab-S9-Plus-tplg.bin` is
  missing. Upstream takes it from the SM-X910 release image at build time, not
  from the tablet, so first boot cannot provide it. `gts9p-speaker-protection`
  and `ubuntu-gts9u-audio-session@1000` fail as a result.
- Unknown: sensors (services active, SSC ready; reading them needs the local
  session), `socinfo` files from the X910 release also absent, cameras, suspend,
  Wi-Fi connection, clock (no network yet, shows 20 December).

### Sound (2026-12-23, on the tablet)

- With the SM-X910 release's topology installed as
  `Samsung-Galaxy-Tab-S9-Plus-tplg.bin` (and its `socinfo` files) the card
  `Samsung-Galaxy-Tab-S9-Plus` appears, speaker protection applies the
  calibration to all four amplifiers, brownout protection is on, and PipeWire
  has the `gts9p-speakers` sink and the digital microphones. No failed units.
  Owner: sound plays from all four speakers.
- `tools/fetch-ultra-files.sh` fetches both for the image build
  (`work/ultra-files/`, copied by `rootfs/build-rootfs.sh`). The installed
  tablet got them by hand; the image in `device/install/` predates this and the
  SDDM Wayland fix.
- CPU boost: `cpufreq/boost` is 0 in the balanced profile; upstream enables the
  3.36 GHz step only in Performance. Not tested.

### Owner checks and follow-ups (2026-12-23, on the tablet)

- Owner: rotation, microphones and the on-screen keyboard work; sleep and wake
  work (journal: two s2idle cycles, 0 failures).
- Power key opened the logout dialog; `/etc/xdg/powerdevilrc` now sets it to
  sleep (overlay and tablet; not yet confirmed by the owner).
- The lock screen started `fprintd`, which pulled in `ubuntu-gts9u-qcomtee` and
  `ubuntu-gts9u-fingerprint-secure`; both failed (the `snvm` block held, no
  reset). Both are now masked (overlay and tablet).
- Not tested: cameras, GPS, Bluetooth pairing/audio, USB host, DisplayPort,
  keyboard cover, Performance boost, switching back to One UI.

### More owner tests (2026-12-23, on the tablet)

- Owner: power key sleeps and wakes; a Bluetooth keyboard and mouse pair and work.
- CPU boost: tuned 2.29 could not set it ("Neither per-policy boost nor
  intel_pstate no_turbo is available"). With the profiles writing
  `/sys/devices/system/cpu/cpufreq/boost` instead, Performance gives the prime
  core 3.36 GHz (read from sysfs). Fixed on the tablet and in `gts9p-device` 5.
- pacman on the tablet failed (kernel has no Landlock); `DisableSandbox` set on
  the tablet and in the image build. `snapshot` and `gnome-maps` installed there.
- USB-C monitor (owner): no picture. The tablet became USB host and power
  source for 44 s, no device and no DisplayPort alternate mode appeared. The
  port advertises DP (`port0.0` svid ff01). Cause unknown; the PD log of that
  attempt was lost (the tcpm debugfs log empties when read).
- Automatic screen locking is off on the tablet for testing.

### Camera, GPS, pacman sandbox (2026-12-23, on the tablet)

- Camera: Snapshot found no camera. Cause: Arch Linux ARM has no `/usr/lib64`,
  and upstream's Fedora libcamera looks for its IPA module in
  `/usr/lib64/libcamera/ipa` ("No IPA found", software ISP not created). With
  `/usr/lib64 -> lib` (tablet by hand; `gts9p-device` 5) the IPA errors are gone
  and a PipeWire capture from the rear camera returns real frames (dark: the
  tablet lay on its back). Not yet seen in an app by the owner.
- GPS: modem LOC service up, `gts9p-gnssd` tracks while a client is connected,
  but no position in 40-60 s indoors (0 NMEA sentences). Not tested outdoors.
- pacman: `DisableSandboxFilesystem` is enough (kernel lacks
  `CONFIG_SECURITY_LANDLOCK`); the download user and syscall filter stay on.
- USB-C monitor: works with this tablet under One UI (owner), so cable and
  monitor are fine. Linux side still undiagnosed.

### USB-C monitor, second attempt (2026-12-23, on the tablet)

- Owner: all three cameras work in Snapshot (with the `/usr/lib64` link).
- TCPM log of the monitor attempt: the tablet becomes source, PD contract
  5 V/900 mA, identity `2109:0103`, SVID `ff01`, DP mode entered, Status Update
  and Configure both acknowledged. Then nothing for 2-29 s until the monitor
  drops CC and retries (three rounds). `DP-1` stays disconnected, no `msm_dp`
  message. So the alternate mode is negotiated; what is missing is hot-plug or
  the link after it. Cause not known.
- Kernel lockdown is forced to `integrity`, so dynamic debug cannot be switched
  on. `/var/tmp/dpwatch.sh` on the tablet records the altmode sysfs state.
- Kernel: upstream builds Linux v7.2.9 with 85 patches (72 files, about 9000
  added lines), 44 out-of-tree driver files (about 22000 lines) and its own
  device tree. Mainline and Arch Linux ARM are at 7.4 today.
- Third monitor attempt, watched over Wi-Fi: DP alternate mode configured
  (pin assignment C), the monitor keeps `hpd=0`, `DP-1` disconnected. The
  tablet is power source (its only source PDO is 5 V/900 mA) and the battery
  discharges at about 1.06 A meanwhile. Open: is the monitor bus-powered and
  short of power? Reading `/sys/kernel/debug/dri/*/DP-1/*` while disconnected
  oopses in `msm_dp_test_active_show` (only the reading process dies).

### Evening of 2026-12-23 (on the tablet)

- `gts9p-camera` 0.7.2.53-2 is built from source for Arch (libcamera commit
  62d4bfc + 16 patches, PipeWire plugin, v4l2-relayd). Installed on the tablet,
  `/usr/lib64` link removed again: `cam -l` lists the three cameras and loads
  the tuning files, no IPA error. Owner retest in an app pending.
- Monitor: after the owner power-cycled the monitor it came up as power source
  (9 V/2.2 A to the tablet), HPD arrived, picture shown. Owner: wrong
  resolution/aspect (should be 4K 16:9); replugging did not bring the picture
  back. The earlier lag and crackling were mine: `drm.debug` was on.
- Restarting PipeWire logs `fsgen already disabled/unprepared` clock warnings
  (kernel, audio clock refcount). Sound kept working.
- Samsung speaker tuning: the vendor partition has `etc/SoundBoosterParam.txt`
  (text: per-volume-step parametric EQ rows and multiband dynamics rows),
  `firmware/SoundBoosterParam.bin`, `dax_param.bin`, `etc/dolby/dax-default.xml`
  and the processing libraries. Private copies for study are on the tablet in
  `/var/lib/x810-audio-research/` (never to be committed). Not yet interpreted.
- Speaker tuning source confirmed: `SoundBoosterParam.txt` is read by Samsung's
  own `lib_SoundBooster_ver1100.so` (EQ, DRC, bass, stereo/mono), not by Dolby
  (`dax-default.xml`, `dax_param.bin`, separate library). Decoding in progress.
- Fingerprint, static analysis only (nothing run on the tablet): upstream's
  flow has Linux carry signed requests between `hwvault` and the K250A, on
  every fprintd open: impossible here, the bus is TrustZone's. The One UI 9
  `hwvault` trusted app (from our `apnhlos` backup) contains its own K250A I2C
  driver and new commands (`KV2_INIT`, `KV1_GET_CRED`, ...) that the One UI 7
  build (CYG1 firmware archive) lacks. So One UI 9 reads the secure element
  from the secure side; a Linux path without `snvm` looks possible. Command
  numbers and call order not yet known.
- Sleep crash (on the tablet): suspend entry (s2idle) at 21:15:15, no resume
  logged, fresh boot around 21:44 (owner: it had restarted and stayed off). No
  crash record: the kernel has ramoops built in but the device tree has no
  ramoops region. That boot carried an oops from my debugfs read (taint D) and
  had the monitor attached, so it is not a clean data point. After the reboot
  `ubuntu-gts9u-panel-coldboot-recover` failed once (`pm_test` cycle timed
  out); panel state reads On. Upstream reports long s2idle sleeps as reliable.
- `SoundBoosterParam.txt` is Samsung's own tuning, not Dolby's: it is opened by
  `lib_SoundBooster_ver1100.so` (effect `soundbooster_plus`); Dolby is the
  separate `dap` effect with `dax-default.xml`/`dax_param.bin`.
- Rebuild with today's fixes (build host): `gts9p-device` 1.0.935-5 and the
  rootfs tarball rebuilt, `rootfs checks passed`, no `/usr/lib64` in the tree,
  topology file and Wayland SDDM config present. The install ZIP in
  `device/install/` is still the old one (re-making it issues a new password).
  On the tablet: `gts9p-device` -5 installed with pacman, tuned restarted.
- Speaker tuning from Samsung's table (build host only, not yet heard on the
  tablet): `gts9p-device` 1.0.935-6 ships `gts9p-speaker-tuning`, which reads
  `SoundBoosterParam.txt` from the vendor partition on the tablet and writes
  the "Speakers" graph to `/var/lib/gts9p-arch/speakers.conf`. Taken exactly:
  70 Hz 4th-order high-pass and ten EQ bands per channel (sets A = left,
  B = right, rows `xLH`/`xLA`). Approximated: dynamics (LSP eight-band
  compressor for Samsung's twelve-band one, level calibration unverified) and
  the output limiter. Left out: Samsung's boost for quiet signals, sets C/D
  (Samsung's library does not read them either), bankstown. Open: which mode
  and which of the two tables (`.txt` or `firmware/SoundBoosterParam.bin`,
  whose values differ) One UI really uses; only a look at One UI's log can
  tell. Format analysis: `device/audio-research/FORMAT-NOTES.md` (private).
- On the tablet, 22:36: `gts9p-device` -6 installed, `gts9p-speaker-tuning`
  read the vendor table and wrote the graph; after a WirePlumber restart the
  `gts9p-speakers` sink carries Samsung's values (s1L +6 dB, 70 Hz high-pass,
  limiter 0.794) and is linked to the speaker sink. Not yet heard by the owner.
  pacman -U did not enable the new service on upgrade (enabled by hand).
- Second long sleep (22:03 to 22:35, clean boot) resumed normally.
- Owner, on the tablet: speakers sound better with the chain from Samsung's
  table than with upstream's.
- Owner, on the tablet (2026-12-24): all three cameras work with the native
  `gts9p-camera` package; the rear main camera's focus motor clicks audibly.
- Monitor attempt 5 (on the tablet): monitor (PD identity 2109:0103) attaches
  as power sink (Rd; Try.SNK saw no Rp), requests 5 V/900 mA, DP alt mode is
  entered and configured, no HPD follows, DP-1 stays disconnected. A power
  role swap requested from the tablet (`power_role` = sink) is answered with
  PD "Wait" every time (5 tries). Logs: `/var/tmp/tcpm-mon3..6.log`.
- Build host, 2026-12-24: `tools/patch-twrp-tzfix.py` replaces the scratch
  script; run on the unpacked stock TWRP it reproduces the device trees of the
  flashed `TWRP-gts9p-V2-tzfix.img` byte for byte and refuses a second run.
  `gts9p-device` recipe is at pkgrel 7 (enables the speaker tuning service on
  upgrade); not built yet. `tools/collect-oneui.sh` is written for the next
  One UI boot and untested until then.
- Sleep with the monitor attached hangs (on the tablet, owner: three times;
  journal: boots ending 2026-12-23 21:15:15, 2026-12-24 00:56:45 and 00:59:49
  each stop at `PM: suspend entry (s2idle)`). In all three the tablet was the
  USB-C power source with DisplayPort mode configured. The one long sleep that
  resumed (22:03 to 22:35) had a charger attached instead. Stage of the hang
  not yet narrowed (`/sys/power/pm_test` would do it).
- Fingerprint (build host only): owner's One UI 9 patch and probe reviewed;
  the patch sends HwVault commands 0x2714, 0x2715, 0x2760, 0x2762, 0x277b and
  the probe 0x2760, 0x2774, 0x2775, 0x277b, all on the allowlist of
  docs/FINGERPRINT-TODO.md. `gts9p-fingerprint` recipe rewritten to build
  libfprint and the secure owner from source with the patch (TODO 1).
- For the next image (build host only, not built, not seen on the tablet):
  login manager switched from SDDM to `plasma-login-manager`
  (`plasmalogin.service`; its greeter runs KWin on Wayland with
  plasma-keyboard, so the SDDM Wayland config is gone; autologin goes to
  `/etc/plasmalogin.conf.d/`, section `[Autologin]`, read from its 6.8.4
  source). KDE apps added: plasma-camera, marble-maps, gwenview, okular, kate.
  `gts9p-fingerprint` builds libfprint and the secure owner from source with
  the two patches; `check-hwvault-commands` passes in the build.
- On the tablet, 2026-12-24: `plasma-login-manager` 6.8.4 installed, SDDM
  disabled (still installed), `plasmalogin.service` started: autologin from
  `/etc/plasmalogin.conf.d/20-x810-autologin.conf` opened the Plasma Wayland
  session (journal: "Session started true", kwin_wayland and plasmashell
  running). Greeter and its on-screen keyboard not yet seen (needs a logout).
- Build host: `gts9p-fingerprint` 1.94.100.935-1 built from source. In the
  new binaries the `/dev/k250a` path is gone and the allowlist refusal is
  present (libfprint and secure owner); the driver's 10 offline tests pass.
  Differences to the RPM repack: no typelib, adds headers and pkg-config file.
  Probe built with the same patches (`work/out/el721-kv2-probe`), not run.
  Read-only on the tablet: `/dev/tee0` exists, `qcomtee` module loaded,
  `hwvault.b00…` present in `/var/lib/ubuntu-gts9u/fingerprint/firmware`.
- Fingerprint probe, on the tablet 2026-12-24 (owner's go; monitor unplugged;
  `qcom_spss_irq` loaded by hand for `/dev/qsee_ipc_irq_spss`): the One UI 9
  `hwvault` TA loads. `KV2_INIT` fails inside the TA: `star_open` succeeds,
  then `ese_i2c_send: qsee_i2c_write() failed! Return val = -1`, `grdg_init
  failed`, `kv2init err -3123969`. `KV2_TEST_I2C` returns 1000. `KV2_GET_INFO`
  and `KV1_GET_RAMDON` then fail at transport level (result -90). No reset, no
  kernel messages. Logs: `/var/tmp/kv2-probe.log`, `kv2-probe2.log`.
  Likely cause (from files, not tested): the chip has no power. Stock One UI 9
  `dtbo` has `k250a_platform` (`sec_k250a_platform_misc`, status ok) with
  `1p8_pvdd-supply = pm_v6g_l2`, i.e. Samsung's kernel still switches the
  1.8 V rail while TrustZone does the I2C; here the removed `snvm` module was
  the only thing that voted for that rail (PM8550VS-G LDO2, via RPMh).
- Password logins on the tablet fail in `pam_unix` (wrong password as typed);
  no faillock entries. The same password works over SSH.
- Power-only module for the K250A rail: not built. The running kernel
  (upstream's RPM build) has `CONFIG_MODULE_SIG=y` with a build-time key and
  lockdown forced to `integrity`, so it refuses modules not signed by that
  key; there is no kernel-devel package either. Upstream's own driver also has
  an option to keep the bus's "main"/"dma" clocks on for TrustZone
  (`CONFIG_SEC_SNVM_I2C_CLOCK_CONTROL`), so clocks may be needed besides the
  rail. Both need our own kernel build.
- Build host, 2026-12-24: own kernel build works (`tools/build-kernel.sh`,
  x86_64 builder `work/kbuilder`, clang 23.1.7): upstream's pinned Linux 7.2.9
  and patches at clone HEAD, release name `7.2.9-x810`, own module signing key
  (stays in `work/kbuilder`, never published). Config equals the running
  kernel's except compiler version. 64 upstream modules without `snvm`, plus
  `gts9p_k250a_power` (rail only: PM8550VS-G LDO2 via RPMh, no bus/pin/reset
  access). Boot set by upstream's script: `init_boot` and `dtbo` byte-identical
  to the installed ones, vendor ramdisk content identical, device tree is
  upstream HEAD's (120 bytes larger than the installed one) with the One UI 9
  fix applied and verified. Result in `work/kernel-own`. Not on the tablet.
- On the tablet, 2026-12-24: own kernel `7.2.9-x810` installed (owner's go;
  `gts9p-kernel-install` wrote `boot` and `vendor_boot`, previous images in
  `/var/lib/gts9p-kernel/previous` and in `work/new` on the laptop; modules
  copied by hand to `/usr/lib/modules/7.2.9-x810`, old `7.2.9-dirty` tree
  kept). Boots: Plasma, Wi-Fi, three cameras listed. The larger device tree is
  accepted by the bootloader.
- Fingerprint probe with `gts9p_k250a_power` loaded (rail on, 1800 mV): the
  secure element answers. `KV2_INIT` returns 0, `KV2_GET_INFO` returns 0 with
  chip string `S3K250A_REV2` and "initialized=1, i2c_connected=1". So power
  was the missing piece; bus clocks are not needed. `KV2_TEST_I2C` still
  returns 1000 (meaning unknown). `KV1_GET_RAMDON` comes back with status 0
  and size 0: no nonce, to be looked at before the driver can work. Log:
  `/var/tmp/kv2-probe3.log`. fprintd and the secure owner not started yet.
- Fingerprint probe, on the tablet 2026-12-24, further runs on `7.2.9-x810`:
  a second probe run without cycling the rail fails in `KV2_INIT` ("failed to
  receive response", -5); after `rmmod`/`modprobe gts9p_k250a_power` (rail
  off/on) it works again. So the element wants a power cycle per session, as
  upstream's driver did (the probe also never sends `KV2_DEINIT`; which of the
  two matters is open). After a power cycle `KV1_GET_RAMDON` returns status 0
  and a 32-byte nonce, with only hwvault loaded (no keymaster/SPU setup) - but
  under tag `0x0200000b`, not `0x0200000a`: patch
  `0003-el721-qtee-kv1-nonce-reply-tag.patch` (package pkgrel 2, not rebuilt).
  Not tested: `KV1_GET_CRED` (whether the stored credential survived the
  factory reset), fprintd, the secure owner. Logs `/var/tmp/kv2-probe[345].log`.
- Fingerprint probe, deinit test on the tablet 2026-12-24 (`el721-kv2-probe
  deinit|reinit`, logs `/var/tmp/kv2-deinit/`): `KV2_DEINIT` returns 0 but
  does not replace a rail cycle. After INIT ... DEINIT the next `KV2_INIT`
  fails with -3123969 ("failed to receive response"), in the same process and
  in a new one; only switching the rail off and on makes INIT work again.
  One INIT per power-on, so the secure start cycles the rail once per boot
  (`packages/gts9p-device/fingerprint-oneui9.py`, not yet in the package).
- On the tablet, 2026-12-24: kernel `7.2.9-x810` built from upstream clone
  HEAD (935) LOSES THE STORAGE around the automatic suspend/resume cycle that
  `ubuntu-gts9u-panel-coldboot-recover` runs 6 s into every boot. Six boots of
  it: four ended at "PM: suspend entry (s2idle)" (journal stops; console then
  shows `I/O error, dev sda ... (READ)`, `sd 0:0:0:0: PM: failed to suspend
  async: error -5`, `EXT4-fs (sda6): unable to read superblock`, repeating;
  owner's photo, forced restart needed), two passed. The old kernel (upstream
  RPM 931) never did this. Not caused by the fingerprint services: it happens
  before anything of theirs starts, and also happened on the very first boot
  of this kernel (unnoticed, the tablet restarted by itself). 931..935 in
  upstream adds experimental patches (`pcie-qcom-drv-idle`,
  `ath11k-drv-idle-test`, `msm-dpu-idle-release`) and upstream never released
  a kernel at 935. `tools/build-kernel.sh` now builds commit aee26e6 (release
  931) by default. Until replaced: sleep is inhibited on the tablet
  (`x810-no-sleep` unit), the two fingerprint units are masked again.
- On the tablet, 2026-12-24 (kernel 7.2.9-x810, read-only): CPU scaling is
  complete. `qcom-cpufreq-hw` + `schedutil` on three policies (cpus 0-2,
  3-6, 7; 16/20/20 steps), energy model present for all three ("EM: created
  perf domain", 16/20/21 states with power and cost), `sched_energy_aware=1`,
  capacities 195/578/1024, `psci_idle` with WFI and cpu-sleep in use, cooling
  devices for the three policies and the GPU. Boost (3.36 GHz on cpu7) is off
  in tuned's balanced profile by design. `tuned` + `tuned-ppd` provide the
  power-profiles interface Plasma uses (three profiles offered).
  Not tested: throttling under sustained load.
- On the tablet, 2026-12-24 ~03:10: own kernel `7.2.9-x810` rebuilt from
  upstream commit aee26e6 (release 931) installed over the bad one (owner's
  go; `boot`, `vendor_boot`; device tree byte-identical to the RPM kernel's).
  Five reboots in a row: every boot completed the automatic suspend/resume
  cycle, 0 storage errors, 0 failed units, each shutdown clean. Normal sleep
  and wake not yet tried on it. Power module loads on it (same rail message).
- Power profiles: decided 2026-12-24 to stay on `tuned` + `tuned-ppd`
  (power-profiles-daemon 0.30 has no driver here: only intel_pstate,
  amd_pstate and ACPI platform_profile, which the kernel refuses without
  ACPI; it would offer two profiles and set nothing). `tuned-gui` left out
  through pacman `NoExtract` (rootfs/build-rootfs.sh, checked in
  check-rootfs.sh); removed by hand on the tablet, profiles still served.
- Research, 2026-12-24 (web and mainline git, nothing tested here): mainline
  is 7.4; 7.2.y has left kernel.org's supported list. 7.4 carries the
  upstream form of the UFS lane-clock patch, DP fixes (debugfs NULL
  dereference matching our oops, HPD serialisation, link-bandwidth check that
  may explain the wrong monitor resolution), a7xx suspend fixes. Unmerged
  Qualcomm postings (qualcomm-linux/kernel-topics, `tech/bus/usb/all`) cover
  dwc3 in DisplayPort-only pin assignments and role switches during s2idle:
  candidates for the sleep hang with the monitor attached. Iris video decode
  exists for SM8550 in mainline; needs the tablet's own `vpu30_4v.mbn` and
  the DTS nodes upstream disabled. Samsung's open-source kernel archive for
  SM-X810 stops at Android 16 (X810XXS6DZB6); none for One UI 9.
- On the tablet, 2026-12-24: sleep and wake work on the rebuilt `7.2.9-x810`
  (owner; without the monitor).
- Build host, 2026-12-24: Galaxy Companion for Plasma (`companion-kde/`,
  PySide6 + Kirigami over upstream's unmodified logic) has every page that
  applies here: Home, S Pen, Cover keyboard, Sound & vibration, System,
  Dualboot, Fingerprint, Battery, Sensors, Developer. 148 tests against a
  fake tablet pass; every page loads offscreen at three sizes. Packages
  built: `galaxy-companion-kde` 0.1.0-1 and `galaxy-companion-gts9p`
  1.0.1.151-2 (GTK launcher `NotShowIn=KDE`). Nothing of it seen on the
  tablet. Known GNOME-only parts of upstream's session service are listed in
  companion-kde/README.md (notification vibration, adb lock-state check,
  pen dock panel, default key targets, factory reset).
- On the tablet, 2026-12-24: `galaxy-companion-kde` 0.1.0-1 and
  `galaxy-companion-gts9p` 1.0.1.151-2 installed (plus `pyside6`). The new
  window starts headless (offscreen) without messages and upstream's session
  service `galaxy-companion-hardware` is active. Not yet opened on screen.
- Build host, 2026-12-24: `galaxy-companion-kde` 0.1.1-1: Dualboot asks
  before every system switch and special restart (upstream asks nothing
  beyond the polkit password), and the factory reset row shows only where
  its helper can work (`/usr/libexec/gnome-initial-setup` present: not on
  this image). 152 tests pass; dialog looked at in offscreen screenshots.
  Not yet on the tablet (0.1.0-1 is installed there).
- Build host, 2026-12-24: kernel as a patch series on mainline **v7.4**
  (`87b69755cfd3`, checked against kernel.org): `packages/linux-gts9p/patches`
  (90 patches: 85 port, 1 ours, 4 Qualcomm), `packages/linux-gts9p/config`,
  built by `tools/build-kernel-series.sh` from a pristine checkout (run once
  from scratch: 90 patches applied, tree `b5c203b8ee91`, zero errors, the 65
  modules of the 7.2.9 set, all signed sha512). The series was first made on
  v7.2.9 and proven equal to upstream's prepared tree except for the K250A bus
  driver (left out) and patch backups; its device tree there is byte-identical
  to the one running on the tablet. Rebase: 6 port patches dropped because
  v7.4 has them (UFS lane clocks, fastrpc init order, lpass-va-macro idle
  clocks, GENI serial sleep, GENI I2C cancel, q6v5 handover IRQ), 12 conflicts
  resolved, 5 adapted to new interfaces (details in patches/README.md and the
  commit messages). Qualcomm picks in: dwc3 VBUS override deferral, dwc3 UTMI
  clock on resume, dwc3 UTMI as PIPE clock (one `goto` replaced, the original
  does not compile with clang), ath11k halt on failed WoW resume. Left out:
  "dp: skip external DP detection when PHY is off" (v7.4's detect already
  powers the PHY; the pick would stop the port's retry after a failed init).
  Device tree 184924 bytes (+2169, all from mainline's sm8550/pmk8550
  changes); One UI 9 properties now come from source (0086):
  `gpio-reserved-ranges = <36 4 64 2>`, `dma-channel-mask = <0x1e>` on
  `dma-controller@800000`, `i2c@888000` disabled; `patch-bootset.py` would
  change nothing. Config changes worth knowing: Android binder is gone from
  mainline's C code (Rust only; unused here), `CRYPTO_DEV_QCOM_RNG` renamed
  and not carried over (was not installed), `ARCH_MMAP_RND_BITS` 18 -> 28.
  Boot images made with `tools/bundle-kernel.sh` in `work/kernel-74`
  (`7.4.0-x810`; `init_boot` and `dtbo` identical to the installed ones).
  **Not booted: nothing of 7.4 has run on the tablet.**
- On the tablet, 2026-12-24: **`7.4.0-x810` runs** (series build of
  `work/kernel-74`, installed with `gts9p-kernel-install`: `boot`
  `26e5076f3689ef70`, `vendor_boot` `cc16a9e3ea33f29d`, read back; the
  7.2.9-x810 images are in `/var/lib/gts9p-kernel/previous` and in
  `work/kernel-own`). Five boots: all reached Plasma with Wi-Fi connected,
  Bluetooth powered, three cameras listed, `io-errors=0`, clean shutdowns.
  Boots 2-5: boot-time sleep cycle completed, no failed units. Boot 1: the
  cycle was refused (`hci_uart_qca: qca_suspend returns -110`, "SSR or FW
  download time out"), so `ubuntu-gts9u-panel-coldboot-recover` failed; the
  cycle starts ~0.3 s into the Bluetooth firmware download on every boot of
  both kernels and the driver waits 3 s for it, so this is a race that was
  already there; seen once, not explained why that boot was slower. A test
  cycle by hand (`pm_test=platform`) passed. Also checked: lockdown
  `integrity`, `gts9p_k250a_power` loads and switches the rail, cpufreq and
  GPU devfreq present, charging reported, speaker PCM runs for a test sound
  without kernel messages (not confirmed by ear). New kernel messages versus
  7.2.9, all expected from the rebase: PCIe "Reusing PERST# from Root Complex
  node", "iommu-map has 4-cell entries", `geni_se_qup` probe deferral, one
  ath11k "msdu_done bit in attention is not set". Not yet tried on 7.4:
  real sleep/wake, external monitor, touch/pen, sound by ear, camera
  pictures, Bluetooth devices, the fingerprint path.
- On the tablet, 2026-12-24, 7.4.0-x810: the errors on screen during boot are
  `geni_i2c a90000.i2c: error turning SE resources:-13`: the touchscreen
  (`stm-fts1ba90a`, the only device on that bus) raises its IRQ while the bus
  is suspended in the boot-time sleep cycle and the handler retries without
  end. 14755 and 9481 lines in two of five 7.4 boots (none in the other
  three), 219 in one 7.2.9 boot of last night: not new with 7.4, but far
  more lines. The cycle then takes 2-3 s longer. Ordinary sleeps are not
  affected (`gts9p-sleep-power` has set `sleep_power_off` by then; no such
  line after the boot cycle). Fix written as series patch 0087 (IRQ off
  between suspend and resume); built, not yet on the tablet.
- On the tablet, 2026-12-24, 7.4.0-x810: owner reports that waking is sometimes
  very slow. Not reproduced: three timed sleeps (`rtcwake -s 15`) each woke
  on time (18.1, 18.9, 19.0 s per cycle, about 2.7 s of that awake), clocks
  correct afterwards; the one power-key sleep in the log lasted 2 s and the
  panel was back 0.5 s after the kernel resumed. The time between a key
  press and the kernel waking is not visible in the log.
- On the tablet, 2026-12-24: Dualboot called the Linux system "Ubuntu": the
  saved set is named `ubuntu` and `galaxy-companion-boot-capture.service`,
  which records the running system's name, was never enabled (none of the
  four Companion system services were: `gts9p-device`'s install script
  enables the preset units before the Companion package brings them).
  Enabled by hand: boot-capture, charge-limit, spen-pairing; the set now
  reads "Arch Linux ARM". Not enabled: factory-reset (needs GNOME's setup).
  The charge-limit daemon also applied the stored "double tap to wake: on"
  (`/var/lib/galaxy-companion/double-tap.json`, written 01:26). In the
  packages: `galaxy-companion-gts9p` 1.0.1.151-3 with an install script
  (built, not installed), a check in `rootfs/check-rootfs.sh`.
- On the tablet, 2026-12-24: `/var/lib/gts9u-boot-sets` and the images in it
  were world-writable (created by upstream's installer in the recovery).
  Set to 755/644 root by hand; `gts9p-device` gets a tmpfiles rule
  (`gts9p-boot-sets.tmpfiles`, package -7 not built yet).
- On the tablet, 2026-12-24: Plasma shows battery health 0 %. The SM5714
  driver reports `charge_full_design` (9800 mAh) but no `charge_full`,
  `charge_now` or `cycle_count`, on 7.2.9 as on 7.4, so UPower has no
  energy figures. Upstream lists health and cycles as not available. The
  figure is missing, not measured.
- On the tablet and from source, 2026-12-24, battery health: Samsung's
  SM5714 fuel gauge driver (public copy in LineageOS
  android_kernel_samsung_sm7325, `drivers/battery/fuelgauge/sm5714_fuelgauge`)
  reads three more words through the same memory window the port uses for
  the charge level: `0x46` ageing estimate (x100/2048 = %), `0x8b` Samsung's
  own health figure "ASOC" (low 7 bits, starts at 100 and is stepped down by
  Samsung's driver), `0x87` an 8-bit cycle counter; `0x79` is the capacity
  parameter. Read on the tablet (read-only, three identical passes; charge
  level word read the same way gave 99.95 %): ageing `0x05b3` = 71 %, ASOC
  `0x64` = 100 %, counter 2, capacity `0x4a59`. The stock dtbo has
  `q_max_table = <0x4a59 0x4a01 0x49aa 0x4952 0x4401>` for the cycle bands
  0 / 300 / 400 / 700 / 1000 and `battery_full_capacity` 9800 mAh: One UI
  left the gauge in the first band (fewer than 300 cycles by Samsung's own
  count). Counter 2 with ASOC 100 looks like a gauge that was reset not
  long ago, so neither 71 % nor 100 % is established as this battery's
  health; the lifetime cycle count is kept by Samsung's battery service, not
  the gauge. `tools/collect-oneui.sh base` now also collects One UI's
  battery health figures for comparison. Nothing changed in the driver yet.
- Build host, 2026-12-24: series with 91 patches (0087 touchscreen IRQ)
  built from scratch by `tools/build-kernel-series.sh` with the key in
  `work/keys` (same signer as the modules on the tablet, serial `58:6C:95:22`);
  boot set in `work/kernel-74-r2`: `boot` `c7c41b98a5d3c8c0`, `vendor_boot`,
  `init_boot`, `dtbo` and the device tree identical to the installed set.
  Not on the tablet.
- On the tablet, 2026-12-24: the 91-patch build is installed (`boot`
  `c7c41b98a5d3c8c0` written and read back; other partitions unchanged;
  `/var/lib/gts9p-kernel/previous` now holds the first 7.4 `boot`, the
  7.2.9 set is in `work/kernel-own`). Three boots: sleep cycle completed,
  no `error turning SE resources`, `io-errors=0`, no failed units, Wi-Fi,
  Bluetooth, cameras present, Companion services active, no IRQ warnings.
  Whether a touch during the boot cycle is now harmless was not provoked
  on purpose. `galaxy-companion-gts9p` 1.0.1.151-3 installed.
- On the tablet, 2026-12-24, 7.4.0-x810 with patch 0087: touch and pen work
  after sleep and wake (owner).
- Build host, 2026-12-24: `linux-gts9p` 7.4.0-1 packages the series build
  (`work/kernel-series`, same `boot` image as on the tablet); it no longer
  repacks upstream's RPM kernel. Its install step now writes only its own
  kernel version. Built; not installed with pacman on the tablet (the same
  files are there by hand). docs/BUILDING.md has the kernel steps.
- On the tablet, 2026-12-24, 7.4.0-x810 (91 patches): two sleeps by power
  key (6 s and 4.5 min), both wakes quick (owner); display back 0.5 s after
  the kernel resumed, no errors. The occasional very slow wake reported on
  the first 7.4 build has not been seen again and was never caught in a log.
- On the tablet, 2026-12-24, boot-time panel cycle and Bluetooth: the cycle
  collided with a Bluetooth firmware load on every boot.
  `ubuntu-gts9u-bluetooth-address` sets the controller's address about 6 s
  into the boot, the kernel then loads the controller's firmware again, and
  the cycle started 0.4 s into that load: it then took 3.9 s, and on one boot
  in six was refused (`qca_suspend returns -110`). Ours:
  `gts9p-wait-bluetooth` (ExecStartPre drop-in of the cycle unit, in
  `gts9p-device`) holds the cycle until the address unit has ended, 10 s at
  most. Seven boots with it: waited 2.0 s each time, cycle 0.8 s, no
  Bluetooth error, unit result success, login manager started at 11.9-13.2 s
  (before: 13.8-14.1 s).
- On the tablet, 2026-12-24, Bluetooth off after boot: Plasma (bluedevil)
  saves the controller's power state when the session ends and restores it at
  login; bluetoothd switches the controller off as it stops. Both stopped at
  the same moment at shutdown, and one shutdown recorded "off", after which
  Bluetooth stayed off on every boot. Ours: drop-in
  `bluetooth.service.d/20-gts9p-stop-order.conf` (`Before=
  systemd-user-sessions.service`, so the daemon stops after the sessions).
  Three boots with it: Bluetooth powered each time, state saved as on.
- On the tablet, 2026-12-24, USB-C monitor on 7.4.0-x810 (owner: no
  picture): as on 7.2.9. First attach: the monitor answered none of 31
  Source_Capabilities messages in 5 s. Next two: contract 5 V/900 mA with the
  tablet as source, DisplayPort mode discovered, entered, Status Update and
  Configure acknowledged, then no hot-plug signal, `DP-1` disconnected, the
  monitor drops the connection after 12 s. Log:
  `device/logs/tcpm-monitor-7.4.0-2026-12-24.log`.
- `gts9p-screen-corners` 0.1.0-3 (ours, new): rounded corners for the
  built-in screen, four masks on KWin's overlay layer (QML with
  layer-shell-qt, drawn without the GPU, 23 MB), radius 32 panel pixels,
  started with the graphical session. On the tablet: running, masks in all
  four corners of a screenshot. Not yet judged by the owner; lock screen and
  login screen not checked; not yet started by a login (installed into the
  running session). Samsung's own radius is not known yet.
- `tools/collect-oneui.sh display` (new, untested until the One UI boot):
  panel identity and white point, Samsung's colour engine (mDNIe), brightness,
  display files in /efs (read only), colour settings, corner radius. The
  stock `vendor_boot` on the laptop contains Samsung's panel driver with its
  mDNIe tables for this panel (strings only seen, not extracted).
- On the tablet, 2026-12-24, error text early in the boot (owner): 45
  error-level kernel lines per boot, all of them shown on the text console
  because upstream's command line has `loglevel=3` before `quiet` (the later
  one wins: level 4) and no boot splash is installed here. None is a fault:
  reserved-memory regions declared twice (device tree and Samsung's
  bootloader), the bootloader's register state, a clock driver that is tried
  again later, Bluetooth and audio DSP started before the root file system
  has their firmware, display before GPU; later the speaker amplifiers'
  controls registered twice (24 lines) and a few DSP service messages.
  Build host: `packages/linux-gts9p/cmdline.txt` (ours: `quiet loglevel=3`,
  no splash options), used by `tools/bundle-kernel.sh`; boot set in
  `work/kernel-74-r3`: `vendor_boot` `eeb3af3ca08be583` (285 bytes differ),
  `boot`, `init_boot`, `dtbo` and modules identical to the installed set.
  Not on the tablet.
- Build host, 2026-12-24: `gts9p-device` 1.0.935-7 built (wait helper, stop
  order, boot-sets permissions, speaker tuning service). On the tablet its
  new files are installed by hand, not the package.
- On the tablet, 2026-12-24: `vendor_boot` `eeb3af3ca08be583` (our command
  line) written and read back; the previous one (`cc16a9e3ea33f29d`) is in
  `/var/lib/gts9p-kernel/previous` and `work/kernel-74`. Four boots: console
  level 3, no kernel message at that level or worse, panel cycle success,
  Bluetooth on, Wi-Fi, cameras, no failed unit; the screen corners service
  was started by each login. Owner: one line left on screen. It is
  `gts9p-initramfs: root LABEL=UBTS9U_UFS is /dev/sda35; starting the system`
  (read from `/dev/vcsa1` before the login screen), printed by upstream's
  initial ramdisk in `init_boot`; left as it is until the boot splash.
  `linux-gts9p` 7.4.0-2 packages this boot set.
- On the tablet, 2026-12-24, once in the boots checked (the first after the
  `vendor_boot` write): ten `arm-smmu 15000000.iommu: Unhandled context
  fault` for stream 0x1c00 (the display controller) at addresses inside the
  bootloader's splash picture, while the IOMMU groups were set up. The display
  came up normally. Not seen in five other boots.
- On the tablet, 2026-12-24, memory (owner: Info Center shows 10.3 GiB):
  `MemTotal` 10818824 kB. The bootloader's memory map has 11.75 GiB of the
  12; the device tree sets 1287 MiB aside in 65 regions that Linux must not
  use (modem 264+51, Samsung's crash-dump region `sec-qcom-rdx` 173,
  TrustZone apps 138, audio/sensor DSP 90, two hypervisor VMs 75+72, compute
  DSP 70+32, Samsung's `uh` 58, splash 43, ...), the kernel takes the rest.
  One UI's own figure is not known; `tools/collect-oneui.sh base` now
  records it.
- On the tablet, 2026-12-24 (owner): the rounded screen corners work; at 32
  pixels they look larger than One UI's. Take Samsung's radius from the One
  UI boot (`tools/collect-oneui.sh display`, `corners.txt`) and set it in
  `gts9p-screen-corners.service`.
- 2026-12-24, preparing the One UI boot (nothing written): the switch tool's
  own checks on the tablet say the Android set is complete (`boot`,
  `vendor_boot`, `dtbo` stock FZL2, `init_boot` Magisk's) and the running
  Linux set is saved; `recovery` is the tzfix TWRP, `vbmeta` the disabled
  one, `userdata` an empty f2fs. One UI has not been started since `vbmeta`
  was disabled and the storage was split. New, untested:
  `tools/oneui-boot-set.sh` (from rooted One UI over adb: write the Linux
  set, or TWRP to `recovery`, checked and read back). The collection also
  reads One UI's memory figures and the fingerprint reader's optical data
  file (`/data/vendor/biometrics/meta`).
- 2026-12-24, my mistake: a wrongly piped command sent three wrong sudo
  passwords; the tablet locked the account (pam_faillock, three failures,
  ten minutes) until the owner rebooted it.
- Upstream, 2026-12-24: Galaxy Companion 1.1.0 (RPM 1.1.0-166, Dualboot APK
  1.1.0 for Android), `gts9p-device` 982, kernel 981. New: gyroscope rows,
  touch sensitivity, idle refresh rate (GNOME), fingerprint optical data
  handling, bug report. Our packages still repack 1.0.1-151 / 935.
- On the tablet, 2026-12-24: Android's saved boot set written by
  `galaxy-companion-boot-switch android` (all four verified by the tool and
  read back again: `boot` `156764e5faf87300`, `init_boot` `5031c8b5128c0b25`,
  `vendor_boot` `1bd7a7611f7ef0a8`, `dtbo` `72d1e6f890c313fb`); rebooted
  towards One UI. First use of the Linux-side switch on this tablet.
- One UI 9 on the tablet, 2026-12-24 (first start since the split; data in
  `device/oneui-2026-12-24/`, never to be committed): boots with the
  disabled `vbmeta`, fresh setup, root after installing Magisk's app. As
  expected it replaced TWRP: `recovery` now `ce29b08ea241cbb7` (stock FZL2).
  Upstream's `gts9p-keep-twrp` Magisk module installed (active from the next
  One UI start). Collected so far: `base`, `display`, `audio` (with a test
  signal playing: all four amplifiers on, `AMP PCM Gain` 19 dB, `Amplifier
  Mode` SPK, `Digital PCM Volume` 817).
  - Corners: One UI's radius is 28 pixels on all four corners
    (`gts9p-screen-corners` 0.1.0-4 now defaults to 28; not built yet).
  - Memory: One UI has `MemTotal` 11454088 kB, Linux 10818824 kB: 620 MiB
    less under Linux. Not analysed yet.
  - Battery: One UI reports `fg_asoc` 100 and `battery_cycle` 60.
  - Display: no per-tablet calibration file in `/efs`. Samsung's tuning is
    per panel model: `/vendor/etc/display/qdcm_calib_data_GTS9P_ANA38407_
    AMSA24VU05.json` (modes Native, P3, sRGB, OEM_VIVID and HDR variants, each
    with gamut, gamma and matrix tables for Qualcomm's display processor),
    copied. One UI runs `screen_mode_setting` 4, mDNIe `AUTO_MODE`. Several
    files in `/sys/class/lcd/panel` run panel self-tests when read: the
    script reads a fixed list only.
  - Fingerprint: `/data/vendor/biometrics/meta/egoptbds.dat` (1204124 bytes)
    and `calib.dat` (500000 bytes) exist without any enrolment; copied.
  - Script fixes found on the way: One UI calls the device `gts9pwifi`;
    `adb exec-out` needs the command as one string.
- One UI, 2026-12-24, monitor: the monitor shows a picture under One UI
  (owner). It takes the only USB-C port, so nothing could be read live, and
  One UI's kernel log holds only about 40 s: the connection's start was gone
  when the cable was back. `collect-oneui.sh monitor-arm` now starts a
  recorder on the tablet (follows the kernel log, waits for DisplayPort,
  reads the state while the picture is shown); `monitor` fetches it.
- One UI, 2026-12-24, monitor, recorded on the tablet with `monitor-arm`
  (`device/oneui-2026-12-24/monitor/`): what One UI does until the picture
  is there, about 5 s after attach:
  1. The tablet attaches as power source and USB host, enters DisplayPort
     alternate mode (monitor 2109:0103), pin assignment C (4 lanes). HPD is
     low at that point.
  2. 0.7 s later the monitor takes over VCONN (VCONN swap), 0.7 s after that
     it asks for a power role swap; the tablet accepts both
     and becomes the sink (5 PDOs offered, it takes 9 V / 3 A).
  3. 0.3 s after the swap the monitor raises HPD.
  4. Link: the monitor offers 8.1 Gbit/s per lane, Samsung's driver caps it
     at 5.4 (HBR2), 4 lanes, training passes first time. The picture is
     2560x1440@60, 30 bpp: 3840x2160@60 is rejected by Samsung's mode
     policy (`prf:3840x2160@60hz ... dex:2560x1440@60hz`), not by the link.
     HBR2 on 4 lanes carries 17.28 Gbit/s, 4K60 at 24 bpp needs 14.26.
     Owner: with Good Lock's experimental setting One UI does show 4K on
     this monitor, so 4K60 is a valid target for Linux.
  Under Linux the tablet stays the power source and HPD never comes (see
  the 7.4 entry above). Working assumption, not tested: this monitor raises
  HPD only once it is the power source, and our kernel never completes the
  power role swap. Next step is on the laptop: compare with the tcpm log.
- Back to Linux from One UI, 2026-12-24, on the tablet: `tools/oneui-boot-set.sh`
  used for the first time. `check`, then `linux` (all four partitions written,
  read back after dropping the page cache), then `recovery` with the tzfix
  TWRP (`9e25e8c6503d57ae`); independent read-back matched. `adb reboot`:
  Linux 7.4.0-x810 answered on SSH after about 20 s, system `running`, no
  failed units, panel cycle done, Bluetooth powered, corners service active.
  Also collected before leaving: `camera` (rear camera open, started from the
  laptop) and `battery-gauge.txt`. One UI keeps its cycle count in
  `/efs/FactoryApp/batt_discharge_level` (6089, shown as 60 cycles) and its
  health in `/efs/FactoryApp/asoc` (98); the gauge chip itself reports
  `fg_cycle` 0 under One UI as well. `gps` not collected (needs network).
- `gts9p-screen-corners` 0.1.0-4 (radius 28, One UI's value) built and
  installed on the tablet; service restarted with radius 28. Look of it not
  yet confirmed by the owner.
- Corners, 2026-12-24, on the tablet: screenshot measured after 0.1.0-4: the
  masks are 28 pixels (about 111 fully black pixels per top corner; a
  32-pixel mask would have about 170). Owner sees no change: the step is
  4 pixels, 0.3 mm. One UI's SurfaceFlinger has no corner layer at all, so
  One UI does not round in software; `/sys/class/lcd/panel/self_mask*`
  suggests the panel's own mask does it (not verified), and its real shape
  need not be the 28 the framework reports.
- Monitor, analysis of the Linux log against One UI's sequence (laptop, not
  yet tested): under Linux the monitor never sends VCONN_Swap or PR_Swap
  after DisplayPort is configured. The contract is PD 3.0, where a sink may
  only start a message sequence while the source shows Rp 3.0 A
  ("SinkTxOK"). TCPM asks for that (`cc:=5`), but `sm5714_usbpd_set_cc()`
  puts the same fixed Rp on the wire for every request (`otg_rp`, default
  stock Rp80), so the monitor is never allowed to ask. Test prepared on the
  tablet: `otg_rp=2` (Rp330) set at runtime, TCPM log recorded to
  `/var/tmp/tcpm-monitor.log` by the transient unit `x810-tcpm-log`.
- Monitor, 2026-12-24, on the tablet, 7.4.0-x810 with `otg_rp=2` set at
  runtime (Rp330 for every Rp request): **picture, 3840x2160@60** (owner;
  `DP-1` connected, mode 3840x2160@60 current). TCPM log
  (`device/logs/tcpm-monitor-otg_rp2-2026-12-24.log`): DisplayPort configured,
  VCONN_Swap from the monitor 0.7 s later, PR_Swap 0.7 s after that, Attention
  (HPD) directly after the tablet became sink: One UI's sequence. The tablet
  then charges from the monitor at 9 V / 2.22 A. The analysis above is
  confirmed. Proper fix: patch 0092 (Rp330 only when TCPM asks for RP_3_0),
  series tree `4574d8430f620fd62469f3cc9a83f6b52f9662a9`; not built or run
  yet. `otg_rp=2` stays until the next reboot.
- 4K at 120 Hz over USB-C (analysis, 2026-12-24): not available on either
  system. The mode needs a 1188 MHz pixel clock; mainline's
  `DP_MAX_PIXEL_CLK_KHZ` is 675000 and Samsung's driver logs the same limit
  (`3840x2160@120hz | NG | max: 675000 cur:1188000`). On the tablet Linux
  lists 3840x2160 up to 60 Hz, 2560x1440 up to 144 Hz and 1920x1080 up to
  144 Hz for this monitor.
- Memory, analysis of One UI's live device tree against ours (laptop,
  2026-12-24): One UI maps 503 MiB as `no-map` and keeps 896 MiB as reusable
  (CMA) regions that count as memory; our tree has 1230 MiB `no-map` and no
  CMA region. The fixed regions ours has and One UI's tree does not have at
  those addresses: `ta-region` 138, `trust-ui-vm-region` 75, `oem-vm-region`
  72, `cdsp-secure-heap-region` 70, `hyp-ext-tags-region` 41,
  `tz-tags-region` 39 MiB (435 MiB together; they come from mainline's
  `sm8550.dtsi`). That is most of the 620 MiB gap. Not changed: the firmware
  may use these ranges (trusted apps load into the TA region), so giving
  them to Linux needs its own test.
- Monitor, bug found by the owner, 2026-12-24, on the tablet (7.4.0-x810,
  `otg_rp=2`), logs in `device/logs/dp-only-external-*`:
  1. "External display only" in Plasma: monitor solid blue, tablet panel
     dark. Kernel: `dpu_encoder_phys_vid_wait_for_commit_done: vblank
     timeout` on the DisplayPort encoder for every commit (42 in 17 s). With
     both outputs on, the same monitor showed a picture.
  2. Unplugging in that state: `wait disable failed` on DisplayPort, the
     panel comes back with static, then a picture, and from then on every
     commit to the panel waits for a timeout (`ctl start interrupt wait
     failed`, `wait for commit done returned -110`, DSI error status c/d):
     Plasma is very slow although the processors are idle.
  3. Switching the panel off and on through Plasma (DPMS) does not clear
     it. Resource state afterwards looks normal (panel on crtc-0, mixers
     0/1, ctl 0). Not analysed further yet; a reboot clears it. Until fixed:
     do not use "external only".
- Kernel with patch 0092, 2026-12-24: built from scratch (92 patches, tree
  `4574d8430f620fd62469f3cc9a83f6b52f9662a9`), boot set in
  `work/kernel-74-r4`: only `boot` differs from the installed set
  (`d0531ba91d410d7a`); the kernel's BTF is byte-identical to the previous
  build's, so the installed modules stay valid. On the tablet: `boot` written
  by `gts9p-kernel-install`, read back, previous `boot` `c7c41b98a5d3c8c0` in
  `/var/lib/gts9p-kernel/previous`. First boot: SSH after about 30 s, system
  `running`, no failed units, panel cycle done, Bluetooth powered, `otg_rp` 0,
  no display timeouts. Monitor with this kernel not tested yet.
- "External only" bug, analysis from the source and the saved log,
  2026-12-24 (not on the tablet): the DisplayPort encoder's timeout names
  `pp=0`, the panel's pingpong. In the commit that switches the panel off,
  the DisplayPort CRTC is given the freed CTL 0, mixers 0/1 and pingpongs
  0/1. Mainline's command mode encoder (`dpu_encoder_phys_cmd_disable()`,
  same in v7.4 and in today's master) only unbinds its interface: the CTL
  keeps INTF_1 and DSC 0/1 active, the DSC blocks stay enabled and the
  pingpongs stay in DSC mode, and `dpu_hw_ctl_intf_cfg_v1()` ORs the new
  interface into that. Series patch 0093 calls the cleanup the video and
  writeback encoders use. The patch touches every screen-off and sleep of the
  panel, so it needs: screen off/on and sleep/wake several times, several
  boots, then external only and unplugging in that state. Built from
  scratch (93 patches, tree `7be64ffde6ce80bd8188bd8db8ccd48aae19515d`),
  boot set in `work/kernel-74-r5`: only `boot` differs from the installed
  set (`39ea45833b2bec52`), kernel BTF byte-identical, so the installed
  modules stay valid. NOT YET ON THE TABLET.
- Upstream moved 43 commits past the port's base (release 1.2.0, kernel
  982), fetched 2026-12-24, not merged into `work/upstream`. Kernel: ten new
  patches (`ath11k-ps-timeout`, `lpass-va-macro-sleep-runtime-pm`,
  `q6apm-no-probe-state-query`, `pcie-qcom-drv-relink`, `pcie-qcom-drv-idle`,
  `ath11k-drv-idle-test`, `msm-dpu-idle-release` and its race fix,
  `drm-panel-switch-mode`, `msm-dpu-seamless-refresh`), panel and touch
  driver changes (real 60 Hz drive, touch sensitivity). Only
  `ath11k-ps-timeout` applies to our tree as it is. Packages: Wi-Fi wake on
  incoming connections (`gts9p-wifi-wake`, GNOME-specific display-off),
  `gts9p-wifi-recover`, Wi-Fi power-save timeout, USB autosuspend rule,
  fingerprint data import, Companion 1.1.0.
- Sleep, what is known before measuring on our system (upstream's
  measurements on the same model, `docs/sleep.md` there):
  s2idle is used for every sleep; One UI uses s2idle too. In s2idle the SoC
  reaches its deepest states (CX collapse, AOSS sleep, DDR self-refresh) once
  `gts9p-sleep-power` has run (60 s after boot). `deep` hung on upstream's
  4th try and saves nothing over that. Sleep drain upstream: about 0.9 %/h
  (~90 mA) against under 0.09 %/h on One UI; about 80 mA are unexplained and
  outside the SoC (rails, radios, amplifiers, chargers, USB ruled out).
  Awake with the screen off: 237-320 mA against 45-68 mA on One UI, because
  One UI reaches the deep SoC states from idle without suspending (the ADSP
  holds the PCIe link) and Linux only in system sleep.
  Wi-Fi in sleep: off as installed (the tablet does not answer pings while
  asleep, seen 2026-12-24). Our kernel has the pieces (0017-0024:
  `ath11k.drv_sleep`, `pcie_qcom.drv_in_suspend`) and the device package has
  `gts9p-wifi-sleep`; missing here are upstream's NetworkManager patch (ours
  is Arch's: it rejoins the network at every wake), the wake on incoming
  connections and the relink fix. Nothing of this measured on our system yet.
- Sleep measured on the tablet, 2026-12-24 (kernel 7.4.0-x810, 92 patches,
  Wi-Fi in sleep off, on battery, nothing plugged in):
  - Two sleeps by the power key, 8 h 10 min and 1 h, 9 h 10 min together:
    `qcom_stats` shows AOSD, CXSD and DDR self-refresh for 32 994.6 s of the
    about 32 997 s asleep (3 entries each, one per sleep; the first is the
    boot-time panel cycle). Battery 99 % at 13:33 (upower's history), 91 %
    after the wakes: about 0.87 %/h, which is upstream's figure. So the SoC
    sleeps completely on this system too, and the drain is the same
    unexplained ~80-90 mA outside it.
  - `tools/sleep-report.sh sleep 90` (RTC alarm, through systemd): away
    95 s, 90.6 s in AOSD/CXSD/DDR, woken by IRQ 20, Wi-Fi back 6 s after the
    wake (NetworkManager joins again).
  - Awake, screen on at brightness 615/2047, idle with an SSH session:
    750-1040 mA at 4.18 V (3.1-4.3 W). Not compared with One UI here.
  - `mem_sleep` is `[s2idle] deep`; `deep` was not tried (upstream: hangs,
    saves nothing).
- Wi-Fi kept in sleep, first try on the tablet, 2026-12-24 (same kernel):
  `gts9p-wifi-sleep on` restarted the chip in the DRV mode (`qmi host cap as
  a Qualcomm host with DRV`), WoWLAN on for magic packet and disconnect.
  Then a 180 s timed sleep: THE TABLET DID NOT COME BACK ON WI-FI, neither
  for a magic packet sent about 115 s into the sleep nor after the alarm; no
  ARP answer for the following half hour. Not known yet whether it slept
  on, woke without Wi-Fi (upstream: 1 of 26 such sleeps brought the PCIe
  link back down and left Wi-Fi dead until a reboot; this kernel has
  neither the relink patch nor `gts9p-wifi-recover`) or hung. The laptop's
  first test loop was broken (no `bc`), so the time of the magic packet is
  only roughly known.
  From the tablet's journal, read 2026-12-25: the sleep was entered at
  22:59:06 and ended by the alarm at 23:02:13 with `DRV: link handed to the
  ADSP for sleep`, then `DRV: link back from the ADSP, link DOWN`, `Unable
  to change power state from D3cold to D0`, `failed to wakeup from wow:
  -110`, `wiphy_resume returns -11`: upstream's known fault (there 1 of 26
  sleeps, here the first one), Wi-Fi dead from then on. That sleep reached
  no AOSD/CXSD/DDR at all (0 s of 190 s). At 23:09:56 PowerDevil's idle
  suspend followed, with the Wi-Fi chip in that state, and the tablet did
  not wake for the power key; it restarted when the owner plugged the
  monitor in. So on this kernel Wi-Fi kept in sleep is not usable. The
  switch is off again (flag and modprobe file removed, checked after a
  restart). Series patch 0095 and `gts9p-wifi-recover` are the fix to test.
- Monitor plugged in during that restart, 2026-12-25 (installed kernel, 92
  patches): the tablet booted with the panel pipeline failing (194 `ctl
  start interrupt wait failed` and 167 `wait for commit done returned -110`
  on enc35, 106 `vblank timeout`, DP-1 disconnected afterwards), slow as in
  the external-only case. A restart without the monitor: no display errors.
- Upstream's update ported, 2026-12-24 (build host; nothing of it on the
  tablet): `work/upstream` is at 200e349 (release 1.2.0, kernel 982).
  - Kernel: series patches 0094-0103 (see `packages/linux-gts9p/patches/
    README.md`): `ath11k-ps-timeout`, `pcie-qcom-drv-relink` (by hand),
    `q6apm-no-probe-state-query`, `msm-dpu-idle-release` with its race fix,
    `drm-panel-switch-mode` (adapted to v7.4), `msm-dpu-seamless-refresh`,
    the panel driver (refresh rates, 60 Hz drive), the touch driver (low
    power with the display off, sensitivity; our IRQ change carried over)
    and the device tree link between them. Left out: DRV while awake
    (`pcie-qcom-drv-idle`, `ath11k-drv-idle-test`: the always-on standby
    experiment, waits for upstream) and `lpass-va-macro-sleep-runtime-pm`
    (v7.4's code does not have that fault). Built from scratch: 103
    patches, tree `e84fd5440ebec8ea58736c72982c9a0fd0988180`, no new
    warnings, config unchanged. Boot set `work/kernel-74-r6`: `boot`
    `a17cb30376f85f7f`, `vendor_boot` `b85761c9ed2d7ccd` (new device tree
    `b6251c9b204b33d4`), `init_boot` and `dtbo` as installed; modules
    changed. This set also has patch 0093.
  - `gts9p-device` 1.0.982-1: upstream's RPM 982 (signature checked with
    the pinned key). New from upstream: `gts9p-wifi-wake` (asleep again
    after a wake by an incoming connection), `gts9p-wifi-recover`, TCP SYN
    wake patterns in `gts9p-wifi-sleep`, `ath11k ps_timeout_ms=500`, USB
    controller autosuspend rule, `gts9p-display.conf` (the three display
    and touch switches on at boot), adbd frozen with no computer attached,
    Bluetooth address retries, the 60 Hz gamma table. Ours:
    `gts9p-wifi-wake-plasma.patch` turns the display off through KWin
    (`kscreen-doctor --dpms off`) where upstream asks Mutter. The
    fingerprint data service comes along but is not enabled.
  - `networkmanager` 1.58.1-3.1: Arch's PKGBUILD with upstream's patch
    (Wi-Fi kept through sleep stays up at wake, DHCP renewed); only the
    daemon package, no test programs. NOT BUILT YET: the first build ran the
    laptop out of memory (LTO links, 16 jobs under qemu) and was stopped;
    it runs again on six cores.
  - `gts9p-sensors` 0.4.4-3: upstream's libssc 0.4.4-2 (signature checked),
    whose `ssccli` reports the gyroscope in rad/s.
  - `galaxy-companion-gts9p` 1.1.0.166-1 (signature checked; the Mutter-only
    idle refresh service left out), `galaxy-companion-kde` 0.2.0: gyroscope
    on the Sensors page, increased touch sensitivity on the System page;
    154 tests pass against the 1.1.0 backend. Not ported: idle refresh
    rate, bug report, fingerprint data pages.
  - `tools/build-packages.sh` installs each package's makedepends itself.
  - Not tested anywhere yet: all of the above on the tablet; the KWin
    display-off from a system unit; the USB autosuspend rule with a monitor
    or USB devices (upstream tested adb and MTP only).
- On the tablet, 2026-12-25: kernel 7.4.0-x810 with 103 patches installed
  (`boot` `a17cb30376f85f7f`, `vendor_boot` `b85761c9ed2d7ccd`, written by
  `gts9p-kernel-install` and read back; modules replaced, the old ones in
  `/var/lib/gts9p-kernel/modules-previous`, the old images in
  `/var/lib/gts9p-kernel/previous`). Five boots of it, each `running` with
  no failed unit and no display or storage error; the 5 s `CMD timeout for
  [1001021]` of every earlier boot is gone. Screen off and on four times
  (KWin DPMS) and three 45 s timed sleeps (AOSD/CXSD 91-93 %): clean. This
  covers patch 0093 for screen-off, sleep and boot; the monitor as the only
  display is NOT tested yet.
- Packages installed on the tablet, 2026-12-25: `gts9p-device` 1.0.982-1,
  `gts9p-sensors` 0.4.4-3, `galaxy-companion-gts9p` 1.1.0.166-1,
  `galaxy-companion-kde` 0.2.0-1, `networkmanager` 1.58.1-3.1 (the device
  package took over three files that had been copied there by hand). After
  a restart: `dpu_idle_release`, `seamless_refresh`, `display_lowpower` Y,
  `ps_timeout_ms` 500, USB controller `power/control` auto.
  - Refresh rate through KWin (`kscreen-doctor output.DSI-1.mode.N`): the
    panel offers 120/60/30/24/10 Hz and reports `panel_refresh` 60 and 30
    after the switch, no mode-set errors; with the gamma table installed
    `panel_drive` is 60 at 60 Hz (brightness 615), 120 without it.
  - Power saving of the idle release: not measured (the tablet was on a
    charger).
  - Wi-Fi kept in sleep, with the fix:
    forced link failure (`drv_test_relink`): `link trained again`,
    `gts9p-wifi-recover` rebound ath11k, Wi-Fi connected 72 s after the
    wake (that sleep reached no CXSD);
    magic packet 35 s into a sleep: `link up`, `WOW_REASON_RECV_MAGIC_
    PATTERN`, first ping reply 1.0 s after the packet, 94 % of the sleep in
    AOSD/CXSD, NetworkManager kept the connection;
    TCP connection to port 22, 30 s into a sleep: connected in 0.1 s
    (`WOW_REASON_PATTERN_MATCH_FOUND`), `gts9p-wifi-wake` started, the
    display went off through KWin, the tablet slept again by itself 62 s
    later and stopped answering pings.
    The tablet does not answer pings while asleep (0 of 30 and 0 of 35).
    One run of each; the switch is left ON on the tablet.
  - Not checked by eye: the picture at 60 Hz, the Companion's new rows,
    touch after the display was off (`display_lowpower`), the monitor.
- Owner, on the tablet, 2026-12-25 (kernel with 103 patches): monitor
  plugged in, "external only" shows the desktop on the monitor; unplugging
  brings the tablet's screen back. Patch 0093 does what it was written for.
  60 Hz on the tablet's screen looks fine.
- Rounded corners gone after "external only", 2026-12-25 (on the tablet):
  when the built-in output went away the four masks closed and Qt ended
  the program with status 0, which `Restart=on-failure` does not restart.
  `gts9p-screen-corners` 0.1.0-5 has `Restart=always`; installed and
  started on the tablet. Not yet repeated with the monitor.
- Build host, 2026-12-25: `linux-gts9p` 7.4.0-3 packages the installed
  boot set (`work/kernel-series` = `work/kernel-74-r6`). Image rebuilt with
  it, `gts9p-device` 1.0.982-1, `gts9p-sensors` 0.4.4-3, both Companion
  packages and `networkmanager` 1.58.1-3.1; `rootfs/check-rootfs.sh`
  passed, including the new checks (KWin display-off in `gts9p-wifi-wake`,
  the patched NetworkManager, no Mutter-only idle service). That image
  still has `gts9p-screen-corners` 0.1.0-4; it is rebuilt once more for -5.
  The image is not on the tablet (clean reinstall comes later).
- Owner, on the tablet, 2026-12-25: Galaxy Companion 0.2.0 works; touch is
  fine after a short sleep. Monitor connected again (it had worked once in
  this boot, external only and back): THE TABLET FROZE with the screen off
  and no longer answers on Wi-Fi. Cause unknown until its log can be read.
  Corner radius reduced from 28 to 20 at the owner's wish
  (`gts9p-screen-corners` 0.1.0-6, built, not installed yet).
- The freeze with the monitor, from the tablet's journal, 2026-12-25:
  four seconds after the monitor was attached (PD contract 9 V, KWin
  reconfiguring), `Unable to handle kernel NULL pointer dereference` in
  `dwc3_qcom_suspend+0x11c`, called from `dwc3_qcom_runtime_suspend` on the
  `pm` workqueue. The power key press 14 s later started a system suspend
  that never returned (journal ends at `PM: suspend entry`). The runtime
  suspend only happens since `gts9p-device` 1.0.982 set the controller's
  `power/control` to `auto`. On the tablet the rule is masked
  (`/etc/udev/rules.d/80-gts9p-usb-autosuspend.rules` -> `/dev/null`) and
  the control is back at `on`. `gts9p-device` 1.0.982-2 leaves the rule
  out. Series patch 0104 guards the NULL HCD (from the source: the xHCI
  device has no driver data while unbound); not built or tested yet.
- On the tablet, 2026-12-25: kernel with 104 patches installed (`boot`
  `4de87ac73316d874`, written by `gts9p-kernel-install` and read back;
  `vendor_boot` unchanged). First boot `running`, no failed unit, no
  display, storage or Oops line. Build: `work/kbuilder/kwork74/r6`, boot
  set `work/kernel-74-r7`; `linux-gts9p` 7.4.0-3 and the image still hold
  the 103-patch set.
  - USB controller with `power/control` set to `auto` by hand (the rule
    stays masked, so a restart puts it back to `on`): with the laptop
    attached it stays `active`, as the driver intends (device role, gadget
    `configured`). Whether it suspends with nothing attached, and patch
    0104 with a monitor, are NOT tested yet.
  - Image rebuilt again, `rootfs/check-rootfs.sh` passed; it has
    `gts9p-screen-corners` 0.1.0-5 (radius 28), not yet -6 (radius 20, the
    owner's choice, on the tablet) nor `gts9p-device` 1.0.982-2.
  - Laptop unplugged (it had been attached since before the boot): the
    controller stays `active`, `runtime_suspended_time` 0, UDC state still
    `configured`, role `device`. From the tcpm log: the port manager never
    saw that cable as attached (state TOGGLING at the unplug, `CC status
    0x11 with no attach interrupt; resyncing TCPM` at boot), so no detach
    reached the controller and the gadget still counts as connected. So a
    cable present at boot keeps the controller awake after it is pulled.
    Not yet tried: attach and detach after boot.
- On the tablet, 2026-12-25, kernel with 104 patches, Wi-Fi kept in sleep:
  an idle suspend of 6.5 min (01:23:59-01:30:35, ended by the power key,
  wake felt like 6 s to the owner). The link failure happened BY ITSELF:
  `DRV: link back from the ADSP, link DOWN`, `link trained again: 0, link
  up`, `failed to wakeup from wow: -110`, `wiphy_resume returns -11`, a
  WARNING in `drv_stop`. `gts9p-wifi-recover` rebound the chip; Wi-Fi was
  connected again 75 s after the wake. During that sleep the laptop got no
  answer to pings, to an SSH connection or to ARP (`No route to host`), so
  the tablet could not be woken over Wi-Fi; whether because the link was
  already down or because ARP goes unanswered in sleep is not known.
  Conclusion: recoverable now, but not reliable. The switch is OFF again
  on the tablet (`gts9p-wifi-sleep off`).
  - USB controller on `auto` in the same boot: `runtime_suspended_time`
    39 s, so it did power down at some point with nothing attached, and it
    came back for the laptop (USB network worked afterwards). No Oops. The
    exact moment was not observed; monitor and USB devices still open.
- USB controller on `auto` with the monitor, on the tablet, 2026-12-25
  (kernel with 104 patches, one run):
  - monitor attached: xHCI came up, picture on the monitor (owner), no
    Oops. The crash of patch 0104's report did not recur.
  - monitor removed, laptop attached 8 s later: the controller's runtime
    resume FAILED: `qcom-qmp-combo-phy 88e8000.phy: phy initialization
    timed-out`, `phy init failed --> -110`, `gcc_usb3_prim_phy_pipe_clk
    already disabled/unprepared` warnings from `phy_init` under
    `dwc3_qcom_runtime_resume`. The controller stayed `suspended`, the
    gadget `not attached`, no USB network on the laptop; writing `on` to
    `power/control` did not bring it back. Charging went on. A restart
    cleared it (rule masked, control `on`, USB network back).
  - Log of that sequence: `/root/usb-runtime-pm-monitor.log` on the tablet.
  Conclusion: runtime PM of the USB controller is NOT usable here yet; the
  rule stays out of `gts9p-device` and masked on the tablet. Open: why the
  combo PHY does not initialise after a DisplayPort session when the
  controller was runtime suspended.
- Build host, 2026-12-25: `linux-gts9p` 7.4.0-4 packages the installed
  104-patch boot set (`boot` `4de87ac73316d874`), `gts9p-device` 1.0.982-2
  is without the USB autosuspend rule. Image rebuilt with both and
  `gts9p-screen-corners` 0.1.0-6; `rootfs/check-rootfs.sh` passed; the
  image has no `80-gts9p-usb-autosuspend.rules`. Not on the tablet: the
  tablet has device 1.0.982-1 with the rule masked by hand.
- Fingerprint, on the tablet 2026-12-25 (owner's go; kernel 7.4.0-x810 with
  104 patches, `gts9p-fingerprint` 1.94.100.935-2 with the three patches):
  - `fingerprint-oneui9.py /` applied by hand (the device package does not
    run it yet); `ubuntu-gts9u-fingerprint-secure --check` passed.
  - `ubuntu-gts9u-qcomtee` and `ubuntu-gts9u-fingerprint-secure` unmasked
    (not enabled) and started by hand: SPSS booted (`spss1p.mdt`, PBL_DONE,
    SW_INIT_DONE), `SP Apps were loaded`, K250A rail on at 1800 mV, the
    owner's keymaster commands 0x200, 0x207, DMA bind, 0x215, 0x2116 all
    status 0 (0x3121: -40, tolerated by upstream's code), `SECURE_READY`
    after 8 s: the HwVault credential restore through `KV1_GET_RAMDON` and
    `KV1_GET_CRED` works, so the credentials survived the factory reset.
    No kernel error.
  - `fprintd` starts and lists "EgisTec EL721 UDFPS"; no finger enrolled.
  - Optical data: the tablet's own `egoptbds.dat` from One UI
    (`device/oneui-2026-12-24/base/fingerprint-meta.tar`, sha256
    `ef6e76c593064305`) imported with `gts9p-fingerprint-calibration import`;
    status `generic: false`.
  - NOT done: enrolment, verify, start at boot, lock screen.
- Sleep drain, analysis only (2026-12-25, `work/sleep-drain/README.md`):
  top suspect is the Wi-Fi chip left powered in its reset state during
  sleep (ath11k powers it down in `suspend_late`, nothing takes WLAN_EN low,
  its four bucks and both PCIe PHYs stay up). Not measured. Experiment A in
  that directory measures it awake in 8 minutes.
- Build host: kernel with 109 patches built (`work/kbuilder/kwork74/r7`,
  boot set `work/kernel-74-r8`), patches 0105-0109 for the USB controller's
  runtime suspend (see patches/README.md). Not installed.
- FINGERPRINT WORKS, on the tablet 2026-12-25 (owner): a finger enrolled
  through Galaxy Companion (KDE app) and one verify matched (`fprintd`:
  `verify result=0 ... matched_slot=3`; one earlier verify result=32, no
  match). Template in `/var/lib/fprint/niklas/el721/`. Stack started by
  hand in this boot; not enabled at boot, lock screen not set up.
  What it took beyond the secure start, all found on the tablet:
  - The target overlay looked for `/usr/lib64/libgtk4-layer-shell.so.0`
    (Fedora's path) and reported "no layer-shell".
  - `galaxy-companion-hardware` took a new system bus connection for every
    pulse to the target broker and dropped it; the broker withdraws the
    lease when its owner leaves the bus, so the target was "available" for
    about 2 ms (bus capture: 56 pulses from 56 connections). One line keeps
    the connection (`self._system_bus`).
  - Owner's wishes: the rest of the screen is darkened only by as much as
    the panel's fingerprint mode brightens it (from `brightness`, 420 and
    634 cd/m2, gamma 2.2; about 52 % at level 615; tuning file
    `/etc/gts9p-fingerprint-dim`), with a black guard ring of 2.5 sensor
    radii; the overlay no longer unmaps its window (KWin animated that).
    Not yet judged by the owner: how the compensated screen looks.
  - All of it is in `galaxy-companion-gts9p` 1.1.0.166-4
    (`fingerprint-overlay-plasma.patch` and two edits in the PKGBUILD);
    built; on the tablet the same changes are applied by hand to the files
    of 166-1.
  - Reads are picky: accepted/rejected (`result=39`) per attempt 4/2, 3/8,
    16/33 (then the trusted app aborted with result 70 at 96 %), 17/16
    (enrolled). Upstream's tablet shows the same (17/25 in its log).
- On the tablet, 2026-12-25: `gts9p-device` 1.0.982-3 (adapts the
  fingerprint start files itself, drops the `restorecon` line; no USB
  autosuspend rule) and `galaxy-companion-gts9p` 1.1.0.166-5 installed;
  kernel with 109 patches installed (`boot` `e8c269b0cb4e3d30`, read back).
  First boot: `running`, no failed unit, no display/storage/Oops/PHY error,
  USB network to the laptop up with the cable in since boot (5 V contract
  held; the new resync message did not appear).
  - Fingerprint after the restart, nothing enabled: asking `fprintd` for
    the finger list pulled in provision and the secure start, `SECURE_READY`
    within seconds, the enrolled finger is still listed. So the stack
    starts on demand, as upstream intends; the two units are unmasked on the
    tablet and no longer masked in the image overlay.
  - A slip on the way, repaired at once: a failed copy step left
    `/usr/lib/modules/7.4.0-x810` moved away for about a minute on the
    running system; moved back, nothing loaded in between failed. The
    older saved module copy (`modules-previous` of the 103-patch kernel)
    was lost in it; the images in `/var/lib/gts9p-kernel/previous` are
    unaffected.
  - USB test sequence for 0105-0109 not run yet (needs the owner).
- Fingerprint on the lock screen, on the tablet 2026-12-25: Plasma's lock
  screen asks `fprintd` by itself (`kde-fingerprint` PAM service of
  kscreenlocker); the reader armed and saw the owner's touch, then
  `EL721 compositor did not present the compensation frame`: KWin shows only
  its greeter while locked, so the overlay's target and dimming never
  appear. Fix written: the overlay sends KDE's `kde_lockscreen_overlay_v1`
  `allow(surface)` before mapping (ctypes on libwayland-client; KWin source
  restricts the interface to non-sandboxed clients only; the registry part
  was run against the laptop's KWin 6.8.4, which offers the interface).
  In `galaxy-companion-gts9p` 1.1.0.166-6 and by hand on the tablet.
  NOT yet seen working on the tablet's lock screen.
- **Fingerprint unlock on the lock screen works** (owner, on the tablet,
  2026-12-25): target visible above the lock screen, one press, match
  (`verify result=0`), unlocked. The first version of the fix failed: the
  request was sent on the bare surface, before it had its layer-shell role,
  and KWin dropped it without an error. It is now sent right after
  `present()` and before the first buffer. In `galaxy-companion-gts9p`
  1.1.0.166-7, installed on the tablet (package files unaltered); the
  hand-installed overlay is replaced by the packaged one.
- Build host, 2026-12-25: superseded kernel build trees (`kwork74/r3`-`r6`,
  `ci`, `ci2`, `kwork74/build`, `r2/build`), `work/rootfs2` and the
  containers' package caches deleted (about 67 GB). Kept: `r7` (current
  build), `r2/linux` (series as commits), all `work/kernel-74*` boot sets.
- Gap found by the owner, 2026-12-25: the brightness slider at 0 % leaves
  the panel black. Plasma writes backlight level 1 of 2047 there (it never
  writes 0), and level 1 is not visible on this panel, so the screen cannot
  be used to turn it up again. Restored over SSH through PowerDevil's D-Bus
  call. Not fixed: needs a visible lowest level, best in the panel driver
  (next kernel build).
- Fingerprint for `sudo` and polkit dialogs, 2026-12-25: `pam_fprintd`
  (`sufficient`, two tries, 10 s, then the password) in `/etc/pam.d/sudo`
  and `/etc/pam.d/polkit-1`, in the image overlay and by hand on the tablet.
  Seen on the tablet: `sudo` over SSH still asks for the password at once
  (pam_fprintd skips remote sessions). NOT yet seen: a finger accepted by
  `sudo` in Konsole or by a Plasma password dialog.
- Fingerprint at the login screen: not done, on purpose. Plasma's login
  manager 6.8.4 has no fingerprint support (no reference in its greeter or
  helper), the target overlay has no place in the greeter session, and a
  login without the password leaves KWallet locked. After a start the
  password is asked once (as One UI does), the finger unlocks from then on.
- Memory, analysis 2026-12-25 (read-only on the tablet; table in the ignored
  `work/memory/regions.md`). Corrects the figures above: the bootloader
  hands both systems the same 12032 MiB; of that our tree keeps 1022 MiB
  `no-map`, One UI 497 MiB (difference 526 MiB), and our kernel loses 95 MiB
  more to itself (64 MiB bounce buffer that is unused, larger image).
  `ta-region` is NOT reclaimable: it lies outside the memory the bootloader
  hands over. One UI keeps every modem/DSP/video/camera/GPU firmware region
  `no-map` as we do; its 896 MiB "reusable" are separate heaps.
  Candidates, nothing changed yet (each needs a `vendor_boot` write and a
  first boot with `memtest=1`):
  1. bounce buffer `swiotlb=4096`: 56 MiB, no firmware risk;
  2. `cdsp-secure-heap`, `tz-tags`, the trust-ui-vm and oem-vm blocks,
     `hwfence`, `global-sync`: 262 MiB, plain RAM on One UI, no user in our
     tree;
  3. `hyp-ext-tags`, `hyp-ext-reserved`: 42 MiB, inside One UI's CMA block;
  4. `sec-qcom-rdx`: 173 MiB, own step (Samsung carve-out, upstream warns
     of a fatal error with one unnamed region of that list);
  5. splash 43 MiB: needs kernel code, later.
  Leave: modem (GPS runs on it), camera/cvp, TrustZone, hypervisor, uH.
  Steps 1-4 would bring MemTotal to about 10.84 GiB (One UI 10.92).
  Zero-gain cleanup: our `uh-heap`/`uh-guest` nodes fail to reserve at every
  boot because the bootloader adds its own first; deleting ours removes the
  two error lines.
- Display colour, analysis and package 2026-12-25 (laptop only, NOT seen on
  the tablet):
  - Samsung's `qdcm_calib_data` file is not what One UI uses in the owner's
    mode: SurfaceFlinger runs colour mode NATIVE, unmanaged. The tuning is
    mDNIe, tables inside `msm_drm.ko` of Android's `vendor_boot`, sent to the
    panel controller as three DCS packets. No per-tablet colour calibration
    exists (none in /efs, coordinate data uniform).
  - One UI runs Vivid here. Vivid is nearly the bare panel (plus skin-tone
    remap, a curve of unknown meaning, sharpening); our panel driver sends no
    mDNIe, so Plasma already shows about that. Reproducing Vivid exactly
    would mean sending Samsung's packets from the panel driver: not done.
  - One UI's Natural table is a clean sRGB emulation (3x3 matrix in gamma 2.2,
    white D65). New package `gts9p-display-calibration` 0.1.0-1 builds an ICC
    profile from it on the tablet (from Android's saved `vendor_boot`, read
    only; no Samsung data in repo or package) and offers
    `gts9p-display-calibration on|off|status` (KWin ICC profile for DSI-1).
    Checked on the laptop: profile accepted by lcms2 and by KWin 6.8.4's own
    loader; reproduces Samsung's Natural table within about 6 of 255.
  - DPU on this SoC: CTM and a 1024-entry gamma only, no degamma or 3D LUT.
- On the tablet, 2026-12-25: `gts9p-display-calibration` 0.1.0-1 installed;
  its service built `/var/lib/gts9p-display/panel-natural.icc` (2288 bytes)
  from Android's saved `vendor_boot`. `galaxy-companion-kde` 0.3.0-1
  installed: System page has "Screen colours" (Vivid / Natural), which calls
  `gts9p-display-calibration on|off`. The Companion's 156 tests pass on the
  tablet; its bridge reports the choice as available and currently Vivid.
  NOT yet seen: the profile switched on, and how it looks (owner).
  The calibration package is not in `rootfs/packages.txt` yet.
- Kernel with 112 patches (series tree `0c05c046c488`), on the tablet
  2026-12-25: `boot` `e2fedc370f1eb6a4`, `vendor_boot` `352ef6b433045112`
  from `work/kernel-74-r9` written and booted. Command line now has
  `swiotlb=4096` and, for this test only, `memtest=1`.
  - Memory: `MemTotal` 10818760 kB -> 11184684 kB (+357 MiB; One UI
    11454088 kB). The kernel's early memory test ran over the returned
    ranges without a bad range and without a reset. Then 7 GiB filled with
    random data and verified three times over two minutes: no mismatch, no
    kernel complaint. Fingerprint secure start (trusted app load) reaches
    `SECURE_READY` afterwards; Wi-Fi, modem and ADSP running.
  - The two failing uH reservations are gone from the log (the
    bootloader's `uh_heap_region`/`uh_guest_region` reserve). One overlap
    message is left: our `kaslr@b01ff000` duplicates the bootloader's
    `kaslr_region`.
  - 0112 lowest brightness: parameter `min_brightness` reads 12. NOT yet
    seen: the slider at 0 % staying visible (owner).
  - Not yet done on this kernel: sleep cycles, camera, monitor, USB
    sequence. Still to do: take `memtest=1` off again (next `vendor_boot`
    write), `sec-qcom-rdx` (173 MiB) as its own step.
- Found by the owner on the 112-patch boot, 2026-12-25:
  - No fingerprint target on the lock screen. Cause: nothing on Plasma
    starts `galaxy-companion-hardware` (user service, D-Bus activated; on
    GNOME the shell extension does). It only ran on earlier boots because
    Galaxy Companion had been opened. Fix in `galaxy-companion-gts9p`
    1.1.0.166-8: wanted by and part of `graphical-session.target`.
    Installed; started by hand this session (active, has WAYLAND_DISPLAY).
    NOT yet seen: started by itself after a restart; the target on the lock
    screen with it.
  - Power key did not sleep: my own test blocker (`x810-awake`,
    systemd-inhibit sleep:idle) was still running. Stopped. Not a fault of
    the kernel or the memory change.
- Screen lock switched on, 2026-12-25 (owner: display off did not lock):
  lock on resume and after 5 minutes idle, 5 s grace; on the tablet in the
  user's `kscreenlockerrc` (it had both set to false from the test phase)
  and as image default in `/etc/xdg/kscreenlockerrc`. This closes one of the
  four test-phase security items. Owner: fingerprint unlock works after a
  manual lock on the 112-patch kernel. NOT yet seen: the lock by itself
  after a sleep.
- Fingerprint overlay, second round (owner 2026-12-25: target looks poor,
  flicker when the overlay appears and disappears). Written, on the tablet
  by hand and in `galaxy-companion-gts9p` 1.1.0.166-9; NOT yet judged:
  - The darkening now follows the panel: the overlay reads the panel
    driver's `fod_mode` every 2 ms and darkens only while the high
    brightness is really on. Before, it darkened at the request, about a
    quarter of a second before the boost (dark flash), and the end was not
    tied to the panel either.
  - Optional target picture `/etc/gts9p-fingerprint-target.svg`, drawn in
    place of the ring. On the tablet: the fingerprint symbol from the
    owner's firmware extract (`udfps_lockscreen_fp.json`, converted; copy in
    ignored `device/fingerprint-target/`). Not in the repo or a package: by
    its name and content it is the Android open-source symbol, but this copy
    comes from Samsung's firmware. Taking it from AOSP (Apache-2.0) would
    allow shipping it; not done.
- Fingerprint overlay and lock screen, third round, 2026-12-25 (owner:
  better, but a bright flash when the overlay appears; the symbol comes too
  late and should always show on the lock screen). On the tablet in
  `gts9p-device` 1.0.982-4 and `galaxy-companion-gts9p` 1.1.0.166-10; NOT
  yet judged by the owner:
  - Darkening starts together with `Presented` (not when the panel reports
    its boost); the panel's state ends it. The overlay logs "panel boost N
    ms after Presented" for tuning.
  - `fprintd` runs with `--no-timeout` (drop-in `20-gts9p-stay.conf`).
  - `gts9p-lockscreen-fingerprint` (+ pacman hook on plasma-desktop's
    `LockScreenUi.qml`): the lock screen no longer stops its authenticators
    when the login mask fades to the clock, and its one-second heartbeat
    keeps running. Before, the finger was only listened for while the mask
    showed. Original saved on the tablet as `/root/LockScreenUi.qml.before`.
- Overlay bug found by the owner, 2026-12-25 (reader dead after a second
  lock): the overlay's idle exit released its claim but the process did not
  end (its surface is never unmapped, so dropping the application hold was
  not enough). It stayed without a claim, could not show the target and
  kept the service from starting a new one. Fixed: it quits. In
  `galaxy-companion-gts9p` 1.1.0.166-11, installed. Owner before that: the
  first unlock looked good (timing: panel boost 63 ms after
  Presented).
- Ramdump region returned (patch 0113, series tree `441264047f7e`), on the
  tablet 2026-12-25: `boot` `d771c4a9574cf479`, `vendor_boot`
  `bfe6a41627c29fc3` from `work/kernel-74-r10` written and booted (kernel
  itself unchanged; device tree rebuilt in `kwork74/r8`, not a full series
  build). `MemTotal` 11361496 kB = 10.84 GiB (+173 MiB; +530 MiB since this
  morning; One UI 11454088 kB). Early memory test without a bad range,
  7 GiB fill verified three times, fingerprint secure start ready, modem,
  ADSP and SPSS running, no kernel complaint. `galaxy-companion-hardware`
  came up by itself with the session (the -8 fix, now seen).
  - Open: 40 s after this boot logind started a suspend that failed at once
    with "Device or resource busy" (`systemd-suspend.service` failed, reset
    by hand). No power key press logged; who asked is not found yet. The
    boot before had no such attempt. To watch at the next boots.
  - Still on the command line: `memtest=1`.
- Overlay missing after the restart (owner, 2026-12-25): the hardware
  service, now started with the session, came up at the same second as
  KWin, before KWin had handed `WAYLAND_DISPLAY` to systemd; every overlay
  it started said "this compositor has no layer-shell". My statement above
  that the -8 fix was "seen" covered only that the service ran, not that
  its overlay could draw. Fixed in `galaxy-companion-gts9p` 1.1.0.166-12:
  ordered after `plasma-kwin_wayland.service` and an `ExecStartPre` that
  waits for `WAYLAND_DISPLAY`. Service restarted by hand this session (has
  the variable). NOT yet seen: correct after a restart.
- The ramdump-region boot had no unexplained suspend: the owner had pressed
  the power key.
- Fingerprint overlay, fourth round, 2026-12-25 (owner: still a brief
  bright flash; 6 to 8 s after a wake until the symbol shows). In
  `galaxy-companion-gts9p` 1.1.0.166-13, installed; NOT yet judged:
  - Bright flash: the overlay read the panel's `fod_mode` in its main loop,
    and that read waits for the driver's write that switches the boost on;
    the loop stood still and the darkening timer fired late ("darkened with
    it" in the log, boost 54-57 ms after Presented). Now read in a thread;
    darkening 30 ms before the expected boost (second number in
    `/etc/gts9p-fingerprint-dim` tunes it). End of a read: the panel's boost
    ends before `LightReleased`; the overlay undims when the panel says so.
  - Late symbol: after an unlock the overlay left after 5 s, and the service
    starts a new one at most every 10 s (seen: armed 15:05:13.2, overlay
    15:05:15.1, exactly 10 s after the previous start). Overlay now stays
    for an hour; retry interval 2 s. It also follows logind's `LockedHint`
    and shows the symbol at once when the session is locked, faint until
    the reader is armed (resume to armed takes 2.3 to 4 s: fprintd closes
    the device left open over suspend, the lock screen restarts its
    worker).
- Overlay timing, state 2026-12-25 evening: user-space alignment of the
  darkening with the panel boost is given up as not reachable (owner still
  saw a flash with "darkened before it" and "undimmed while the driver
  switched" in the log; at 15 % brightness the boost is 10x the desktop, one
  frame shows). On the tablet by hand (not packaged): darkening in the
  frame reported as Presented, kept 20 ms after the driver starts switching
  back. One broken hand install in between (a definition lost in an edit,
  overlay did not start; fixed within minutes; undefined-name check added
  to my install step). Owner asked for the kernel-side darkening as One UI
  does it: in work.
- Bootloader splash (owner's question): the pictures (`custom_logo.jpg`,
  `orange_state.jpg`) are loaded from the `imagefv` partition (bootloader
  log in `debug`). `imagefv` is an ELF image with a certificate chain, so it
  is verified by the firmware's secure boot, which the bootloader unlock
  does not switch off. There is no `up_param` partition on this model.
  Not changed, and not to be tried: a modified `imagefv` fails verification.
- `memtest=1` removed from `packages/linux-gts9p/cmdline.txt` (takes effect
  with the next boot set).
- 2026-12-25: owner: `sudo` by finger works on the tablet (Konsole). The
  prompt named the finger ("right index finger"); owner wants it plain, as
  on Android. `gts9p-fingerprint` 1.94.100.935-3 (installed) rewrites the
  fprintd message catalogues with `generic-finger-prompt` (pam_fprintd is a
  taken binary; its texts go through gettext) and adds an English one.
  Checked on the tablet with `gettext` for en_US and de_DE; the prompt in
  Konsole itself NOT yet seen by the owner. Polkit dialog by finger: still
  untested.
- 2026-12-25: owner: "Natural" could not be switched on in Companion. Cause:
  `gts9p-display-calibration on` set only the profile path; KWin also needs
  `colorProfileSource.ICC` (my earlier "works" was the status after a hand
  test with both). Fixed in `gts9p-display-calibration` 0.1.0-2, installed;
  on/off/status seen switching over SSH, the look NOT yet judged by the owner.
- 2026-12-25: owner: brightness at 0 % now leaves a visible picture (kernel
  floor, patch 0112, level 12). Confirmed on the tablet.
- Battery health 0 %, analysis 2026-12-25 (read-only on the tablet, nothing
  changed): the gauge driver (`sm5714-battery`) has `charge_full_design`
  (9800000) but no `charge_full`/`energy_*`; UPower then reports capacity 0,
  its "not known"; Plasma's battery popup prints that as "Battery Health:
  0%" (`BatteryItem.qml` tests an int against ""), Info Centre hides it.
  No true figure exists: One UI's `charge_full` is the design constant,
  Samsung's health is a slow counter kept in `efs` (off limits), and the
  chip's own estimate (71 %) is unverified and implausible. A one-line
  powerdevil patch that hides the row for 0 is in
  `work/battery-health/` (applies to 6.8.4; NOT built, NOT installed).
  A true figure would need a measured discharge (integrate `current_now`
  from 100 % down to 10 %).
- Splash memory 43 MiB, 2026-12-25: two patches written and compiled, NOT
  in the series yet, NOT run on the tablet (`work/splash-memory/`, branch
  `splash-memory` in `work/kbuilder/kwork74/wt-splash`). The reservation is
  our own device tree's `splash_region` (`no-map`); One UI's tree has the
  same node without `no-map`. Design: keep the node, drop `no-map`, point
  `&mdss` `memory-region` at it, and let msm free the pages at takeover
  (after the SMMU has taken the display's stream and MDSS has reset the
  core). Unproven until booted: how the bootloader treats the changed node,
  and that nothing in firmware still touches the range. Test: "released the
  boot framebuffer" in the log, MemTotal +44032 kB, fill-and-verify
  (`memtest=1` does not cover this range).
- Battery health, Samsung's records, read 2026-12-25 from the laptop's
  backup image of `sec_efs` with `debugfs` (no access to the tablet; the
  rule is never to WRITE `efs`/`sec_efs`, reading is allowed):
  `FactoryApp/asoc` 98 (last changed March 2025), `batt_discharge_level`
  6089 = 60.9 full discharges (still counting in December 2026),
  `batt_beginning_date` end of March 2024, `heatmap_to_cycle` 280.2
  (meaning not established). Owner: the tablet has had more than 60 cycles,
  so the counter was reset at some point; the beginning date (the files
  themselves are from mid 2023) fits a reset or battery/board service then.
- Kernel-side fingerprint darkening, 2026-12-25: patches 0114-0119 (mixer
  colour-fill stage, synced with the panel's brightness command at
  Samsung's timing; off by default, `panel_samsung_ana38407.fod_dim`), plus
  0120-0121 (splash memory). Series now 121 patches. Compiled only; NOT
  run on the tablet. 0117 also changes the normal path (leaving the mode
  with DCS 0x53 = 0x20 instead of 0x28, which made the panel fade over
  several frames: a likely part of the end-of-read flash).
  `galaxy-companion-gts9p` 1.1.0.166-14 (built, not installed): the overlay
  leaves the darkening to the kernel when `fod_kernel_dim` reads 1 and
  paints only the corners of the bright square black; it also carries the
  hand-installed timing state (dark side at both ends) for kernels without.
- Samsung's battery bookkeeping, analysed 2026-12-25 from the firmware's
  `heatmap` daemon and `services.jar`, Samsung's kernel source and the
  `sec_efs` backup (no tablet access). Corrects two earlier notes: reading
  efs is allowed (only writing is not), and `heatmap_to_cycle` is known:
  - `heatmap_to_cycle` (280.2) is NOT a cycle count: a weighted sum of the
    minutes spent above 80 % charge and above 26 C (stress score of the
    `heatmap` daemon; the tablet's value reproduces exactly from its 8x8
    table). No consumer found in /system.
  - `asoc` 98 is a stored minimum. The chip's own counter restarts at 100
    after a gauge reset (power loss to the chip, or the bootloader's
    `fg_reset` around recovery/Download boots) and then steps down at most
    1 per 16 chip cycles; chip cycle counter 2 on 24 Dec. Android lowers
    the stored value only when the chip's falls below it. So 98 says
    nothing about present health.
  - `battery_cycle` 60 = sum of 1 % level drops / 100 while Android ran:
    60.9 full-equivalent discharges; 227 cable insertions.
  - The 80 % limit is charger logic only (`batt_full_capacity`, charging off
    at the limit, on again at limit - 2); no gauge parameter changes. Side
    effect: the battery never reports Full. Whether the chip's internal
    estimate needs a full charge is unknown (chip firmware).
  - Samsung keeps no measured capacity on this tablet (all constants). The
    chip's 71 % was read two cycles after a reset: not trusted. A true
    figure needs a measured discharge between two rested points.
- Kernel of 121 patches (bundle `work/kernel-74-r11`, boot c073a020,
  vendor_boot e848689f) ON THE TABLET since 2026-12-25 16:40, with owner's
  consent; `memtest=1` gone. First boot:
  - splash memory: `released the boot framebuffer splash_region, 44032K`
    at 1.11 s, MemTotal 11405440 kB (+43944); fill-and-verify of 7 GiB
    three times OK; no bad-page or context-fault line. Whether the
    bootloader's picture still showed: not yet asked.
  - kernel darkening: `fod_dim` switched on by hand for this boot (off
    again after a reboot); `fod_kernel_dim` 1; one hand test
    `fod_mode` 1, 2 s, 0: both writes succeeded (25 and 32 ms),
    `fod_dim_stats` `2 0 0 851 950` (no late frame; command 0.85 ms and
    kickoff 0.95 ms after the vsync). How it LOOKS: not yet seen by anyone.
  - `galaxy-companion-gts9p` 1.1.0.166-14 installed;
    `galaxy-companion-hardware` came up by itself after the reboot with
    `WAYLAND_DISPLAY` set (the -12 fix); an overlay on screen after a
    reboot still to be confirmed by the owner.
  Still to do on this kernel: more reboots with log checks, sleep cycles.
- 2026-12-25, owner on the tablet with the 121-patch kernel: the
  kernel-side darkening WORKS (no flash reported any more), the bright
  square sits in the right place, and the fingerprint symbol appeared on the
  lock screen after the reboot (the -12 service fix: confirmed). Complaint:
  a black square box around the symbol while pressed (my opaque corners,
  drawn larger than the kernel's square).
  Built, NOT yet installed (tablet asleep): `galaxy-companion-gts9p`
  1.1.0.166-15 (corners darkened by the kernel's own alpha, exactly the
  kernel's square, instead of black) and `gts9p-device` 1.0.982-5
  (tmpfiles rule that switches `fod_dim` on at boot).
- 2026-12-25 evening: -15 and `gts9p-device` -5 installed; owner: the
  square is mostly gone but still flashes at tap and release (the corners'
  darkening is a compositor frame, the kernel's is not: same two-path
  problem in small). `galaxy-companion-gts9p` 1.1.0.166-16, installed, NOT
  yet judged: with the kernel darkening the white spot is the kernel's
  whole square, so nothing in it depends on timing.
- 2026-12-25 evening, kernel darkening, a fault: with `fod_dim` on, reads
  at 16:47 matched (also after two short sleeps); after the first long
  sleep (16:57-17:07, entered by idle) EVERY read failed (12 in a row,
  result 32, score about 9.0M each time against 83M for a match). With
  `fod_dim` written 0 at 17:33 (nothing else changed) the next read matched.
  So the fault is in the kernel darkening path after a long/idle sleep;
  cause not yet known (suspect: reader pressed while the screen was off,
  fprintd's `fod_mode` writes failing with EPIPE, state left behind).
  `fod_dim` is OFF on the tablet for now (by hand; the tmpfiles rule of
  `gts9p-device` -5 would switch it on again at the next boot).
  "Atomic commit failed: EBUSY" from KWin on brightness changes: also on
  the two previous boots, not new with this kernel.
- CORRECTION to the entry above (2026-12-25 evening): "the fault is in the
  kernel darkening path" is NOT established. A review of the journal shows
  the same failing result (32, score about 9.0M, repeated capture step) nine
  times on the old kernels earlier the same day: it is the ordinary "no
  match", not a dark image. Every failing read went through the
  synchronised path without error (`fod_dim_stats` counts add up), the
  "Broken pipe" lines also occur seconds before good reads, and no read was
  taken with `fod_dim` off after a long sleep on this kernel. The owner had
  said the hands might have been wet. Code review found no state left
  behind by suspend, screen-off or failed writes. Open: three reads with
  dry hands and `fod_dim` on, then the same after a long idle sleep.
  `fod_dim` switched ON again for that. Patches 0122 (the synchronised
  sequence in Samsung's command order) and 0123 (35 ms settle before the
  panel may fade again on exit: a candidate for the release flash) are in
  the series, compiled, NOT on the tablet; series 123 patches.
- 2026-12-25 18:54, owner: reads work with `fod_dim` on. Journal: after a
  58-minute sleep (17:56-18:53) the first read matched (score 83M), then
  after two more short sleeps 2 matches and 1 ordinary miss. So the
  kernel darkening does NOT break reads after a long sleep; the earlier
  run of failures was not the kernel (finger condition most likely).
- 2026-12-25, owner on `fod_dim`: the rest of the screen no longer flashes;
  the white square is not round like Samsung's; while pressed the colours
  change and gradients show stripes (banding: the mixer's multiply leaves
  about 77 of 256 steps on an 8-bit output). Banding/colour: in work in the
  kernel. `galaxy-companion-gts9p` 1.1.0.166-17 (installed, NOT judged):
  round white spot again, the square's corners darkened by the kernel's
  alpha from 8 ms after Presented until 20 ms after the driver starts
  switching back.
- Battery health: owner wants it done properly, not hidden. New package
  `gts9p-battery-health` 0.1.0-1 (installed; in tools/build-packages.sh,
  not in rootfs/packages.txt): `systemctl start gts9p-battery-measure`
  measures the capacity over one discharge between two rested points
  (25 min idle each, run down to 15 %), holding a sleep lock; result in
  `/var/lib/gts9p-battery/results.json`. Smoke test on the tablet: starts,
  waits for unplug, lock taken and released on stop. No run done yet.
  Next, after a credible result: report it as `charge_full` from the driver.
- Kernel build r11 (123 patches, with 0122/0123) passed; not bundled, not
  on the tablet (waiting for the banding work to go into the same kernel).
- 2026-12-25: owner on -17: the square shows for a split second before the round spot (KWin gets no frame out while the kernel switches, so the corners came after the boost). -18, installed, not judged: corners dark in the frame of the white disc.
- Banding/colour with `fod_dim`, analysis 2026-12-25 (code and Samsung's
  panel data, nothing run on the tablet): the mixer works in 10 bits and
  mainline truncates to the panel's 8 without dither (dither only for 6
  bpc). Patch 0124: PINGPONG spatial dither to 8 bits while the picture is
  darkened (`msm.dpu_dither` 0/1/2, default 1). Patch 0125: this panel
  (AMSA24VU05) is at 557 cd/m2 at the level the driver sends (1623), not
  634: that was the Ultra's figure; the picture was darkened 12 % too much.
  Series 125 patches, tree d5905a11; full build r12 started. NOT on the
  tablet. Left alone: One UI lights the reader with level 1975 (634 cd/m2)
  on this tablet, we use 1623; the overlay's own `FOD_NITS = 634` (only
  used without the kernel darkening) has the same error.
- Kernel of 125 patches (bundle `work/kernel-74-r12`, boot 13399a68; only
  `boot` written, owner's consent) ON THE TABLET since 2026-12-25 20:01.
  First boot: splash memory released, MemTotal 11405440 kB, no new error
  lines against the previous boot, `fod_dim` on by the tmpfiles rule,
  `fod_kernel_dim` 1, `dpu_dither` 1, alpha 234 at the lowest brightness
  (was 235); one hand test fod_mode 1/1 s/0 succeeded, stats
  `2 0 0 3345 3479` (not late; later in the frame than on the last kernel,
  as expected with two more commands before the kickoff). Banding, colour
  and release flash: NOT yet judged by the owner.
- 2026-12-25 20:1x, owner on the 125-patch kernel: banding GONE (dither
  works). Still: the rest of the screen gets a bit brighter during a read
  (brightness 308 at the time; alpha about 160), and a box around the
  reader on touch, sometimes the whole square, sometimes a thin border.
  `galaxy-companion-gts9p` 1.1.0.166-19 (installed, not judged): the
  corner square is the kernel's rectangle through the overlay's own
  mapping (was a square 2 px larger: the thin border; output scale is
  1.75) with an unsmoothed edge; `FOD_NITS` 557. `fod_dim_gain` set to 104
  by hand for this boot as a first try against the brightening.
- 2026-12-25 late, owner's tuning of `fod_dim_gain` on the 125-patch
  kernel: at level 308 neutral between 104 (a bit brighter on touch) and
  105 (a bit darker); at level 1085 (50 %) between 118 (brighter) and 119
  (good). One factor does not fit both: the darkening model needs a
  different curve for this panel (fit through the two points: as if the
  fingerprint mode were about 727 cd/m2 with gamma 2.29). In work in the
  kernel, together with a round hole drawn by the kernel (owner: the square
  around the reader is to go). Gain stands at 118 by hand for
  this boot.
- Animated fingerprint symbols, 2026-12-25 (owner's request):
  `galaxy-companion-gts9p` 1.1.0.166-20, installed, NOT yet seen by the
  owner. `gts9p_lottie.py` (own renderer, checked on the laptop against all
  nine files) draws Android's Lottie files from
  `/etc/gts9p-fingerprint-animations/` (owner's extract; on the tablet and
  in ignored `device/` only, never packaged): opening lock on unlock, check
  mark elsewhere, red mark on a miss and back. The overlay learns the
  result from fprintd's `VerifyStatus` signal; whether that signal reaches
  a program that did not ask for the read is NOT confirmed yet (listener
  `x810-fpsignal`, one hour, log /tmp/x810-fpsignal.log). Without it the
  symbol simply stays still.
- 2026-12-25, owner: the animated symbols look good (so `VerifyStatus` does
  reach the overlay), but larger than the still symbol was. Measured: the
  fingerprint was 1.69 times too tall (the still picture has margins). -21,
  built, NOT installed yet (tablet asleep): whole animation at 1.78 radii,
  fingerprint as tall as before, ring inside the reader's circle.
- Kernel patches 0126-0129 (series 129, tree 43603c9c), 2026-12-25:
  compiled and reviewed, NOT on the tablet; full build r13 started.
  - 0126: the S9+ panel's own darkening table, fitted by eye to the owner's
    gain tuning at levels 308 and 1085 (pass = 88 (level/308)^0.439);
    `fod_dim_gain` 100 is the new neutral. Outside those levels it is
    extrapolated.
  - 0127-0129: round light: a small mask picture (black at the darkening's
    alpha, transparent disc) on a spare DMA pipe, in the same commit as the
    fill; `fod_dim_round` attribute, parameter of the same name to go back
    to the rectangle; falls back by itself when no pipe is free.
  - `galaxy-companion-gts9p` 1.1.0.166-22 (built, not installed): leaves the
    corners to the kernel when `fod_dim_round` reads 1; includes the smaller
    animations of -21.
- 2026-12-25: `galaxy-companion-gts9p` -21 (smaller animations) installed when the tablet woke; not judged yet. Kernel r13 (129 patches, bundle `work/kernel-74-r13`, boot cdc7a2a6, only `boot` changes) built, waiting for the owner's consent.
- Slow wake (owner, 2026-12-25 21:40), cause found in the tablet's log:
  `irq 247: nobody cared`, `Disabling IRQ #247` while entering sleep. That
  is the Bluetooth UART; `qcom_geni_serial_isr` refuses interrupts between
  `uport->suspended = 1` and the port's shutdown. The resume then waited
  4.0 s for Bluetooth (`Opcode 0x0c01`, `0x2042 failed: -110`; normal
  wakes: about 0.01 s after the tasks thaw), and Bluetooth is dead until
  a restart. In 2 of 16 sleeps on the last two boots, none in the nine
  boots before. Patch 0130 removes the refusal. Whether it helps needs many
  sleeps on the tablet; series 130, build r14 replaces r13 (never
  installed).
- On the tablet since 2026-12-25 21:55 (owner's consent): kernel r14 (130
  patches, boot 0d5d4276; only `boot` written) and `galaxy-companion-gts9p`
  -22. After the first boot: `fod_dim_gain` 100, `fod_dim_round` 1, one press
  switched by hand without display errors in the log. NOT yet seen by the
  owner: round light, brightness while pressed, animation size. Patch 0130
  (slow wake) not yet proven, needs many sleeps.
- 30 timed sleeps on kernel r14, 2026-12-25 22:00-22:08 (`rtcwake -s 9` +
  `systemctl suspend`, 15 s per cycle, Bluetooth on): 30 of 30 slept, no
  lost interrupt, no Bluetooth errors, longest thaw-to-exit 0.015 s. With
  the owner's two before: 32 without the fault that had hit 2 of 16.
- Owner, same evening: the animation has the right size (-21/-22). The white
  disc stays on after the finger is lifted: the driver blocks 0.6-0.9 s in
  the capture and comparison without looking at the finger. Fix in
  `gts9p-fingerprint` -4 (patch 0004: a thread watches the finger; light off
  on release or once the image is taken; no change to secure commands):
  installed 2026-12-25 22:16, effect not seen by the owner yet.
- Reader ready after a wake: 1.7-3.6 s, median about 2.5 s (32 wakes);
  8-9 s the first time after a boot, because the secure stack starts with
  the first request. Cause of the 2.5 s not measured yet.
- Reader start measured without sleep (three runs): Claim 0.65-0.75 s (secure
  session opened anew), VerifyStart 0.15-0.2 s, together about 0.95 s. The
  rest of the 2.5 s after a wake is still open; fprintd closes the session
  at every suspend. `ubuntu-gts9u-fingerprint-secure` is not enabled at
  boot, hence the 8 s for the first use.
- Owner, 2026-12-25 22:17, kernel r14: the light is properly round and the rest of the screen keeps its brightness while pressed (which brightness levels were tried was not said).
- Owner on -4, 2026-12-25 22:18: disc still stayed on, without the boost.
  Log: a tap of 66 ms, over before the panel switched; the driver dropped
  the light request without announcing it, so the overlay kept its white
  disc. Installed the same evening, NOT yet seen by the owner:
  - `gts9p-fingerprint` -5: the end of such a request is announced;
    `galaxy-companion-gts9p` -23: the disc also goes when no boost follows
    within 0.6 s.
  - `gts9p-device` 1.0.982-6: lock screen asks for the reader every 0.2 s
    instead of 1 s (one recorded wake: 1.2 s passed before the first call to
    fprintd, then 0.8 s Claim and 0.3 s VerifyStart); `pam_fprintd
    timeout=85` instead of 30 (after a timeout the reader was away for about
    4 s); `gts9p-fingerprint-start.timer` starts the secure transport 25 s
    after boot (owner's wish), not yet tried with a restart.
- Owner, 2026-12-25 22:36: works (disc goes with the finger, short taps
  included). Log: reader ready 1.49-1.66 s after five wakes (median 1.57;
  before about 2.5); light off on "finger lifted" and "image taken" both
  seen. Start after boot not tried yet.
- Decision of the owner: the first login after a boot takes the password, no
  finger at plasmalogin. As installed: only `sudo`, `polkit-1` and
  `kde-fingerprint` (lock screen) use `pam_fprintd`. But the test phase's
  autologin is still on, so a boot currently asks for nothing.
  Owner, same evening: autologin stays on until the final release; turn it off there.
- Decided by the owner, 2026-12-25: Android goes with the final install
  (docs/REMOVE-ANDROID.md), dual boot is switched off but not removed; the
  boot splash is wanted; Vivid (no calibration) stays the default.
- Boot splash (Plymouth, theme bgrt with the wordmarks from this tablet's
  bootloader): packaged in `gts9p-device` 1.0.982-7 and `linux-gts9p`
  7.4.0-6 (only `vendor_boot` changes, for `splash`). NOT on the tablet yet.
- Bootloader pictures (`imagefv`), second look: the whole picture segment is
  covered by a hash in Samsung's signed table. Reports for the S23 Ultra of
  changed pictures exist, none for this tablet, and the guide's thread is
  closed. Not tried. Relocking with own keys: no sign of `avb_custom_key` in
  `abl`, and unlocking again may be impossible; do not relock. Third look,
  2026-12-26: the same result, summary in docs/BOOTLOADER.md.
- 2026-12-25 23:20: splash installed (`gts9p-device` -7, `vendor_boot` with
  `splash`) and restarted. Log: Plymouth runs from 3.1 s to 18.4 s, through
  the panel recovery; no failed unit. How it looks: NOT yet seen by the owner.
  Same boot: the fingerprint reader's secure transport started by its timer
  at 26 s and was ready at 31.9 s, without anyone asking for it.
- `super` copied to the laptop and verified against the tablet's SHA-256.
- Owner, same evening: at the change from the bootloader to Linux about 1 cm
  of static at the top of the screen, then text, then the splash.
  - Text: measured with a recorder of the text console over one boot: exactly
    one line, `gts9p-initramfs: root ... starting the system`, 2.6-3.2 s. In
    `linux-gts9p` 7.4.0-7 it goes to the kernel log only
    (`quiet-initramfs.py`, changes `init_boot`).
  - That boot stopped at the text console: the recorder had taken /dev/tty1
    as its controlling terminal, so plasmalogin was refused. Not a fault of
    the splash. Recorder removed, desktop started by hand.
  - Static: open. Idea, not proven: the display unit is reset while the panel
    still shows the bootloader's picture; patch 0131 (device tree) holds the panel in
    reset from the start of the pin controller.
- `gts9p-device` -8: splash theme `gts9p`, bgrt with a spinner of 96 instead
  of 32 pixels (owner's wish). Installed; its look NOT yet confirmed.
- CI kernel, test on the laptop: the normal build with a key of its own
  passes and gives r14's device tree. So does the debug kernel (7.4.0-x810-debug,
  not run on the tablet).
- 2026-12-25 23:45: `boot`, `init_boot`, `vendor_boot` written (r15: quiet
  ramdisk, patch 0131; kernel unchanged) and restarted: no failed unit,
  desktop up, panel id read as before. Whether text and static are gone: NOT
  yet said by the owner. Sleep and wake with 0131: not tried yet.
- Owner, 2026-12-25 late: static gone with r15 (the panel held in reset),
  but the display was dark for long; sleep and wake work with it.
- For a seamless boot (on the tablet since 2026-12-26 00:01), measured from the r15
  boot's log:
  - Kernel r16: instead of holding the panel in reset, patch 0131 stops the
    bootloader's display engine after a whole frame, so that the panel keeps
    the picture itself; the text console waits for the first text
    (`FRAMEBUFFER_CONSOLE_DEFERRED_TAKEOVER`). Assumes autorefresh; the
    kernel log says "boot picture: intf1 ...".
  - `gts9p-device` -9: no suspend test at boot when the panel has answered
    with its id (it did at 1.37 s); the login manager waits for the display
    only, not for the sound chips (4.2 s); the splash's picture stays until
    KWin draws.
- 2026-12-26 00:01, kernel r16 and `gts9p-device` -9, one boot: the log
  shows the bootloader's autorefresh on, stopped after a whole frame
  (0.95-1.0 s); the text console never took over; panel set up at 3.91 s by
  the splash; no suspend test; KWin at 10.5 s (before 16.9 s). Wi-Fi,
  Bluetooth, speakers' sink, motion and light sensors, camera relays and the
  fingerprint transport are up; no failed unit, no new kind of error line.
  Owner: one white flash of the whole panel, then black, then the splash.
  The flash comes right after the bootloader's picture (owner), so at the
  reset at 1.0 s: this panel does not keep a picture once the link is down.
  Kernel r17 (on the tablet, one boot): the panel goes into reset first, the
  bootloader's picture is copied into the console's framebuffer and committed
  again. NOT solved: the owner saw static, then black until the splash. The
  copy itself is intact (read back from /dev/fb0), and the commit returned 0
  0.7 s after the old picture stopped, so the panel does not show that frame.
  Not known yet: whether the static comes at the stop or at the switch-on
  (the panel is switched on before its first frame is sent).
  Samsung's source and the stock dtbo: `samsung,delayed-display-on = <1>` for
  this panel, "display on" goes out with the second frame, "to avoid garbage
  image output from wakeup". Patch 0132 does the same (kernel r18, `boot`
  `d138d5a5a5be98a1`, on the tablet since 2026-12-26 00:41, no new errors),
  and sends the boot picture three times. Owner's view of r18: at the end of this file.
  With r17 a second boot looked clean to the owner, the first had static:
  it varies, so judge r18 by several boots.
- **Samsung's kernel source against ours** (source and device trees only,
  2026-12-26; `SM-X810_16_Opensource`, unpacked in ignored `work/samsung-src`):
  - Missing here: `QCOM_SPMI_TEMP_ALARM` (overheat alarms of the power chips)
    is `=m`, but `build-kernel-series.sh` installs only a fixed list of
    modules, so it is not on the tablet and two alarms have no driver.
    The same for `QCOM_ICC_BWMON` (less important: the CPU clock already
    votes for memory speed) and `VIDEO_QCOM_IRIS` (video decoding).
    The alarms are built in from r47 on, see "Kernel r47" below.
  - Samsung lowers the charge voltage with age (`battery,age_data`: 4.40 V,
    from 300 cycles 4.38, 400 4.36, 700 4.34, 1000 4.29 V); ours stays at
    what the bootloader leaves (assumed 4.40 then; read on 2026-12-28: 4.38 V).
  - No hardware watchdog in our device tree (r47 has one, see below).
  - S Pen: Samsung waits 200 ms after power-on before the first query; ours
    asks at once, up to 10 times, each 1.3 s when the bus hangs, and the boot
    waits for it. Fix: probe asynchronously, wait first. (What r47 does
    instead, and why, is under "Kernel r47" below.)
  - Sleep: Android's cnss2 either leaves the Wi-Fi firmware in its own low
    power mode or switches the chip off (WLAN_EN low). Ours resets it and
    leaves it powered. Supports the suspicion in `work/sleep-drain`; still
    NOT measured: the awake measurement of 2026-12-26 reset the tablet when
    it cut the chip's power with the link up (`work/sleep-drain`). Not the cause: `sync_state` (done, only gcc and gpucc
    wait), the `wlan_pdc` voltage table (we send the same one).
- **Rare 10 s delay at boot** (2 of about 40 boots, also with an older
  kernel): 8 I2C timeouts on a8c000.i2c, the S Pen digitiser's bus, before
  the display driver starts. The digitiser came up afterwards both times.
- -9 had lost the splash theme with the larger spinner (my packaging
  mistake); -10 has it again and fails to build without it. Installed, seen
  only after the next restart.
- Deep sleep lost through the fingerprint stack, 2026-12-26, kernel r18, one
  boot, two 25 s sleeps: with `ubuntu-gts9u-fingerprint-secure` not yet
  started 24.7 s in CXSD/AOSD/DDR; after starting it (SPSS up) 0 s. Three
  sleeps of the boot before, reader started at boot: 0 s as well. All of
  Linux's own RPMh votes were 0 in those sleeps. The good figures of
  2026-12-24/25 are from boots before SPSS was started. Cause and fix:
  next entry. Battery cost not measured. With `gts9p-fingerprint` before -6 sleep drain figures with the reader on do
  not compare with the 0.87 %/h of 2026-12-24.
- Wi-Fi chip never powered off in sleep: `pci_host_common_d3cold_possible()`
  returns 0 at the root port (traced), because the port advertises hot-plug
  (upstream found the same). Upstream: with that cleared, D3cold and resume
  worked, and it is not needed for CXSD. Patch 0134, next entries.
- Owner on r18, 2026-12-26: the logo comes back, but some static and a short
  black moment remain at the hand-over; screen fine after a wake.
- Fixed on the tablet, 2026-12-26, `gts9p-fingerprint` -6 (patch 0005), kernel
  r18, 25 s sleeps, time in CXSD: fingerprint modules only 24.0 s; plus SPSS,
  `sec_nvm` and `spdaemon` 24.5 s; plus the secure owner (-5) 0 s; complete
  stack with -6 24.3 s (`SECURE_K250A_BUS closed`, `SECURE_READY`). `KV2_INIT`
  left the K250A's bus open in TrustZone; the owner now sends `KV2_DEINIT`
  (allowlisted) once per boot, after the restore, and the driver no longer
  repeats the restore. One timed sleep. Owner, 2026-12-26: everything works;
  the first reads failed, later ones matched, also after a sleep. The log has
  ordinary non-matches there and no transport errors; the owner suspects the
  matte screen protector. Enrolling with -6 works (owner, 2026-12-26).
- Kernel r19 on the tablet, 2026-12-26 (`boot` only): FAILED for the boot
  picture. The link was parked, the panel answered (80 00 05, brightness
  1024) and was taken over without a reset, but the owner saw static, then
  black and no picture. Display off/on (full set-up) from the desktop
  brought it back. So the panel is not in a usable state when Linux finds it;
  since when is unknown. The static also came with r18, which pulled the
  reset 1.06 s into the boot.
- Kernel r20 on the tablet, 2026-12-26 (`boot` only): asked for its state at
  1.23 s, the panel said power mode 0x0 (sleep in, display off), signal mode
  0x80, 0xff link errors; full set-up, logo back at 1.55 s. Owner: static,
  black, then the logo. Likely cause of the static: the SMMU is reset at
  0.516 s without a mapping for the display ("preserved 0 boot mappings"),
  which gets a domain without the logo's memory at 0.518 s, while the old
  picture is read until 1.02 s. Samsung has `qcom,handoff-smrs` for it. That
  the panel falls asleep from this noise is an assumption, and that reading
  itself is not reliable (next entry).
- Kernel r21 on the tablet, 2026-12-26 (`boot`, `vendor_boot`; first version of
  0135): starts, no failed units. The logo's memory was mapped, but only after
  the display was attached to its new domain ("not able to establish FW
  requested direct mapping", then a successful retry). The panel's state read
  as 0x20 with 0.2 s delay: probably a lost answer, the code did not check it.
  Set up anew, logo back at 1.86 s. Owner's view: not recorded yet. r22:
  next entry.
- Kernel r22 on the tablet, 2026-12-26 (`boot` only): the display reads the
  logo through the SMMU without a gap (identity domain). Checked readings at
  1.28-1.49 s: power mode 0x0 (asleep, display off), 255 link errors; logo
  back at 1.82 s. Owner: still a stripe of static of about 1 cm, then black,
  then the logo. So the SMMU was not the (only) cause. The stripe is at the
  top of the screen.
- Measured with a test kernel (r22 plus 2 s pauses between the steps of the
  hand-over, one start, not in the series), 2026-12-26: the display's frame
  counter stands still (719, line 1752) from the first reading at 1.08 s,
  before our hand-over touches anything. Owner: about 9 s from the static to
  the logo, which came back at 9.91 s, so the picture breaks about 0.9 s into
  the start. The earlier attempts (r16-r22) all came too late. r22 is back on
  the tablet. Suspect: `clk_rcg2_shared_ops` switch the display's main clock
  to 19.2 MHz when `dispcc-sm8550` registers it; mainline exempts SM8450 from
  that. Fix in patch 0136 (r23).
- **Seamless boot picture works**, 2026-12-26, kernel r23 (`boot` only), one
  start. Owner: no fault seen this time. Log: the bootloader's picture
  still runs at 1.05 s (2 frames in 34 ms) and is stopped at 1.13 s; the panel
  is awake (power mode 0x1c, 0 link errors, brightness 2047) and taken over
  without a reset; Linux shows the logo again at 1.41 s. No failed units.
  Owner after further restarts,
  a sleep and fingerprint unlocks in portrait and landscape: all work.
- **Wi-Fi chip off in sleep works**, 2026-12-26, r23, one timed sleep with
  `pcie_qcom.d3cold_in_suspend=Y`: 23.9 s of 25 s in CXSD, AOSD and DDR sleep;
  the trace shows link, PHY and the chip's power switched off and on again.
  Firmware loaded anew, connected again 5.2 s after the wake. Harmless noise
  in the log: "Timeout waiting for L2 entry", `qcom_mhi_qrtr` resume -107.
  Battery saving: NOT measured.
- `gts9p-device` -11 (chip off in sleep unless "stay connected" is chosen) and
  Companion for Plasma 0.3.0-3 (choice of the two Wi-Fi sleep modes) are on
  the tablet since 2026-12-26. 157 Companion tests pass on the laptop. The
  owner switched it to "stay connected" in the window: it works; Wi-Fi drops
  once then, because the firmware takes the mode only when it starts. Since
  0.3.0-4 it is a toggle again (owner's wish), and its text says so.
- Both modes in the owner's use, 2026-12-26 (log): chip off, 21 min asleep,
  connected again 6 s after the wake; stay connected, still associated after a
  sleep of 6 s and woken by an incoming SSH connection. Long sleeps in that
  mode and the drain of either: NOT measured.
- System image rebuilt on the laptop, 2026-12-26, with `linux-gts9p` -9 (the
  boot images of r23, the same as on the tablet) and fingerprint -6;
  `check-rootfs.sh` passes. NOT installed on a tablet. `build-rootfs.sh` now
  also updates dependencies in an existing target and fails if one is old: it
  had kept fingerprint -5.
- Owner, 2026-12-26: the fingerprint icon shows in landscape only. Cause:
  upstream's overlay places it once and can only guess Plasma's rotation.
  Fix in `galaxy-companion-gts9p` -25 (asks `kscreen-doctor`; -24 had left and
  right swapped). Owner: the icon is in the right spot now.

## Before the clean installation (2026-12-26)

- Power menu: holding the power button shows Plasma's shut down / restart
  screen (`galaxy-companion-gts9p` -26, action `power-menu`, the default).
  Works (owner). Not shown above the lock screen.
- USB after a monitor (r23, the owner's plug test twice, once with the
  controller on `auto`, once on `on`): laptop: network up; monitor: picture;
  laptop again: only charging, `failed to start x810net: -19` when the monitor
  was removed. In the second run the stick after that failed too:
  `Host halt failed, -110`. So power saving is not the cause. Switching the
  controller off once (role `device`, `auto`, wait for `suspended`, `host`)
  brought the stick back. That -110 is the symptom patch 0090 describes, but
  our device tree lacked the `mode-switch` it needs. Patch 0137 adds it: NOT
  yet on the tablet.
- USB autosuspend stays off (`on`): idle it suspends and resumes without
  errors, but no saving was visible (4 x 8 s, too noisy to tell).
- USB stick (owner): XFS on the whole disk. The kernel package did not ship
  the module; now it ships xfs, btrfs and f2fs. The xfs module, loaded by hand
  on r23, mounted the stick read-only and read from it. btrfs and f2fs: loaded
  only, nothing mounted.
- `tools/twrp/merge-update-binary` and `tools/make-merge-zip.py` give Linux all
  of the storage (docs/REMOVE-ANDROID.md); 36 checks passed in a virtual
  machine. `RELEASE=1 tools/make-install-zip.sh` makes the image that stays.
  Neither has run for real yet.
- The backups in `device/` are archived and copied to the owner's NAS (owner).
- r24 on the tablet (patch 0137), the owner's plug test: stick mounted
  read-write by Plasma; laptop's network up; monitor: no picture, see below;
  laptop after the monitor: network up, no `-19` (fixed); stick after that:
  not detected, `can't setup: -110`. Traced: at the unplug the PHY was asked
  for USB mode while DisplayPort was still powered and never made the change.
  Patch 0138, not yet on the tablet.
- Monitor after a restart: no picture until the tablet has slept once AND the
  monitor is plugged in again. Upstream's workaround (patch 0048) holds the
  plug signal back; its replay after the sleep did not come, probably
  cancelled by KWin's own probe at the wake. Plugged in again: picture. Patch
  0139 drops the workaround, not yet on the tablet. Its reason was a reset in
  the first sleep after using the monitor: test that first.
- Same wake (Wi-Fi in "stay connected"): the link was down again, `failed to
  wakeup from wow: -110`, Wi-Fi gone until ath11k was rebound, about a minute.
  Second such failure by itself after 2026-12-25; "stay connected" is still
  not reliable.
- Sleep drain over a night (r24, tablet, 2026-12-26 04:04:38-13:28:23, one
  sleep, not charging): 71 % to 63 %, about 0.85 % per hour. 9.40 of 9.40 h
  in CXSD, the deepest state. Whole percent steps, so +-0.1 % per hour. Wi-Fi
  off in that sleep; connected again about 5 s after the wake.
  Same as with Wi-Fi left in its reset state (0.87 %/h, 2026-12-24): the
  Wi-Fi chip is NOT the unexplained drain. Cause still open.
- Monitor and sleep, r25, tablet, 2026-12-26: picture right after a restart
  (0140 works). Going to sleep with the picture on reset the tablet, once
  before and once after a first sleep, so upstream's "first sleep" was not the
  cause; the three hangs of 2026-12-23/24 look the same. No crash record. A
  sleep with the monitor attached but its output never started was fine
  (2026-12-26 03:51). Traced awake: 34 ms after the output stops the monitor
  reports in, and the port manager's kthread initialises PHY and AUX again for
  about 120 ms. In a sleep that falls into the power-down. Patch 0139 stops
  the link before; that this is the reset is NOT confirmed until r26 has slept
  with a monitor on.
- Monitor and sleep, r26, tablet, 2026-12-26: still a reset, so 0139 and the
  theory above were wrong. Narrowed down, monitor attached each time:
  - `pm_test` freezer, devices, platform with the picture on: fine.
  - Real sleep with the picture on, or with its output off: reset.
  - Real sleep, output never on since the restart: reset. Not the picture.
  - Picture on, deep CPU idle states blocked: fine, the picture came back.
    No interrupt but timer and IPI during that sleep.
  - `typec_displayport` unbound first, output never on: fine twice, 19.9 of
    20 s in CXSD. After a picture: woke, but CXSD was not reached (once).
  - Clocks, regulators, RPMh votes, dispcc registers: same in both cases.
  - USB controller unbound: no reset, but no CXSD either, so no evidence.
  So the reset comes in CX power collapse. Unbinding the alternate mode also
  takes the muxes, and with them the USB PHY, out of DP-only mode: patch 0142
  does that for sleep. r27: does NOT cure it, reset again (first try ended
  with -EBUSY, the second slept and reset).
  Further with r27:
  - The PMIC's power-on log (PMK8550 SDAM) shows a warm reset, no fault.
  - SBU switch opened, or sound card detached: reset.
  - PS5169 redriver set to its safe state: first sleep fine, second a reset.
    So the redriver has a part in it; the cause is still NOT known.
  - Alternate mode dropped before and entered again after each sleep: three of
    three cycles in CXSD.
  - `gts9p-monitor-sleep.service` does that. Two normal sleeps with monitor
    and sound: no reset, CXSD reached, the picture came back by itself.
  - A sound still playing when sleep starts keeps the tablet out of CXSD for
    that whole sleep (three of three; fine without PipeWire). Plasma plays one
    about 1-2 s after a monitor goes away. Fixed in r34, see below.
- Owner's plug test, r27 with `gts9p-monitor-sleep`, 2026-12-26 23:00: slept
  20 s with the monitor, picture back at once; monitor unplugged during an 8 s
  sleep, fine. Stick after the monitor mounted read-write (0138 works).
  Monitor after the laptop: picture.
  NOT working: the laptop right after the stick. It never enumerated the
  tablet (`device descriptor read/64, error -110`, then -71); the tablet's
  controller stayed in `default` with no network. Power contract was fine.
  Longer sleeps with a monitor are not tested.
- Read in other kernels for the reset (sources only, nothing tested yet):
  - Samsung's DisplayPort driver holds a wakeup source (`secdp_ws`) from
    monitor connect to disconnect: One UI does not enter system sleep with a
    monitor, so there is no fix of theirs to copy.
  - Qualcomm's drivers (LineageOS android_kernel_samsung_sm8550) switch
    `gcc_usb3_phy_gdsc` off once the PHY's supplies are off, and first move
    the USB pipe clock mux from the PHY to XO. We leave the GDSC on for
    retention (patch gcc-sm8550-usb-gdsc-retention) with the supplies off,
    and never move the mux. Both tested with a parameter in a test kernel
    (r28, 2026-12-26): GDSCs switched off, and also with the mux on XO, the
    tablet was reset in the first sleep each time. NOT the cause.
  - Qualcomm's own tree (CodeLinaro msm-5.15, kernel.lnx.5.15.r71-rel): its
    PHY driver is the same file. Its redriver driver (another chip) switches
    the chip off for system sleep, but not in four-lane DisplayPort mode.
- Sleep with a monitor, FIXED in the kernel (tablet, 2026-12-26/27, monitor in
  DisplayPort mode, `gts9p-monitor-sleep` off, sound on unless noted). Two
  faults:
  1. The PS5169 redriver stayed in DisplayPort mode through sleep: reset in
     every sleep at CX power collapse. Its driver had no sleep handling.
     Patch 0142 puts it in its safe state and programs it again at the resume.
  2. A monitor that goes to standby during a longer sleep sends plug events
     the DisplayPort driver must not act on while asleep. Patch 0139, written
     earlier against fault 1 and wrongly given up, does that.
  Seen:
  - r29 (0139, old 0142, redriver): 13 of 13 sleeps in CXSD, three boots, of
    them 60, 60 and 180 s. Picture back each time (owner watched the 8 s ones).
  - r30 (redriver only): 6 of 6 short sleeps and one of 60 s fine, but after
    each of three 60 s sleeps the monitor stayed dark, and one more 60 s sleep
    reset the tablet.
  - r31 (0139 and redriver, the series now): 8 of 8 in CXSD, of them 60, 60
    and 180 s, the monitor back after each.
    After a restart with the workaround's package removed: 4 of 4, one of 60 s.
  The old 0142 (USB PHY through USB3 mode before its last exit) is dropped:
  nothing showed a need for it. `gts9p-monitor-sleep` is removed again
  (gts9p-device 1.0.982-13). linux-gts9p 7.4.0-10 is built from r31; the
  image is rebuilt with both, 2026-12-27, and `rootfs/check-rootfs.sh` passes.
  Owner's test on r31 (2026-12-27): power-button sleep of 10 s with the
  monitor, picture back on both screens; monitor after the laptop: picture.
  NOT working, cause unknown: the laptop 4 s after the monitor was unplugged.
  It charged, the gadget was bound, the controller stayed "not attached" for
  the 13 s it was plugged in and the laptop logged nothing. The PHY and mux
  calls were the same as in a plug that worked four minutes later, after a
  second monitor. With the laptop left in: sleep, role to host, sleep, role
  to device, connected again within 2 s.
  NOT tested yet: a night with a monitor, USB devices after such a sleep, a
  monitor with a USB hub (two-lane mode), waking by a USB keyboard.
- Laptop right after a monitor, cause found (r31, 2026-12-27). Repeated with
  the laptop 2 s after the unplug: again charging only, "not attached". A
  trace shows the order: the monitor goes, the role returns to none and the
  device controller is started while the UTMI clock is still selected as its
  PIPE clock (DisplayPort-only mode); the laptop's plug then switches the
  clock back under the running controller and no bus reset is ever seen.
  Plugs that work have no clock change. Pulling the gadget off the bus and
  back by hand (`soft_connect`) made the laptop see the tablet within 2 s.
  Patch 0143 does that in the kernel after such a switch. In r32-r34 on the
  tablet; the plug test with it is NOT done.
  The Companion's "allow USB data" question appears after a computer
  connected: it is a result, not the cause.
- A sound at the start of a sleep, fixed (r34, 2026-12-27). Cause: the sound
  card had no system sleep handling at all, and the audio DSP keeps a
  stream's graph running from "prepare" until the stream is prepared again
  or closed, whatever the stream does. Seen on r32 without a fix: a silent
  stream playing: no CXSD, and none 8 s after it was closed either.
  A first fix that stopped the graphs only for streams that were playing
  (r33) reached CXSD in 3 of 3, then in 4 of 6: an underrun shortly before
  the sleep left the graph running.
  r34 (patches 0144, 0145) stops them when the card is suspended: 17 of 17
  sleeps in CXSD: 9 with a silent stream playing through PipeWire, 3 with
  PipeWire halted first, 1 with a stream in underrun (aplay halted), 2 while
  recording, 2 right after a stream was closed. The streams went on after
  each wake; the recording has all its seconds; no error in the log.
  NOT checked: that a sound is audible after a sleep (owner's ears),
  compressed streams, sound over DisplayPort.
- Log lines at every wake (r34): `qcom_mhi_qrtr ... -107` is gone (patch
  0146, no such line in 17 sleeps). zram's `modprobe crypto-zstd failed` at
  boot is gone (`CONFIG_CRYPTO_ZSTD=y`; the module was not shipped).
  Left as they are, both from mainline code and without effect here:
  "qcom-pcie: Timeout waiting for L2 entry" (the Wi-Fi chip is powered down
  and does not answer the link's turn-off message; the wait is 10 ms) and
  "dwc3-qcom: HS-PHY not in L2".
  linux-gts9p 7.4.0-11 is built from r34; the image is rebuilt with it,
  2026-12-27, and `rootfs/check-rootfs.sh` passes.
- Hardware list rechecked on the tablet (r40, 2026-12-27, read-only apart
  from the LED):
  - Light sensor: iio-sensor-proxy reports it, 194-195 lux at the desk.
    Nothing on the system set the brightness from it (now: see "Automatic
    brightness" below).
  - Flash LED (`white:flash`): takes a brightness and reads it back; whether
    it lit was not watched. Galaxy Companion has a flashlight action.
  - Hardware video decode: NOT there on r40. The Iris node is `disabled`
    in its device tree, no video codec device exists, `vainfo` fails (now:
    see "Hardware video decode" below).
  - Gyroscope: not an iio device and not in iio-sensor-proxy (accelerometer
    and light only); `ssccli` is installed, the Companion's rows not looked
    at again.
  - microSD: the controller is up with its card-detect line (`mmc1`); no
    card was in. NOT tested with a card.
  - Keyboard cover: its controller is ready (`STM32 pogo controller ready
    (connected=0)`); no cover was on. NOT tested with a cover.
  - Charging: 5 V 3 A contract from the laptop. The port lists PPS; NOT
    tested with a PPS charger.
  - GPS: `gts9p-gnssd` waits on its socket, not started; no new test.
  - cdsp is offline (nothing uses it).
- linux-gts9p 7.4.0-12 is built from r40 (0147-0149 added); the image is
  rebuilt with it, 2026-12-27, and `rootfs/check-rootfs.sh` passes. r40 is
  the kernel on the tablet.
- Wi-Fi "stay connected": link loss and missing deep sleep fixed (0148,
  0149; test kernels r35-r40, 2026-12-27, laptop on USB the whole time):
  - r35 (the series before): the first connected sleep after a restart lost
    the link, 2 of 2 restarts (`link back from the ADSP, link DOWN`, `failed
    to wakeup from wow: -110`); once the link could not be trained again and
    Wi-Fi was gone until a restart.
  - Cause 1, from a comparison with Samsung's pci-msm (read): at the
    hand-over we gate the pipe clock, and mainline then parks the clock's
    mux on the reference clock, under a link that is up and already the
    ADSP's. pci-msm leaves the mux alone. With the mux held (r36-r40) the
    link was up after 41 of 41 connected sleeps, 10 of them the first
    after a restart; with the hold switched off in the same boot (r37) the next
    sleep lost the link.
  - Cause 2: a connected sleep reached no CXSD and no AOSD at all for as
    long as the PCIe controller was the one set up at boot, 14 of 14; after
    one ordinary sleep, which resets the controller, 15 of 16. A dump of the
    controller's registers in both states (r38) showed the difference: the
    L1 substate timeout event is masked after boot (the driver writes link
    down and MSI only) and unmasked after the reset. pci-msm unmasks it. On
    one boot (r39, by a switch): as before, 0 CXSD in 61 s; pending events
    cleared, 0; event unmasked, 3. One of two 5 min sleeps that followed
    with the switch left on reached none: r39 did not clear a pending event
    first, r40 does.
  - r40 (0148 + 0149, no test code): 15 of 15 connected sleeps of 1 to 5 min
    over 3 restarts with the link up and 98 to 99.5 % of the sleep in CXSD
    and in AOSD (5 min: 299.5 s), the first after each restart included; an
    ordinary sleep in between is fine; a wake by an incoming TCP connection
    works (`WOW_REASON_PATTERN_MATCH_FOUND`, the laptop's SSH).
  - cnss2 also forbids the ADSP to power collapse while Wi-Fi runs (command
    0xc0000007). Tried in r36/r37, no effect seen, not in the series. Sent a
    second time it stops the ADSP's firmware (`pciedrv_core.c:1656: DRVSS PC
    Already disabled`); the ADSP restarts and the sound card did not come
    back until a restart (it does from r46 on, see below).
  - NOT measured: what a connected sleep draws (the laptop was charging the
    tablet). The SoC leaves AOSD about 6 times a second in it. NOT tested:
    a whole night, roaming, a lost access point.
- Seen on the way, not followed up:
  - Two ordinary sleeps started straight after reading debugfs (regulator
    summary, GPIO, GCC registers) reached no CXSD; with 16 s in between
    they did.
- Hardware video decode (0150; r41-r43, 2026-12-27, on the tablet):
  - Kernel: the Iris node is enabled with Samsung's firmware name, and the
    driver, V4L2 mem2mem and the video clock controller are built in (the
    kernel build ships only the modules it lists). The device tree is in
    `vendor_boot`.
  - Firmware: `vpu30_4v.mbn` of the tablet's own vendor partition, 2.3 MB,
    to `/usr/lib/firmware/qcom/vpu/`. gts9p-device 1.0.982-15 adds it to the
    first-boot firmware provisioning; an installation that is already
    provisioned gets it with `gts9p-arch-firstboot --retry`. It is in no
    package and not in this repository. On the test tablet it was copied by
    hand through the provisioner's read-only mount of the vendor partition;
    the patched provisioner itself has NOT run on the tablet. Whether
    linux-firmware's `vpu30_p4.mbn` would load was not tried.
  - Seen: video devices `qcom-iris-decoder` and `qcom-iris-encoder`; the
    decoder lists H.264, HEVC, VP9 and AV1 in, NV12 and P010 out. ffmpeg's
    `h264_v4l2m2m` gives the same first 30 frames as the software decoder
    (md5). Decoding at playback speed without a display: 1080p60 H.264
    keeps 0.7 % of all cores busy, 15 % in software; 2160p60 HEVC 0.8 %,
    21 % in software. 10-bit HEVC is decoded in hardware, MPEG-4 falls back
    to software. GStreamer's decodebin takes `v4l2h264dec` by itself.
  - Played full screen with mpv (`--hwdec=v4l2m2m-copy`): 1080p60 H.264 and
    2160p60 HEVC at 60 fps with 1 to 4 frames dropped by the output of 1200
    and 600 (software: 0 to 1); the whole system 9.5 % busy for 2160p60
    against 29 % in software, 8.9 % against 11.6 % for 1080p60. Nobody was
    asked to watch the picture.
  - The decoder suspends itself 4 s after use; sleeps after decoding reach
    CXSD (29.7 of 32 s, r41; 29.2 of 31 s, r43). No kernel messages.
  - Players: mpv's automatic choice does not try this decoder. The image
    gets Haruna (with mpv) and system defaults that name it
    (`/etc/xdg/haruna/haruna.conf`, `/etc/mpv/mpv.conf`). On the test
    tablet (both installed with pacman, the two files tried from a
    temporary directory): Haruna opens the decoder with the default and
    does not without.
  - Other codecs and programs (2026-12-28, on the tablet, r46, over SSH
    with test clips of 1080p30, the screen not watched):
    - VP9: GStreamer's `v4l2vp9dec` decodes it and decodebin takes it by
      itself. ffmpeg's `vp9_v4l2m2m` gives all 300 frames, each the same
      picture as the software decoder (md5), and prints "capture: driver
      decode error" five times on the way; mpv with the image's default
      uses the hardware for VP9 with the same message.
    - AV1: GStreamer's `v4l2av1dec` decodes it, decodebin takes it. ffmpeg
      has no V4L2 decoder for AV1, so mpv and Haruna decode AV1 in
      software.
    - The encoder: 5 s of 1080p30 to H.264 gives 150 frames with ffmpeg's
      `h264_v4l2m2m` and with GStreamer's `v4l2h264enc`. The pictures were
      not compared with the input.
    - Firefox 162 decodes in software, whatever the codec (1080p60 H.264,
      VP9, AV1, 2160p60 HEVC: no video device open in any of its
      processes). Its probe accepts the decoder and for H.264 and HEVC it
      starts ffmpeg's V4L2 decoder, takes one frame and falls back; for VP9
      and AV1 its own bundled decoder library has no V4L2 codec. The reason
      for the fallback is NOT proven (a guess: Arch's ffmpeg hands out
      plain frames where Firefox wants DRM-PRIME ones).
    - Qt Multimedia (ffmpeg backend, a `qml6` test player, 3 clips): tries
      Vulkan video, fails, decodes in software; the decoder is never
      opened. Its GStreamer backend is not installed and was not tried.
  - NOT tested: power drawn, a browser or Qt program with another backend,
    whether anything looks wrong on the screen.
- Automatic brightness (gts9p-device 1.0.982-15, Companion 0.3.1;
  2026-12-27, on the tablet, values read over SSH, the screen not watched):
  - (Wrong, see the correction of 2026-12-28: KWin 6.8 has automatic
    brightness.) `gts9p-auto-brightness` is a service of the
    session: light level from iio-sensor-proxy, brightness through
    PowerDevil's `org.kde.ScreenBrightness`, without the on-screen display.
    A fixed curve (18 % at 200 lux, where the owner had it); a brightness
    the user sets becomes the level for that light and moves the curve
    with it (kept in `~/.local/state`). Small differences are left alone,
    brighter after 1 s, darker after 3 s and slowly. On by default; the
    switch is on the Companion's System page, or `gts9p-auto-brightness
    on|off`.
  - Seen: holds 1800 of 10000 at 165 lux; a change made as the user (4000)
    stays and is stored; a too bright value comes down to about 1800 in
    4 s, a too dark one is up within 2 s; switched off it leaves the
    brightness alone, switched on it corrects again. Starts with the
    session after a boot (r42, r43).
  - PowerDevil's dimming of an idle screen multiplies the backlight (369
    to 111 raw) without changing the brightness value or announcing
    anything, and keeps the factor for values set meanwhile: the two do
    not meet.
  - The sensor reads 147 to 176 lux at the desk while the screen goes from
    3 % to 60 %: no feedback from the screen's own light seen.
  - Sleep: with the sensor claimed, a 31 s sleep left CXSD 20 times and
    AOSD 585 times (without: once each), the sensor DSP kept sampling. The
    service now gives the sensor back before a sleep (a delay lock of
    logind) and takes it again after the wake: once each, 29.3 of 31 s in
    CXSD, and the first level after the wake is applied at once (6000 to
    1688 within 3 s of the wake).
  - NOT seen: the switch in the Companion's window (its tests pass on the
    laptop), the dark, daylight outdoors (the curve away from 200 lux is
    an estimate), and all of it by eye.
- Sound after an ADSP restart: works (r46, 2026-12-27; the restart by
  `stop`/`start` of the remoteproc, the path a crash of the DSP takes too).
  Before, the sound card was gone until a reboot. Patches 0151-0157, found
  one after the other:
  - r40: `CMD timeout for [100100c]`, `Audio Start: Buffer Allocation
    failed rc = -110`, no card. A GPR service got its callback after its
    driver's probe, and q6apm's probe is where the card is bound again: the
    DSP's answer was dropped (0151). The 5 s at every boot that patch 0096
    removed the state query for were the same dropped answer.
  - r41: the DSP answers, with an error (`Error (1) Processing 0x0100100c`,
    `rc = -22`): its framework takes no commands for about 230 ms after the
    service appears. The probe now asks until it says ready (0152; at boot
    the first query is answered).
  - r42: the card came back and the tablet RESET, twice. A live trace
    showed why: the LPASS VA macro and the LPI pinctrl held clocks of the
    DSP's clock service whose registration went with the restart, every
    enable failed with -6, `pm_clk_resume` only logs that, and the macro
    wrote its registers without a clock. The clocks now outlive the restart
    and are requested again (0153).
  - r44: card back, playback runs, no reset; the microphones recorded
    silence: the restart resets the LPI pins to inputs and nothing wrote
    them again (0154).
  - r45: the microphones record, each recording starting with half a second
    of DC at full scale: the high-pass filter of the decimators was at its
    reset value, the driver asks for its cut-off only once (0155). Also gone
    after the card was bound again: the 378 firmware controls of the four
    amplifiers (0156) and the two jack controls (0157).
  - r46, 3 restarts in a row: one card each time, 543 controls as at boot,
    a playback stream RUNNING, a recording with no step (first half second:
    peak 629 to 2315 of 32767, mean 0 to 2; at boot 1413), the LPI pins read as
    before, the Companion's reading of the speaker protection says applied
    on all four amplifiers, `DSP ready after 228 ms`. After them 2 sleeps
    with 29.9 of 32 s and 28.7 of 31 s in CXSD, sound and microphones as
    before after the wake.
  - Sensors: the sensor domain's daemon ends with the DSP and
    iio-sensor-proxy dumps core; nothing started them again. gts9p-device
    1.0.982-16 runs upstream's recovery when the DSP's FastRPC device
    appears again (a udev rule and `gts9p-sensors-dsp-restart.service`; at
    most 3 times in 15 minutes, skipped at boot): the light level was back
    20 s after the restart (timed once) and there 35 s after it in 4 of 4;
    at a boot the unit was skipped (looked at once).
  - NOT seen: the sound by a person (the tablet's output is muted at 4 %,
    left as it was, so a tone test recorded nothing), a real crash of the
    DSP, a restart while something plays or records, Bluetooth and
    DisplayPort sound after a restart. Left in the log at every restart:
    the `control ... is already present` lines of a boot, the core dump of
    iio-sensor-proxy.
- Failed suspend `dwc3_qcom_pm_suspend returns -11` (once, boot of
  2026-12-27 02:51): the only failing return on that path is the time-out
  of the controller's halt in `dwc3_gadget_run_stop`, the PM core then
  aborts the sleep. In the journal the USB power contract dropped 0.7 s
  after a wake and came back 7.6 s later, the sleep started 0.7 s after
  that. NOT reproduced: 0 of 16 on r40 with the laptop attached (6 sleeps
  0.3 to 2 s after the contract, 10 sleeps 0.3 to 2.5 s after a wake). No
  change made.
- Sleeps with no CX power-down at all: fixed in the reader's driver
  (gts9p-fingerprint 1.94.100.935-7, patch 0006), seen on the tablet,
  2026-12-27, r46, charger attached, 30 s sleeps by RTC alarm:
  - Before (-6): 5 of 14 sleeps that began 80 s or more after the previous
    wake entered neither CXSD nor AOSD nor the DDR's low power state
    (0.0 s), while the application processor (29.2 s) and the ADSP (30.7 s)
    slept as in the good ones. 9 of 9 sleeps that began within 45 s of a
    wake or of the boot were good (28.7 to 29.9 s in CXSD, 119.4 of 120 s).
  - On the lock screen the display goes off 67 s after a wake. From then on
    the fingerprint service failed every 3 s (`cannot write
    .../fod_mode: Broken pipe`), was asked again, power-cycled the reader's
    rail (`vreg_l2b_3p3`) and armed the reader again. A request that arrived
    between logind's sleep signal and the freeze armed the reader while the
    kernel suspended: in the traced bad sleep fprintd cycled the rail 240 ms
    before the suspend began and logged `EL721 verify armed` 20 ms after
    `PM: suspend entry`; the 4 traced good sleeps have nothing from fprintd.
  - The RPMh sleep set of the application processor is the same in good
    and bad sleeps (trace of `rpmh_send_msg`), as are clocks, regulators,
    power domains and interconnects 10 s before. So the vote that holds CX
    is not Linux's; the trusted side waiting for the reader is the guess,
    not shown.
  - -7: an identify that starts with the display off, or between logind's
    sleep signal and the wake, waits without powering or arming the reader
    (`EL721 verify waits for the display`); no command of the trusted app
    is added or sent differently. 20 of 20 sleeps reached CXSD: 10 that
    began 90 s after a wake (28.9 to 29.9 s of 31 s) and 10 with gaps of 70
    to 180 s (29.0 to 29.5 s of 30 to 32 s). A sleep of 1 h 55 min in
    between (not started by the test) spent 6914 of 6915 s in CXSD and
    AOSD. In the first 20 minutes the service logged the wait 10 times and
    `Broken pipe` once (an armed identify whose display went off), no loop.
    Unlock by finger on the lock screen: works (owner).
  - NOT seen with -7: enrolment, sudo by finger, a sleep started by the
    power button while the reader is armed (that path was already good
    before), battery drain.
  - Found on the way: with -6 and -7, every time the service closes the
    reader one file descriptor of `/dev/tee0` stays open (37 after 2 h of
    tests, the limit is 1024). The service of -6 died of it after 80
    minutes of the 3 s loop (`Creating pipes for GWakeup: Too many open
    files`, core dump). Cause, from a trace of `qcomtee_supp_recv` and the
    library's source: the last reference to the TrustZone connection is
    dropped by the driver's own callback thread, whose release routine
    cancels and joins itself and so ends before the descriptor is closed.
    Fixed in -8 (patch 0007: in its own thread the routine marks the
    worker to return and detaches it). Seen with -8: after 5 closes and
    opens over 5 sleeps the service has 15 descriptors as at its start,
    1 of `/dev/tee0` (the open reader), 7 threads; the 5 sleeps reached
    CXSD (29.0 to 29.4 s of 30 to 31 s); the service of -7 stopped without
    a core dump. 3 more sleeps that began 90 s after a wake, display off:
    all in CXSD (29.0 to 29.4 s), descriptors and threads unchanged.
    Unlock by finger on the lock screen with -8: works (owner, 2026-12-28).
    NOT seen with -8: enrolment, sudo by finger, the service after days of
    use.
  - Not known: since when. Every earlier series slept within seconds of a
    wake. The counter also shows 2 CXSD entries instead of 1 for sleeps
    that begin 8 to 12 s after a wake (the sensor recovery is still
    running then); the time in CXSD is the same.
- **Kernel r47** (2026-12-28; series r46 and 0158-0160, `SPMI_TEMP_ALARM`,
  `GUNYAH_WATCHDOG` and `SECURITY_LANDLOCK` built in; on the tablet over SSH,
  the screen not watched, the charger attached):
  - The rare boot that stalls for 10 s: found in the journal of the boot of
    2026-12-27 14:02. During the S Pen digitiser's first query its I2C
    controller timed out 8 times, 1.3 s each, and everything probed after
    it waited (display, GPU, storage). The probe then failed, which
    switched the digitiser's supply off, and the retry answered at once: the
    power loss freed the bus. 0158 does that on the first timeout (supply
    off 100 ms, on 200 ms, Samsung's own reset times) instead of asking 9
    more times. Seen with a test kernel that pretends one timeout (r47t):
    "the bus hangs, cycling AVDD", the pen device there 0.34 s later, the
    panel taken over from the bootloader as before (the supply is shared
    with the panel, which holds it too). A real hang was NOT seen again.
  - Temperature alarms of the two power chips: both have their driver, the
    zones `pm8550-thermal` and `pm8550vs-d-thermal` read 37 C, trip points
    95 and 115 C. No alarm was provoked.
  - Landlock: "landlock: Up and running", listed in the LSMs. pacman
    downloads and verifies a package with its whole sandbox
    (`DisableSandboxFilesystem` removed from the tablet's pacman.conf and
    from the image).
  - Watchdog: the hypervisor takes Gunyah's watchdog calls, but answers
    the UID query with another UUID than the one mainline's SCM driver
    waits for, so no device was registered. 0160 lets the mainline driver
    bind to a node of the device tree instead. Seen:
    - Opened and not fed, with one core kept busy: the counter runs and the
      tablet resets itself after 32 s, then boots into Linux by itself
      (twice: one busy core, and all cores kept out of idle).
    - Opened and not fed on an idle tablet: no reset in 90 s. The status
      call shows "time since the last feed" back near 0 at every look: the
      hypervisor starts the count again when all cores are idle. So a hang
      in which every core idles is not caught, a hang with a running core
      is.
    - Started, fed, stopped (the status call shows off afterwards). The
      "watchdog did not stop!" in the log at a shutdown is systemd handing
      it to its shutdown program running.
    - gts9p-device 1.0.982-17 sets `RuntimeWatchdogSec=30s` and
      `RebootWatchdogSec=30s` (32 s is the hypervisor's longest time):
      systemd takes the device 2.3 s into the boot; 3 timed sleeps with it
      (30, 30, 120 s) reach CXSD (119 of 120 s) and none fails; with a
      test kernel also a 300 s sleep. A restart with it running comes up.
    - NOT seen: a real hang ended by it; a kernel panic with it running.
  - Charge voltage (0159): the battery has `constant_charge_voltage` (4.20 V
    to the rating, in 10 mV steps, kept by the driver) and
    `constant_charge_voltage_max` (4.40 V); the direct charger stops at the
    same voltage. Seen: reads 4.38 V after a boot, which is what the
    bootloader leaves in the charger; the driver never wrote it, so the
    tablet has been charged to 4.38 V, not to Samsung's 4.40 V, all along
    (the full battery reads 4.372 to 4.379 V). 4.41, 4.19 and 5.00 V are
    refused, 4.375 V becomes 4.37 V, 4.38 V was put back. NOT seen: a
    charge that ends at a lowered voltage, the direct charger with it.
  - Sleeps on r47: 3 of 3 timed sleeps reach CXSD, no failed unit after
    the boots, no new kernel errors against r46.
- Battery age (gts9p-battery-health 0.2.0-3, 2026-12-28, on the tablet):
  `gts9p-battery-age.service` counts discharged capacity in cycles as
  Samsung's kernel does and lowers the charge voltage by Samsung's table
  (from 300 cycles 4.38 V, 400 4.36, 700 4.34, 1000 4.29). A count can be
  lost (Android's was reset once on this tablet, and nothing in the battery
  or the gauge keeps one), so a capacity measured by
  `gts9p-battery-measure` counts as well, as the cycles Samsung's table of
  health classes equates with it (900 cycles or 75 %, 1200 or 65 %, 1500
  or 55 %; the line between the points is our reading), taken at the upper
  end of its uncertainty, and the older of the two decides.
  `tools/make-install-zip.sh` puts `device/battery/age.json` and
  `results.json` into a new image, if the owner copied them there from
  `/var/lib/gts9p-battery/`. Seen: the first start reads Android's count
  from `sec_efs` (read-only, through the unit's sandbox): 60.89 cycles;
  for that age nothing is written and the charger stays at 4.38 V. 17 unit
  tests pass in the package build. NOT seen: a counted discharge, a step
  taken, the carry-over into a new installation.
- Automatic brightness: no defect known. On 2026-12-28 the owner was told
  that it and PowerDevil's dimming "do not agree"; that was a misreading of
  the note above ("the two do not meet" means they do not interfere).
  In the dark (the same night, the screen locked and off): the sensor
  reads 0 lux and the service holds 150 of 10000 (1.5 %). The backlight
  itself was not seen following, with the screen off.
- Hardware video decode in Firefox, Qt programs and mpv (`packages/ffmpeg`,
  ffmpeg 2:9.1-4.1; 2026-12-28, on the tablet, r47, over SSH with test
  clips, pictures judged from screenshots, nobody watched the screen):
  - All three reach the decoder through ffmpeg's V4L2 decoders, and Arch's
    ffmpeg could not serve them: Firefox only takes frames as DRM PRIME
    (dma-bufs), which it did not give out; Qt Multimedia only picks a
    hardware decoder that names its pixel formats and whose kind of device
    can be opened without a name; there was no AV1 decoder; frames had no
    timestamps of their packets; a seek or a second sequence in a stream
    ended the output, and with some streams the tablet reset (twice on
    2026-12-28, about 02:43 and 02:51, with the stock library and an early
    state of the patches). `packages/ffmpeg` is Arch Linux ARM's PKGBUILD
    with seven patches (six for `libavcodec/v4l2_*`, one line in
    `libavutil/hwcontext_drm.c`); its header says what each does. The file
    list and the package's metadata equal the stock package's.
  - Decoder against software, with the installed package (frame hashes, 120
    to 150 frames each): H.264 1080p60 and 1080p30, HEVC 2160p60 and 1080p,
    HEVC Main 10 (P010), VP9, AV1: the same pictures; frames as mapped
    memory and as DRM PRIME: the same, every frame with its timestamp and
    duration. A seek back to the start, playing to the end and again, a
    second sequence of the same size (High, Baseline, High), a change of
    resolution (1080p, 720p, 1080p): all frames, the same as software.
    Frames that a program keeps over a change of resolution, a seek and the
    end of the decoder stay intact, and no descriptor is left. No kernel
    message from the decoder in these runs.
  - Firefox 162, new profile, no setting changed: H.264 (1080p60, 1080p30
    with sound) and HEVC (2160p60, 1080p Main 10) are decoded in hardware
    ("V4L2 FFmpeg init successful", the decoder's device open in one of
    its processes); a seek, a loop and the right picture after each were
    seen. Its decoder process uses 1 % of one core where software takes
    40 % (1080p60 H.264) and 157 % (2160p60 HEVC); all of Firefox 23 %
    against 70 to 90 %, and 27 % against 213 %. Frames dropped in 12 s of
    1080p60: 23 of 735, 19 of them in the first 4 s (software: 41 of 850).
    **VP9 and AV1 stay in software**: Firefox decodes them with its own
    bundled library, which comes before the system's ffmpeg and has no V4L2
    decoder. No setting changes that order. A site that also offers H.264
    serves it if VP9 and AV1 are switched off in Firefox
    (`media.mediasource.vp9.enabled`, `media.av1.enabled`; YouTube then
    stops at 1080p): not set. The owner's decision (2026-12-28): Firefox
    stays as it is, with software decoding as its fallback.
  - Qt Multimedia (6.12, its default ffmpeg backend, a `qml6` test player,
    nothing set): picks `h264_`, `hevc_`, `vp9_` and `av1_v4l2m2m` by
    itself. All six clips play and seek with the right picture, 0 to 13 %
    of one core (stock, software, 1080p30: 25 %); the stream that changes
    its resolution plays through, also with a seek over the change. Its
    GStreamer backend was tried and is NOT used: with it a seek stalls for
    2160p HEVC, VP9 and AV1 (it stops and restarts the decoder's queues,
    which the Iris driver does not survive for these), and 10-bit video is
    green.
  - mpv and Haruna (the image's `mpv.conf` and `haruna.conf`, tried from a
    temporary directory): mpv takes the hardware for H.264, HEVC 8 and 10
    bit, VP9 and now AV1; Haruna was seen with AV1 and 2160p60 HEVC. A change of resolution in the stream no longer stops the
    player for good: the stock decoder waited for every old frame while the
    player kept the one it showed. mpv shows the test pattern's yellow and
    cyan darker than Firefox and Qt do, in software just the same: mpv's
    rendering, not examined.
  - Open on r47, in the kernel's Iris driver, not in ffmpeg: stopping and
    restarting both queues (what GStreamer does for a seek) does not resume
    for VP9, AV1 and 2160p HEVC ("session error ... invalid operation for
    current state"); and the two resets above, whose step is NOT found
    (the tests then ran changes of resolution and restarts of the queues).
    The patched ffmpeg does neither the restart nor stock's abrupt new
    start, and no reset came after it (2 h of tests); a program with its
    own V4L2 code can still meet both. The restart is fixed in r51, see
    the next entry; the resets' step is still not found.
  - Limits: a system update replaces the package as soon as Arch Linux ARM
    ships a newer ffmpeg (as with `networkmanager`); Firefox, Qt and mpv
    then decode in software again until `packages/ffmpeg` is rebuilt on the
    new version. NOT tested: a real web site, DRM-protected video, sound
    by ear, power drawn, a KDE program other than Haruna, long playback,
    sleep while a video plays.
  - On the test tablet beyond the image: the build tools and headers that
    ffmpeg's build needs, `qt6-multimedia-gstreamer` and `gst-libav`
    (installed with pacman for these tests), test clips and a build tree
    in `/var/tmp`. Stock `ffmpeg 2:9.1-4` is in pacman's cache.
  - The image is rebuilt with ffmpeg 2:9.1-4.1 the same day and
    `rootfs/check-rootfs.sh` passes (it now also checks that ffmpeg is the
    patched build with the AV1 decoder). On the tablet: the package
    installed with pacman; no partition written.
- The video decoder's driver (Iris): kernel r51 (r47 with patches 0161-0195
  of `packages/linux-gts9p`) and ffmpeg 2:9.1-4.2 (2026-12-28, on the
  tablet, over SSH with test clips; frames compared by hash with software
  decoding, Firefox's picture judged from screenshots, nobody watched the
  screen):
  - Found with two diagnostic kernels (r49t, r50t: r47 with a part and then
    all of the patches, and one more that logs every message to and from
    the firmware; that one is not in the series) and with a VP9 clip made
    for this, which changes its size four times without a key frame.
  - Four faults and their fixes:
    1. Stopping and restarting both queues (GStreamer's seek) did not
       resume for VP9, AV1 and 2160p HEVC. 0161 (mainline) and 0162-0164
       (linux-media list, "Fix issues exposed during decoder seek" v4).
    2. After a change of size inside a stream the driver gave out a second
       "last" buffer with an end-of-stream event when the capture queue
       started again (in the log: 19 of 20 queued buffers reached the
       firmware). ffmpeg took that for the end: 46, 91 or 136 of the VP9
       clip's 225 frames, 40 to 81 of 120 of two H.264 streams. 0169-0194
       (list, "fix decoder firmware crashes and stalls" v2, 26 patches,
       taken whole, with the mainline commits 0165-0168 it builds on).
    3. ffmpeg's wrapper, Arch's and ours alike, with any kernel: it asked
       for a new packet while it still held one, and at the end of the
       stream. ffmpeg (the program) then stopped with a failed assertion
       and a core dump and lost the last 18 to 21 frames: 7 of 8 runs with
       VP9, 3 of 8 with 10-bit HEVC. `packages/ffmpeg` 0107.
    4. GStreamer, a seek while a change of size is pending: the capture
       queue's restart gave the firmware the decoder's internal input
       buffers although the bitstream queue was stopped, its own start gave
       them again, and the firmware ended the session ("session error ...
       fatal error", "Could not read from resource"): the H.264 stream that
       changes its size, at the sixth of 30 seeks in both runs. 0195, ours.
  - Seen on r51 with the installed ffmpeg 2:9.1-4.2:
    - ffmpeg, hardware against software, every frame: the same for 11
      clips (H.264 1080p30 180 frames and 1080p60 1200, HEVC 1080p 120,
      2160p60 600 and Main 10 120, VP9 300, AV1 300, H.264 with changes of
      size 270 and 120 and with a new SPS 120, the VP9 size clip 225). Six
      runs of each of eight of them: the full count every time.
    - Frames as DRM PRIME (what Firefox takes), plain and with a seek back
      at frame 60: every frame, seven clips.
    - GStreamer (its V4L2 decoders, a small test program): three seeks in
      each of seven clips pass. 30 seeks in a row pass for H.264 1080p60,
      HEVC 1080p, 2160p60 and Main 10, VP9, AV1 and the H.264 stream that
      changes its size. Both streams that change their size, played
      straight: the same frames as software.
    - 105 decoders killed 50 to 700 ms after their start (Arch's library
      and ours, seven clips) and six pairs running at once: no reset, no
      kernel message, and complete decoding afterwards.
    - Firefox 162: H.264 1080p60 and HEVC 2160p60 with a seek, Main 10
      looping three times, H.264 with sound and a seek: in hardware ("V4L2
      FFmpeg init successful"), the right picture, no error. Qt Multimedia
      (the `qml6` test player): the VP9 size clip plain and with a seek
      over its changes, the H.264 size stream, VP9, AV1 and 2160p60 HEVC
      with a seek, Main 10: all play to their end. mpv: AV1, Main 10,
      2160p60, VP9 and H.264 with sound in hardware; the three streams
      that change their size are followed (1080p, 720p, 360p).
    - No message from the decoder in the kernel log in any of these runs.
  - Open:
    - GStreamer with the VP9 clip that changes its size without key
      frames: a seek right after a change fails in every run ("Failed to
      allocate required memory": the driver names the new format while
      the buffers it hands out have the old size, 368640 against 3133440
      bytes). No kernel message. NOT fixed. ffmpeg, Qt and mpv play and
      seek this clip.
    - GStreamer, AV1: the first frame is missing (299 of 300, 3 of 3
      runs); the firmware answers the first input buffer with "data
      corrupt" (r50t's log). Through ffmpeg all 300 arrive.
    - GStreamer, 2160p60 HEVC with open GOPs: after a seek the pictures
      are one frame off against their timestamps in 13 of 48 seeks (r50t;
      8 of 48 on r49t). Not examined.
    - Arch's own ffmpeg library still waits for good at a change of size
      (its wait for the old frames, three clips) and has neither AV1 nor
      10 bit. It no longer upsets the driver: no reset, no kernel message.
    - The two resets of the night came back on none of r49t, r50t, r48 and
      r51. The series holds fixes that could explain them (reference
      frames are kept until the firmware no longer reads them; the
      interrupt thread leaves the registers alone after power-off), but
      that they were the cause is NOT shown.
    - Both list series are not merged (v4 and v2): to be replaced by what
      reaches mainline. 0195 is written on top of them.
    - NOT tested: a real web site, long playback, sleep while a video
      plays, the encoder, sound by ear.
  - Writes on 2026-12-28 for this (the standing permission for the test
    system): `boot` for r49t, r50t, r48 (the series without 0195), r50t
    again and r51. `init_boot`, `vendor_boot` and `dtbo` are r47's.
  - On the test tablet beyond the image, as before, and: Arch's ffmpeg
    unpacked in `/var/tmp`, the test program and more clips there, 25 core
    dumps of ffmpeg from the tests before 0107.
- Scrolling by finger stutters (owner, 2026-12-28: Firefox, System Settings
  and other programs, with the finger down and while the list glides on;
  smoother on earlier builds). The cause is NOT found. Measured on the
  tablet the same day (r51, then r52; KWin 6.8.4, Mesa 26.3.3, Firefox
  162.0.2; flips counted from `drm_vblank_event_delivered` in an own
  tracefs instance, touch reports read from the touchscreen's event
  device):
  - Not the cause, each seen: rendering is on the GPU; the GPU is at most
    41 % busy at 295-401 MHz in a scripted Firefox scroll and no CPU is
    full; a moving bar in QML is on time (1075 of 1078 frames; owner:
    steady); a list scrolling by itself and one flicked through a virtual
    touchscreen (uinput) miss at most 0.8 % of the refreshes in every
    setting. Only the real touchscreen shows it.
  - The touchscreen reports at the panel's 120 Hz, within about 2 ms of the
    moment the display takes a new frame. Passing its reports on 3 or
    5.5 ms later (grab and a virtual device) did not change the count of
    missed refreshes; whether the positions per frame are uneven was not
    measured.
  - Share of refreshes without a new frame while the owner flicks in System
    Settings, 15-20 s per setting: 0.7 to 7.3 % overall, 1.6 to 24 % with
    the finger down. The same setting measured twice differs as much
    (5.0 and 10.7 % with the finger down) as any two settings do: this
    count does NOT rank the settings. What was changed between phases:
    `msm.dpu_idle_release` on and off, its new delay 0 and 60 ms, the GPU
    free, with a higher minimum and fixed at 295, 348, 475 and 680 MHz,
    and a CPU minimum of 1132800 kHz with a GPU minimum of 475 MHz while a
    finger is down. Read from the first three captures, "the idle release
    costs frames" and then "the GPU's speed changes cost frames" were both
    told to the owner and both taken back.
  - Owner's judgement, not blind: Firefox is much better and good enough with
    the GPU fixed at 680 MHz; they cannot tell the
    phases apart in System Settings, which is sluggish in any setting.
    The GPU is NOT left fixed (owner: bad for the battery). A blind
    comparison in Firefox of the free GPU, the fixed one and a boost only
    while a finger is down was prepared and not run.
  - Samsung's kernel for reference (their source, not run here): the
    display's idle power collapse waits `max(4 frames, 58 ms)`; an input
    booster in the device tree holds the CPU minimum at 1132800 kHz for
    200 ms from a touch and at 998400 kHz for 300 ms more. Their GPU
    driver is not in the source archive. As far as known mainline has no
    such boost in the kernel (not looked up again).
  - Patch 0196 (kernel r52, on the tablet): with `msm.dpu_idle_release` the
    display clock, its power corner and the bus votes are released when the
    picture has been still for `msm.dpu_idle_release_ms` (60 by default;
    0 is the behaviour before). Seen on the tablet with `clk_set_rate`
    traced: 285 frames in a row with the clock at 514 MHz throughout, down
    to 200 MHz 71-75 ms after the last frame and up again within 1 ms
    before the next one (3 releases in 10 s instead of one per frame). An
    effect on the stutter is NOT shown (see the count above), nor is the
    power either way saves measured.
  - Seen in one capture and not again: a power supply change event from
    `sm5714-battery` about once a second, each running the capacity
    script of `gts9p-device` and upowerd (about 30 ms of CPU). 10 s of
    `udevadm monitor` later showed none.
  - Writes: `boot` for r52 (the standing permission for the test system);
    `init_boot`, `vendor_boot` and `dtbo` are unchanged. Changed at run
    time for the tests and set back: the GPU's and the CPUs' frequency
    limits, `msm.dpu_idle_release`, its delay, a grab of the touchscreen.
    Test files of these runs are in the tablet's `/var/tmp`.
- linux-gts9p 7.4.0-17 is built from r52 (the same images as on the
  tablet); the image is rebuilt with it, 2026-12-28, and
  `rootfs/check-rootfs.sh` passes.
- linux-gts9p 7.4.0-16 is built from r51 (the same images as on the
  tablet) and ffmpeg is 2:9.1-4.2; the image is rebuilt with them,
  2026-12-28, and `rootfs/check-rootfs.sh` passes (it now also checks that
  ffmpeg has 0107). On the tablet: r51's `boot`, ffmpeg 2:9.1-4.2 installed
  with pacman.
- linux-gts9p 7.4.0-15 is built from r47 (the same images as on the
  tablet), gts9p-device is 1.0.982-17, gts9p-battery-health 0.2.0-3; the
  image is rebuilt with them, 2026-12-28, and `rootfs/check-rootfs.sh`
  passes (it now also checks Landlock with pacman's sandbox, the watchdog
  setting and the battery age service). On the tablet: r47's `boot` and
  `vendor_boot`, the two packages installed with pacman.
- linux-gts9p 7.4.0-14 is built from r46 (r43 and 0151-0157), gts9p-device is
  1.0.982-16, galaxy-companion-kde 0.3.1; the image is rebuilt with them,
  2026-12-27, and `rootfs/check-rootfs.sh` passes. On the tablet: r46's
  `boot`, gts9p-device 1.0.982-16 installed with pacman. gts9p-fingerprint
  1.94.100.935-8 is installed on the tablet with pacman (owner's yes, for
  -7 and for -8). The image is rebuilt with -8 the same day and
  `rootfs/check-rootfs.sh` passes. Writes on
  2026-12-27: `boot` and `vendor_boot` for r41 (the device tree with the
  decoder; `vendor_boot` was written without asking the owner first, the
  install script writes every boot partition that differs), `boot` alone
  for r42, r43, r42 again, r44, r45 and r46. Writes on 2026-12-28: `boot`
  for the test kernel r47t; `boot` and `vendor_boot` for r47, for the
  diagnostic kernel r48t (the watchdog's status in the log) and for r47
  again, which is what the tablet runs.
- Laptop right after a USB stick (no connection until the cable is turned
  or the data switch is used), analysis only, cause NOT proven: patch 0143
  cannot act in that order (no change of the UTMI/PIPE mux); after a host
  session the VBUS-valid override stays set with nothing attached; the QMP
  PHY is reset under the running controller on an orientation change;
  nothing discharges VBUS (Samsung pulses a GPIO for 70 ms). Needs plug
  tests with the recorder: same and turned plug, at once and after 30 s.
- Gauge (r35+): `last_sleep` of the sm5714 device holds the gauge's state of
  charge in 1/256 % before and after the last sleep, its length and the
  current at the resume. Not used for a measurement yet (laptop attached).
- Both screens on (r26, owner): the 4K monitor solid blue, flickering when the
  tablet is touched. Our idle release (0097) set the shared display clock to
  200 MHz, the monitor needs 514. Fine with `dpu_idle_release` off; patch 0141.
- Reading all of dispcc's registers through debugfs regmap oopses above
  0xffff and leaves the clock controller locked: the next sleep hangs.
- Standby 2026-12-26 15:09-21:42 (r26, nothing attached): 65 % to 58 %, about
  1 % per hour.

## Release installation (2026-12-28, on the tablet)

Android is removed and Linux has all of the storage. Done in TWRP 3.7.1 over
adb, the owner at the tablet; what was approved: entries 34 and 35 of sda's
partition table, the format of `userdata`, and `linuxroot`, `boot`,
`init_boot`, `vendor_boot`, `dtbo` from the release ZIP.

- Built on the laptop: `RELEASE=1 tools/make-install-zip.sh` from a fresh
  image (linux-gts9p 7.4.0-17, ffmpeg 2:9.1-4.2, gts9p-device 1.0.982-17,
  gts9p-fingerprint 1.94.100.935-8). Checked in the image before the
  install: the boot set is r52's, the account has a password hash and root
  is locked, sshd takes keys only and the one authorized key is the
  project's, no host keys, `machine-id` uninitialized, the battery's age
  record of the test installation is carried over.
- What happened, in order:
  1. Read-only check in TWRP: tablet, tools, table (34 `userdata` and 35
     `linuxroot`, 112 GiB each), `vbmeta` already disabled. As expected.
  2. `all-storage-for-linux-sm-x810.zip` with `twrp install`: the table
     was rewritten (read back later: `userdata` 256 MiB, `linuxroot`
     223.7 GiB, the 33 other entries as before, `sgdisk --verify` clean),
     then the tablet restarted by itself before the ZIP's last steps. The
     cause is NOT known (the log of that start was overwritten). The copy
     of the old table in TWRP's `/tmp` went with the restart.
  3. The tablet then tried to start Linux, found no root file system and
     restarted in a loop until the owner held the keys for recovery.
  4. `arch-kde-sm-x810.zip` from `/tmp` with `twrp install`: kernel panic of
     TWRP's kernel after 97 s, "System is deadlocked on memory" (read from
     `/proc/last_kmsg`). TWRP's `unzip` (Android's ziptool) holds a whole
     member in memory with `-p`: 6.7 GiB of the 7.9 GiB image were in its
     memory, 2 GiB more held the ZIP in `/tmp`, of 9.4 GiB available.
     Nothing had been written. Installs before today had smaller images.
  5. The same ZIP with `twrp sideload` and `adb sideload` (the ZIP stays on
     the laptop): the installer wrote and verified the image and saved its
     copy of the boot set in it; the owner then saw a restart, into TWRP's
     sideload mode. Why is NOT known; no panic is recorded for it. The
     owner left that mode with the keys.
  6. Checked read-only in TWRP after that: `e2fsck -fn` clean, Arch Linux
     ARM with linux-gts9p 7.4.0-17, mounted once by the installer; in
     pieces of 16 MiB 495 of 508 equal the image on the laptop, the 13
     others are where the installer mounted it and wrote the boot set;
     `boot`, `init_boot`, `vendor_boot` and `dtbo` have the SHA-256 of the
     ZIP's images (they also held these before: the test system ran r52).
     `vbmeta` was not written.
  7. `userdata` formatted by hand with the ZIP's own command
     (`make_f2fs -g android`), which the cut-short storage ZIP had not
     reached. Restart into Linux.
- First start, seen over SSH with the project key after the owner logged
  in and joined the Wi-Fi: the root file system is 221 GiB, kernel
  7.4.0-x810 with lockdown `integrity`, no automatic login, the first
  boot's firmware and speaker set-up done (`super` is still there and was
  read), modem and ADSP running, Wi-Fi and the Bluetooth controller up,
  the battery's age record present, zram swap, `msm.dpu_idle_release` on
  with 60 ms, the GPU at 220-680 MHz.
- One unit failed: `gts9p-display-calibration.service`. It builds the
  panel's profile from Android's `vendor_boot`, and an installation over
  Linux has no saved Android boot set (known: docs/REMOVE-ANDROID.md).
  Built by hand from the tablet's own backup on the laptop
  (`device/backup-2026-12-23/vendor_boot.img`, copied over, used with
  `--image`, deleted again). After that no unit is failed.
- NOT checked yet on this installation: fingerprint enrolment and unlock
  (the owner enrols again), sound, cameras, sleep and its drain, USB,
  the monitor, the colour profile on the screen.
- The installer's messages said "Ubuntu" (upstream's script; what it wrote
  is this image). `tools/make-install-zip.sh` now makes them say "Linux",
  refuses an image over 8800 MiB and prints the sideload commands; the
  packing of a ZIP with these changes has NOT been run yet.
- After the install, the same day:
  - Removed with pacman on the owner's word, and from `rootfs/packages.txt`:
    Kate (with KWrite), Marble Maps, Haruna; mpv, Phonon and the VLC
    libraries went with them as their dependencies. No player in the image
    decodes video files with the hardware now (Firefox for H.264 and Qt
    programs still do); `/etc/mpv/mpv.conf` and Haruna's settings stay for
    whoever installs them again.
  - The root file system's label is `ARCH_X810` instead of upstream's
    `UBTS9U_UFS` (linux-gts9p 7.4.0-18, gts9p-device 1.0.982-18): the
    kernel's command line, `/etc/fstab`, the image, the installer and the
    first boot's grow name it. `gts9p-kernel-install` now reads the label
    the package's command line asks for and gives it to the root file
    system and `/etc/fstab` before it writes `vendor_boot`, and puts the old
    one back if that write fails. On the tablet (owner's yes for the write
    of `vendor_boot` and the restart): relabelled, the label read back from
    storage, `vendor_boot` equal to the new image, `boot`, `init_boot` and
    `dtbo` unchanged; after the restart the system runs from
    `LABEL=ARCH_X810` with no failed unit. The way back after a failed
    write was NOT exercised.
  - The image is rebuilt with both packages and the shorter list and
    `rootfs/check-rootfs.sh` passes (it now also compares the label in
    `/etc/fstab`, in the grow script and on the command line inside
    `vendor_boot.img`).
  - Obsidian 1.16.2 (`packages/obsidian`, not in the image): the
    publisher's ARM64 build under `/opt/obsidian`, without its set-uid
    sandbox helper. Installed with pacman on the tablet and started in the
    owner's session over SSH: it runs as a Wayland program with Chromium's
    sandbox and a GPU process (Electron 45; its log has one line, VA-API
    not available). Owner: it works, and the on-screen keyboard comes up.
  - Steam (`packages/steam-arm64`, `packages/gtk2`,
    `packages/steam-guest-mesa`; none in the image): Valve's ARM64 client,
    the build Valve makes for the Steam Frame. The launcher downloads the
    client from Valve's update server at the first start (checked against
    the SHA-256 in Valve's manifest) and starts it again when it asks to
    after updating itself; no emulator is installed for the client. GTK 2,
    which the client links and Arch no longer ships, is built from the
    former Arch PKGBUILD. `steam-guest-mesa` is Valve's own x86 Mesa
    (Turnip, freedreno) and its x86 libraries from Valve's Steam Frame
    package repository, at `/usr/share/guestos/fex-mesa`, for x86 Linux
    titles. On the tablet (installed with pacman, started in the owner's
    session over SSH): the client downloaded itself (1.8 GB in
    `~/.local/share/Steam`), reports the GPU as Turnip Adreno 740 and shows
    its sign-in window at the right size through Xwayland. The client sent
    crash reports of its own first start to Valve. NOT tested: signing in,
    the library and store, touch and the on-screen keyboard in the client,
    any game, Valve's Proton for ARM64, Valve's FEX tool, and whether the
    FEX tool picks up `/usr/share/guestos/fex-mesa` on this system.
  - Steam, first game (same day, on the tablet). The owner signed in and
    installed Age of Empires II (2013), a Windows title; Steam chose Proton
    Experimental (x86) on Valve's FEX tool in Steam Linux Runtime 4.0. The
    first two starts ended at once with status 127: Steam starts a game
    with `~/.steam/sdkarm64/steam-launch-wrapper`, a link that Valve's
    `steam.sh` makes on x86 and the launcher did not. `steam-arm64` -3
    makes the links (`sdkarm64`, `binarm64`, `sdk32`, `sdk64`, `bin32`,
    `bin64`). With them the game's processes run (wineserver, FEX), the
    runtime container reports a graphics provider and Turnip prints its
    start-up lines; owner: the game came up after a while. NOT judged:
    speed, sound, touch in the game; Proton for ARM64 and an x86 Linux
    title are not tried.
  - Steam, the game's intro video (same day, on the tablet; owner: the game
    stopped at its intro video, black screen). Two causes.
    (1) Proton takes its FFmpeg from the x86 Steam client's folders
    `ubuntu12_32/video` and `ubuntu12_64/video`; the ARM64 client only
    brings them for ARM64, so the 32-bit game's GStreamer could not load
    its libav plugin. `steam-arm64` -4 fetches Valve's package
    `bins_codecs_ubuntu12` (12 MB, checked against the manifest's SHA-256)
    into the Steam folder; with it the plugin loads.
    (2) The video then plays for 5 to 7 seconds (a different place each of
    four runs) and stops for good: sound threads run on, the game's main
    thread and GStreamer's wait. Proton's winegstreamer converts the
    picture with OpenGL (glupload, glcolorconvert, gldownload), here zink
    on Turnip in a 32-bit process under FEX; the GL thread waits on a
    condition that never comes. `mesa_glthread=false` and an EGL context
    in place of GLX changed nothing. Cause NOT found (zink, Turnip on the
    msm kernel driver, or FEX). Way round: `GST_GL_PLATFORM=none`, which
    the launcher now sets for the client and so for its games: the video
    fails at once, the game skips it. Owner, with that setting: the game
    reaches its home screen. So videos in Proton games are NOT played.
    Still on the tablet from the diagnosis: `user_settings.py` in the
    Proton Experimental folder with the same one setting (the Steam that
    is running was started before the new launcher); it can go once Steam
    has been started again.
  - Speakers: Samsung's processing as a plugin of our own (owner: an exact port
    is wanted; `packages/gts9p-speaker-dsp` 0.1.0, `gts9p-device`
    -20). `gts9p_speaker.so` (LADSPA, one channel per instance, 48 kHz)
    does the steps of the entry below in Samsung's order, written anew
    from the notes. No code of Samsung's and nothing of the tuning table
    is in it; the numbers that are the method itself are (where the
    bands lie, the crossover at 150 and 375 Hz, the fixed times). The
    generator hands it the table's values, 88 per channel, and refuses a
    table that asks for something the plugin leaves out (output volume,
    bass transient boost, harmonics, the other placements of the boost:
    all switched off in this tablet's table). The graph is now the user's
    eight EQ bands and the plugin, left and right; the LSP compressor and
    limiter are out of it. The upgrade builds the graph again and keeps a
    copy of the table for root beside it
    (`/var/lib/gts9p-arch/SoundBoosterParam.txt`), so that it can be
    built once Android's partitions are gone.
    - Laptop: the plugin's own tests (made-up tunings: curves, delay,
      make-up gain and target per band, limiter, nonsense input) run in
      the package build and pass. Against the private model with the
      tablet's table, sets A and B, ten signals each: the largest
      difference is 3e-5 of full scale, 73 dB or more below the signal;
      the size of the pieces it is called with changes nothing.
    - Tablet (no sound made): one channel costs 1.0 % of one core; the
      plugin delays by 769 samples (16 ms) and says so on its `latency`
      port. A copy of the graph loaded in a PipeWire of its own, connected
      to nothing; then both packages installed, the graph built from the
      vendor table, WirePlumber restarted: "Speakers" is there and is the
      default, still muted, no failed unit of ours. The graph before is
      kept as `/var/lib/gts9p-arch/speakers.conf.old`.
    - One value is ours: the limiter's ceiling stays at -2 dBFS where
      Samsung's is 0, until it is known that the amplifiers' own
      protection works here.
    - NOT done: heard (the owner's ears decide; nothing was played); a
      comparison with the output of Samsung's real library; whether
      PipeWire passes the delay on (it read 0 on the idle node). Not
      known: whether One UI turns the volume before or after the effect
      (here: before, so quiet settings are raised by the boost), and
      which of its modes One UI uses.
    - The image is rebuilt with both packages, 2026-12-28, and
      `rootfs/check-rootfs.sh` passes (it now sends a made-up table
      through the generator in the image, which fails if generator and
      plugin name different controls).
  - S Pen side button (owner: with the button pressed the pen counts as
    touching the display; 2026-12-28). Not the kernel: 7135 raw
    frames of the controller, read from the I2C tracepoint while the
    owner did both, are status 0x81 hovering, 0xa1 hovering with the
    button (pressure 0 in all 2381), 0xb1 touching with the button
    (pressure in all 302, up to 2161): tip and button are separate bits,
    as the driver and Samsung's own driver read them. It was the
    Companion's test box: Qt sends a tablet press and release for the
    side button as well, and the box took every press for the tip. It
    goes by the tip (the left button) now: Companion 0.4.2, the 169
    tests pass on the tablet, installed. NOT yet seen by the owner. Open:
    the driver leaves out the eraser bit (0x40) that Samsung's reads as
    `BTN_TOOL_RUBBER`.
  - Erasing with the side button in Obsidian (FineNotes plugin, set to
    "side button: erase"; owner, 2026-12-28). Pointer events recorded in
    an Obsidian with a profile of its own (its debugging port, a
    listener for the events' type, buttons and pressure): the pen
    arrives as a pen with pressure, its button as the middle button
    (`button 1`, `buttons 4`; with the tip down `buttons 5`). A pen's
    first button (`BTN_STYLUS`) is the middle one for Chromium as for Qt
    and GTK; web programs expect a pen's button as the right one
    (`buttons 2`). KWin now passes the S Pen's button on as a pen's
    second button (`kcminputrc`, `[ButtonRebinds][TabletTool][Wacom EMR
    Digitizer]`, `331=TabletToolButton,332`; the setting of System
    Settings, Drawing Tablet): recorded `button 2`, `buttons 2`, with the
    tip `buttons 3`, and the owner: it works, and a cursor shows while the
    button is pressed. In the image as
    `rootfs/overlay/etc/xdg/kcminputrc`; on the tablet in `/etc/xdg` and
    in the owner's own settings. Elsewhere the button is a right click
    now where it was a middle click; NOT tried in other programs.
  - Pen hover circle (owner: the pen gets Samsung's circle in place of the
    cursor, a mouse does not; 2026-12-28).
    `packages/gts9p-pen-cursor`: a KWin effect of our own (C++, GPL like
    KWin's effects, drawn like KWin's mouseclick effect). From a pen's
    coming near until it has left, the cursor is hidden and a ring of
    6 px radius is drawn where the pen hovers; nothing while the tip is
    down; a mouse is not touched. Plasma has no setting for this and a
    cursor theme cannot tell pen from mouse.
    - The price: KWin loads an effect only if it was built for exactly
      its version (6.8.4 here; the interface id ends in it). After an
      update of kwin the circle is gone and the cursor back until the
      package is built again. The recipe refuses to build against
      another KWin than it names, and `check-rootfs.sh` compares the
      plugin with the image's KWin.
    - Tablet: in a KWin of its own (virtual output, own D-Bus, the
      plugin from /tmp) the effect loaded and drew ("circle drawn at
      200,150, scale 1.5, GL error 0x0", Adreno, OpenGL ES); a
      screenshot taken there does not show it. Then installed and loaded
      into the running KWin over D-Bus, which went on running.
    - Owner on the first one (white, 6 px, dark rim): Samsung's is smaller,
      thinner and grey. -2: 3.5 px radius, 0.8 px line,
      grey `#8c8c8c` at 90 %, no rim; and read from `kwinrc`
      (`[Effect-gts9p_pen_circle]`: `Radius`, `LineWidth`, `Color`,
      `Opacity`), applied with `qdbus6 org.kde.KWin /Effects
      reconfigureEffect gts9p_pen_circle`, so that the look can be
      changed without building. The plugin's file is now
      `gts9p_pen_circle.so`: KWin keeps a loaded plugin's code, and a
      new file name was the way to get new code without restarting the
      desktop. Tried in the KWin of its own again, then swapped in the
      running one. The second look is NOT yet seen by the owner.
    - -3, the owner's idea: take the size from the firmware. One UI's
      ring is a picture in Android's `framework-res.apk`
      (`sem_pointer_spot_hovering_spen`, taken from the backup of
      `super`; the picture stays in ignored `device/oneui-pointer/`).
      Measured: in its 480 dpi form a line from 5.2 to 8.1 px around
      the hot spot, the outer 1.4 px grey `#9d9d9d`, the inner 1.5 px
      nearly white `#b9eff4`; One UI ran this panel at 340 dpi, which
      makes it 11.5 panel pixels (1.1 mm) across with a line 2 pixels
      wide. As density-independent sizes, which are the effect's
      defaults now: radius 2.22 to the line's middle, line 0.97, inner
      part 0.5 (`InnerWidth`, `InnerColor` are new settings). The soft
      edge is now drawn across the line's edge, not outside it, which
      had made the line a pixel wider than asked. Not known: whether
      One UI scaled the picture further when it drew it. -3 drew its
      circle in the KWin of its own, is installed, and was put into the
      running KWin (a copy under another file name, loaded and then
      deleted; after the next login the package's own file is the one).
      Owner, 2026-12-28: the ring is right as it is. The image
      is rebuilt with -3 and passes `rootfs/check-rootfs.sh`.
    - The image was rebuilt with -2, the S Pen button setting and
      Companion 0.4.2, 2026-12-28, and `rootfs/check-rootfs.sh` passes
      (it now also checks the button setting and that the circle's
      plugin is built for the image's KWin).
  - Steam, Cult of the Lamb (owner: only a black screen, the intro video could
    be heard, then nothing; 2026-12-28). Seen over SSH in the
    owner's running game: Unity 2022.3, Direct3D 11 through DXVK on
    Turnip; the window black over the whole screen; the game's log ends
    with its menu's UI created; later its main and render threads used
    no CPU at all. The game has intro videos (mp4), and ran with our
    `GST_GL_PLATFORM=none`, which makes a video show nothing. Not
    known: whether the black is only the videos' and what stops the
    game after them. For the next start, `user_settings.py` in Proton
    Experimental leaves that variable out for this game and switches
    Proton's log on. NOT yet run again.
    Owner afterwards: it had used the x86 Proton by default and worked at once
    with the ARM one. So the
    game runs with Steam's ARM build of Proton, and the x86 Proton
    under FEX is the wrong default here. The x86 Proton's log of one
    more start (written by my special case): no line about video at
    all; 107 000 unwinding warnings and, as its last line, a stack
    overflow while an exception was handled. So the black screen was
    the x86 Proton failing under FEX, not the videos. Owner on Age of Empires
    II: probably the same, uninstalled meanwhile. Its stall was found with the
    x86 Proton too (entry
    above), and was NOT tried with the ARM one. Now the owner's Steam
    has "Proton Experimental (ARM64)" as the default for all games
    (Settings, Compatibility), runs from the package's launcher since
    a restart, and my `user_settings.py` is deleted.
    Open: a new installation still starts with the x86 Proton as
    Steam's default; whether `GST_GL_PLATFORM=none` in the launcher is
    needed with the ARM Proton, or only keeps its videos from showing.
  - Encrypted system, stage 3 of docs/ENCRYPTION-PLAN.md (2026-12-29):
    the early boot is ours now. The owner decided on 2026-12-29 that this
    installation counts as a test system again: `boot`, `vendor_boot` and
    `init_boot` may be written as needed; the irreversible lock in TrustZone
    must never be triggered.
    - Read on the tablet: the kernel unpacks both ramdisks ("Freeing
      initrd memory: 1124K", the sum of the two); the panel's
      framebuffer is there 1.3 s after the kernel starts and the
      touchscreen 1.6 s, both before `/init` runs (1.7 s); the
      framebuffer is landscape, 2800x1752, not turned.
    - `packages/unl0kr` 3.5.1: postmarketOS's on-screen keyboard,
      unpatched, from Debian's copy of the source (upstream's own site
      now forwards to a host I do not know; every file of its 3.5.1
      archive is in Debian's unchanged).
    - `packages/gts9p-early-boot` 0.1.0-2: `init` (upstream's, extended:
      a root partition that is a LUKS volume is opened with a passphrase
      from the on-screen keyboard; a self-test with a LUKS volume in a
      file) and busybox for `init_boot`; cryptsetup, dmsetup, unl0kr,
      udev with their libraries for `vendor_boot` (396 files, 30.5 MiB,
      13.1 MiB packed of the image's 96). The programs are Arch Linux
      ARM's own, copied at package build time. Nothing of upstream's
      ramdisk is left; `quiet-initramfs.py` is gone with it.
    - `tools/bundle-kernel.sh` puts them into the images. With r52's
      kernel build: `boot` and `dtbo` byte for byte as before, the
      command line, device tree and bootconfig in `vendor_boot` too.
    - linux-gts9p 7.4.0-19 installed on the tablet: wrote `init_boot`
      and `vendor_boot` (read back equal; the earlier ones are in
      `/var/lib/gts9p-kernel/previous`, and -18's on the laptop in
      `work/kernel-series.pkg18`). A 32 MiB test volume is in
      `/var/lib/gts9p-arch/early-unlock-test.luks` (LUKS2, argon2id with
      1 GiB, passphrase `test1234`, nothing in it).
    - First start with it (owner: the bootloader's picture stayed for more than
      15 s before the prompt came; the prompt went away during typing, then
      Linux started normally). `abl` takes the ramdisk
      ("Freeing initrd memory: 14328K"). The kernel log: `/init` at
      1.5 s, the keyboard started at 1.7 s, both tries ended after their
      60 s without a passphrase, then the system started; 0 failed
      units, so handing udev's records over in `/run` does no harm.
      Cause of the late and frozen picture: the panel takes a picture
      only when one is sent, and writing into the framebuffer's memory
      sends none (msm's fbdev emulation tracks no mmap writes); the
      first picture came when something else set the mode again, about
      11.5 s into the kernel. -3 sets unl0kr's own switch for this
      (`fbdev_force_refresh`), makes the self-test say more, and gives
      it 90 s a try. linux-gts9p 7.4.0-20 with it is installed (wrote
      `init_boot` and `vendor_boot` again).
    - Second start, with -3 (owner: the keyboard came at once and touch works).
      Kernel log: keyboard started 1.7 s into the
      kernel; "self-test: opened at try 1" at 10.4 s; the system
      started after it, 0 failed units. So before the root file system,
      on the tablet: picture, touch through udev and libinput,
      cryptsetup with argon2id at 1 GiB, dm-crypt. What is NOT shown
      yet: a root partition that is itself a LUKS volume.
    - Encrypting the root partition in place (-4, 2026-12-29). The
      release installer stays as it is; the partition is turned into a
      LUKS2 volume at a start of the tablet instead, the same way for
      a fresh install and for one in use: the file
      `/var/lib/gts9p-arch/encrypt-root` asks for it, the early boot
      asks for a new passphrase twice (empty: not now), then
      `gts9p-encrypt-root` checks the file system, takes 32 MiB off
      it, and `cryptsetup reencrypt --encrypt` does the rest with the
      progress on the console; the volume is opened with discards
      allowed, the file system grown again, the request removed.
      Interrupted, it goes on at the next start after the passphrase.
      The ramdisk got e2fsck, resize2fs and dumpe2fs for it (403
      files, 31.7 MiB).
      On the tablet, in the running system, on images in files and
      with the ramdisk's own programs in a chroot, NOT yet in the
      early boot and not on a partition: a 4 GiB file system with
      1.5 GiB in it encrypted in one go (about 110 MiB/s through the
      loop device; the partition reads 296 MB/s), 4096-byte sectors,
      every file's checksum as before; killed after 14 s, refused a
      wrong passphrase, repaired and resumed, checksums as before; a
      mounted file system is refused. Encrypting while mounted also
      works (first rehearsal) but is not used. The real root could
      shrink to 22.8 GiB by resize2fs's estimate; it has to give up
      32 MiB.
      linux-gts9p 7.4.0-21 with -4 is installed (wrote `init_boot`
      and `vendor_boot`). The test volume now holds an ext4 and stays
      open at the next start (`early-unlock-test.keep`): that start
      shows whether the system knows a volume opened in the early
      boot, and whether console text reaches the panel.
    - Started with -4 (owner: restarted, passphrase typed, the text was seen).
      The volume opened in the early boot is known to the
      system: udev has it with its label and links, both device units
      are active, it mounts; 0 failed units. Console text reaches the
      panel (fbcon takes over at the first line, 350x109 characters).
    - The prompt's look (owner: far too bright, the keyboard much too large, no
      light theme wanted). The panel was
      at 2047 of 2047 from the bootloader: `init` sets 15 % before the
      first keyboard. unl0kr -2 has one patch: `[keyboard] height`
      (38 % of the screen instead of the built-in 55 % in landscape),
      and no theme button when both themes are the same; the theme
      is adwaita-dark alone. Seen as a capture of the framebuffer
      (unl0kr run in the running system without inputs, where it
      draws into the console's buffer that is not shown), not yet on
      the panel. gts9p-early-boot -5 in linux-gts9p 7.4.0-22,
      installed (wrote `init_boot` and `vendor_boot`). NOT started
      with it yet; whether the brightness can be set that early is
      not known.
    - The prompt's new look seen on the tablet (owner: the new look works); the
      brightness is set that early without complaint. The
      test volume is removed. The owner chose the path to the secure
      element before encrypting the root partition; the progress of
      the encryption is to move into the prompt's look later (plan).
    - First question to the secure element about Weaver, on the
      tablet 2026-12-29 (owner's go; `el721-kv2-probe weaver-info`,
      only allowlisted commands; fprintd blocked for the run, the
      element's rail switched off and on before; log in
      `/var/tmp/weaver-probe/` on the tablet). With the trusted app
      as the boot left it (loaded, credentials restored):
      `KV2_INIT` 0, `KV2_GET_INFO` 0 (`S3K250A_REV2`, firmware
      `G 00 03 05`, "250331151027"), `KV2_GET_APP_INFO` channel 1
      type 0: status 0 and the 256-byte item, which begins
      `47 00 03 06` "260427100102" and is zeros after its 16th byte
      (the element sent 16 bytes). `KV2_DEINIT` 0. So the Weaver
      applet is there, can be selected and answers; it carries a
      version of its own. No kernel messages, 0 failed units.
      A first run sent nothing: the probe wanted the interrupt
      listener, which the secure owner holds; "weaver-info" now talks
      to the loaded trusted app without it.
      NOT known yet: whether the fingerprint path still works after a
      second `KV2_INIT` in the same boot (no finger is enrolled; it
      shows at the next enrolment, or a restart before it avoids the
      question).
    - Stage 2, on the tablet 2026-12-29 (owner: rule accepted, yes to the run;
      `tools/weaver-probe`, a tool with its own allowlist,
      rule in CLAUDE.md; fprintd, idle, stopped for the run and
      started again; rail cycled; log
      `/var/tmp/weaver-probe/config-031633.log`):
      `WEAVER_GET_CONFIG` 0 with `10 20 20`: **16 slots, keys of 32
      bytes, values of 32 bytes**. `WEAVER_GET_THROTTLE_TIME` 0 with
      the value 0. `KV2_INIT`, `KV2_DEINIT` 0. No second run with a
      select first was needed.
      Read from the trusted app's own log lines in the answers, which
      differ in detail from section 11.5 of the analysis: the config
      query sends two messages to the element, the first of the same
      size and answer as the select in the app-info probe (37 bytes
      out, 2 back), then the query (21 out, 5 back); the throttle
      query runs `grdg_iweaverInit` ("weaver is already activated")
      and sends one message (20 out, 6 back), which the element
      answers after asking for more time once. Neither sends a
      further message, so no commit. What the 0 means (no wait
      pending now, more likely than a longest wait of zero) is open.
    - Stage 4, first try on the tablet 2026-12-29 (owner: `WEAVER_WRITE
      0x2728`, `WEAVER_READ 0x2727` and `WEAVER_UPDATE 0x2729` added to the
      rule, yes to the tests; tool with write, read and update, its
      guard and `test-guard`; log
      `/var/tmp/weaver-probe/s4-040216-write-read.log`): **the trusted
      app refused both the write and the read of slot 15 with status
      1000, before anything went to the element** (its log shows the
      one line "cmd ret 1000" each, no message to the element, no
      handler line). Sent: slot item `0x010000CC` = 15, key item
      `0x020000C8` of 32 bytes, for the write also value item
      `0x020000C9` of 32 bytes, in that order. So the request as the
      analysis describes it is not what these two handlers take, or
      something stands before them. Nothing was written, no guess was
      counted: the wait query in the same run answered 0 from the
      element, `KV2_INIT`/`KV2_DEINIT` 0, no kernel messages, 0
      failed units. No other layout was tried: that is a question for
      Samsung's files, not for guesses sent to a write command.
    - Stage 4, second try on the tablet 2026-12-29 (analysis, section
      14: the trusted app's only read and write are `0x2766` /
      `0x2767` and take a raw slot, key and value; owner: rule changed to these
      two, yes to the run; same requests,
      slot 15; the loaded trusted app checked before as file for file
      the analysed One UI 9 one; log
      `/var/tmp/weaver-probe/s4-042601-write-read.log`): **both
      handlers ran and both failed, and they are not raw.**
      Write: status 100000, the trusted app's log
      `kv_enhanced_weaver_write:704 Something wrong`, no message to
      the element. Read: status 100007, three messages to the element
      (37 bytes out, 2 back; 21 out, 34 back; 130 out, 2 back), then
      `grdg_getCredential: unexpected SW (6A83)` and
      `kv_enhanced_weaver_read: Get cred failed`. So the read asked
      the element for a stored credential first (the exchange has the
      shape of the fingerprint's signed credential fetch), was told
      there is none, and never got to a Weaver read; the write
      stopped inside the trusted app. Nothing written, no guess
      counted as far as the log shows: wait query 0 right after,
      `KV2_INIT`/`KV2_DEINIT` 0, no kernel messages, 0 failed units,
      the fingerprint start's service still "ready" (not tested with
      a finger: none enrolled). Stopped there: these two commands are
      the enhanced path the analysis first said they were, and what
      that path stores where is not known.
    - Stage 4, third try on the tablet 2026-12-29, 16:14 (build
      guide of 15:21, section 5: a slot needs a state in the trusted
      app's memory first; owner: device-encrypted path chosen,
      `SET_MIGRATION_DATA 0x2769` added to the Weaver rule by name
      for state 1 on slot 15 or 14, and yes to this run including the
      record it stores; tablet freshly started at 16:12, fingerprint
      start "Secure cache verified" before; log
      `/var/tmp/weaver-probe/s4-161403-seed-write-read.log`):
      **write and read of slot 15 work.**
      Seed (`0x2769`, one item `0x020000CF`, 16 bytes, byte 15 = 1):
      status 0, no message to the element (the trusted app's log
      names the command `KV1_ENHANCED_SET_MIGRATED`).
      Write (`0x2767`, slot 15, 32-byte test key and value): status 0,
      five messages to the element: 37 bytes out and 2 back, 21 out
      and 34 back, 243 out and 2 back (the first two are the shape of
      the credential fetch of the second try; the third is the record
      being stored), then 37 out and 2 back, 87 out and 2 back (the
      Weaver applet selected, the slot written). One wait extension of
      60 ms.
      Read (`0x2766`, same key): status 0, one message (54 out, 35
      back), value EQUAL to the one written; wait 0, both result
      items 0 (which of `0x010000CB` / `0x010000CD` is the count of
      failures is still open; the write's answer carries `CD` only).
      Wait query after: 0. `KV2_INIT` / `KV2_DEINIT` 0, no kernel
      messages, 0 failed units, the fingerprint start's service still
      active.
      Changed for good by this run: Weaver slot 15 holds a test value
      under a test key (both random, files `k15` / `v15` in
      `/var/tmp/weaver-probe`, root only; they protect nothing), and
      the element's credential store holds a new record, by the
      guide number 8, next to the fingerprint's credentials. Nothing
      we may send removes that record.
      After a restart (owner's yes; 16:16; log `s4-161703-read.log`):
      the fingerprint start ran as before with the record present
      ("Secure cache verified; fingerprint service ready"; no finger
      enrolled, so not tried with one). Then a bare read of slot 15,
      no seed: **status 0, value EQUAL**, the trusted app's log "Get
      cred success"; six messages to the element (37 out, 2 back; 21
      out, 34 back; 130 out, 2 back; 27 out, 147 back, the record;
      37 out, 2 back; 54 out, 35 back, the Weaver read). Wait 0, 0
      failed units. So the record persists and the read loads the
      state by itself.
      The fingerprint with the record present (owner, same start,
      after that read run and its rail cycle): a finger enrolled at
      16:19 (17 samples accepted, template made), and the lock
      screen's check at 16:22 matched it (`verify result=0`, one
      candidate). Seen in fprintd's log; the unlock itself the owner
      saw. Not yet repeated after a further restart.
      Wrong keys (owner's yes: up to 10 wrong reads or a wait over
      five minutes, one right read in between, one `WEAVER_UPDATE`
      with a wait pending; 16:22 to 16:24, each read a run of its own
      with the rail cycled; logs `s4-1622*` to `s4-1624*`):
      - `0x010000CB` is the count of failures, `0x010000CD` the
        result: 0 right key, 2 wrong key, 3 throttled.
      - Wrong read: count 1. Right read after it: value EQUAL, count
        0. Wrong reads again: count 1, 2, 3, 4, each with wait 0; the
        fifth in a row: result 3, **wait 54000**. Six wrong reads in
        all.
      - `WEAVER_UPDATE` with the wait pending: status 0, one message
        to the element, and **the wait stays** (53950 before, 53850
        at the next run's query). The query in the same run right
        after the update failed inside the trusted app (the element
        answered `6986`) and reported 0; that 0 is not a wait.
      - The wait does not run down with the clock: 54000, 53950,
        53950, 53850, 53800 over about 45 s, 50 to 100 less per run.
        Each run has the element in a session for well under a
        second, so it seems to count only then. Switching the
        element's power off and on (every run) does not clear it.
      - While a wait is pending and has been queried, the trusted
        app keeps a "throttled" flag in memory, closes its connection
        to the element after every command, and `KV2_DEINIT` then
        answers status `0xffffffff` (its close fails, already
        closed). `WEAVER_UPDATE` clears the flag, a query sets it
        again.
      Left on the tablet: a wait of about 53800 pending and a count
      of 5 on slot 15 (whether the wait holds the other slots too is
      not known); the trusted app's "throttled" flag set until the
      next start. 0 failed units, no kernel message, fingerprint
      service active.
      The fingerprint in that state: the owner unlocked with the
      finger (16:2x), it worked.
      Running the wait down, and the next levels (owner's yes; tool
      mode `wait`: one session kept open, the wait asked for every
      5 s, nothing else sent; 16:32 to 16:39; logs `s4-163252-wait`,
      `s4-163411-read`, `s4-163415-wait`, `s4-163933-read`):
      - In an open session the wait runs down with the clock, about
        980 per second: 53800 to 0 in 56 s. So the unit is
        milliseconds, and the wait counts only while a session with
        the element is open.
      - Wrong read after that (count 6): result 3, **wait 270000**
        (4.5 minutes). Run down in one session of 282 s.
      - Wrong read after that (count 7): result 3, **wait 810000**
        (13.5 minutes). Over the five minutes agreed: stopped. Eight
        wrong reads in all.
      So the waits are 54 s, 4.5 min, 13.5 min for the fifth, sixth
      and seventh failure in a row (1, 5 and 15 times 54 s); what
      follows is not known.
      Left on the tablet: slot 15 with a count of 7 and a wait of
      about 810000 pending, which runs down only in an open session;
      the trusted app's "throttled" flag set until the next start
      (`KV2_DEINIT` answers `0xffffffff` meanwhile). The right read
      that clears the count is not done. 0 failed units.
      Running the 13.5 minutes down in parts does not work (owner's
      yes to three sessions of up to 330 s; 16:47 and 16:53; logs
      `s4-164751-wait`, `s4-165335-wait`): the first session took the
      wait from 810000 to 489900, the second started at 809950 again.
      **A wait starts over with every new session**; between two
      sessions it loses about 50. (The small steps seen before, 54000
      to 53800 over four runs, were that.) So a wait has to be served
      in one unbroken session with the element; a restart or a power
      cut in the middle begins it again. The third session was not
      run.
      One session for the whole wait, then the right read (owner's
      yes; 17:09 to 17:23, `weaver-probe wait-read` with
      `WEAVER_WAIT_SECONDS=960`, log `s4-170931-wait-read`): 810000 to
      0 in 845 s, then the read with the right key: status 0, value
      EQUAL, result 0, **failure count 0, wait 0**. Slot 15 is as after
      the first write. `KV2_DEINIT` still answers `0xffffffff` with the
      bus-close error in the trusted app's log, as in every run since
      the first refused read at 16:23 (its "throttled" flag lasts until
      the tablet's next start); 0 failed units, fprintd back in place.
      Fingerprint unlock after this run: worked (owner, about 17:35).
      NOT yet seen: a read while a wait is pending; whether the wait
      holds other slots too; waits after the seventh failure.
    - Stage 5, first question, on the tablet (2026-12-29, owner's yes;
      logs `s5-175041-config`, `s5-175048-read`): **Weaver needs only
      the trusted app and the element's rail, not the fingerprint
      start.** One boot with `ubuntu-gts9u-fingerprint-secure` and
      fprintd masked (up 17:49:38): no secure-processor modules, no
      `/dev/spcom`, `qcomtee` loaded by itself. `weaver-probe` with
      `WEAVER_HWVAULT_DIR` loaded `hwvault` from the tablet's
      provisioned firmware directory, then `config`: `KV2_INIT` 0,
      16/32/32, wait 0, `KV2_DEINIT` 0, the whole run within 1 s; then
      `read 15` with the right key: status 0, value EQUAL, "Get cred
      success", count 0, wait 0. The second run had to load the trusted
      app again: it is unloaded when the tool ends. `KV2_DEINIT`
      answered 0 again (the "throttled" flag of the earlier runs was
      gone with the restart). Then both units unmasked, restart (up
      17:51:27): the fingerprint start came up as before (ready at
      31.3 s), 0 failed units. NOT seen: the tool's run and the
      fingerprint start after it in the same boot; a finger match
      since.
    - Disk baseline on the plain root before encrypting (owner,
      2026-12-29; `tools/disk-bench.py /var/tmp`, 17:55, on battery at
      90 %, ext4 on `linuxroot`, O_DIRECT, median of three, processor
      time of all 8 cores from /proc/stat):

      | | | processors busy | processor time |
      |---|---|---|---|
      | sequential write, 1 MiB | 275 MB/s | 1.9 % | 0.57 s per GiB |
      | sequential read, 1 MiB | 276 MB/s | 1.7 % | 0.54 s per GiB |
      | random read 4 KiB, depth 1 | 10626 /s | 4.9 % | 9.5 s per GiB |
      | random write 4 KiB, synced | 5912 /s | 2.8 % | 9.7 s per GiB |
      | random read 4 KiB, 4 threads | 48040 /s | 13.1 % | 5.4 s per GiB |

      A first run without the processor columns gave 276, 279, 10617,
      5895, 47748; `dd` with 16 and 64 MiB blocks 281 to 304 MB/s, so
      the sequential figure is the storage path's and not the method's
      (UFS at HS gear 4, rate A, two lanes; clock scaling on). Boot:
      1.8 s kernel + 18.0 s userspace, graphical target after 16.9 s.
      The kernel has `xts-aes-ce` (the processor's AES instructions).
      `cryptsetup benchmark` cannot run: the package ships no
      `algif_skcipher` (cryptsetup itself works without it, as the
      tests above showed). To repeat after encrypting, same script,
      same conditions.
      **Superseded the same evening by the baseline with kernel r53
      below: this one was taken with the storage held at 307 MB/s.**
    - Storage was held at 307 MB/s; found and fixed (kernel r53,
      linux-gts9p 7.4.0-23, patch 0197; owner asked whether the storage can be
      faster). Seen first, read-only:
      275 to 307 MB/s whatever was tried (one reader or four, 1 MiB or
      64 MiB requests, clock scaling held at the top), with the link at
      HS gear 4 on two lanes, write booster on under load, AXI and
      UniPro clocks at 300 MHz. Cause: every request passes the
      controller's inline crypto engine, whose driver enables its core
      clock and sets no rate; it stayed at the 19.2 MHz of the boot,
      and 19.2 MHz times 16 bytes is 307.2 MB/s. Ruled out on the way:
      the chip's current level (`active_icc_level` is 0 because the
      kernel wants three supplies and UFS 4.0 has two, but the chip's
      table of levels is all zeros). 0197 sets the clock to 100 MHz in
      the device tree (lowest rate of its table; the engine has no
      power vote of its own).
      On the tablet (installed 18:23, wrote `boot` and `vendor_boot`,
      up 18:24:10, 0 failed units, fingerprint start ready at 32.0 s):
      the clock reads 100000000; raw reads of the partition 1.2 GB/s
      with 1 MiB requests and **1.6 GB/s** with 64 MiB ones, which is
      the engine's new limit (100 MHz times 16 bytes).
      **New baseline on the plain root** (`tools/disk-bench.py
      /var/tmp`, 18:26, on battery at 86 %, after one `fstrim`):

      | | mq-deadline (default) | processors | none | before (r52) |
      |---|---|---|---|---|
      | sequential write, 1 MiB | 1164 MB/s | 4.7 %, 0.35 s/GiB | 1170 | 275 |
      | sequential read, 1 MiB | 1210 MB/s | 5.0 %, 0.35 s/GiB | 1205 | 276 |
      | random read 4 KiB, depth 1 | 12350 /s | 5.4 %, 9.0 s/GiB | 13070 | 10626 |
      | random write 4 KiB, synced | 6396 /s | 3.1 %, 10.0 s/GiB | 6392 | 5912 |
      | random read 4 KiB, 4 threads | 55317 /s | 14.0 %, 5.0 s/GiB | 57627 | 48040 |

      Boot: 1.7 s kernel + 17.8 s userspace (before 1.8 + 18.0).
      NOT seen: the clock's rate after a sleep (the power domain goes
      off; nothing sets the rate again); more than 100 MHz (the
      engine's clock scaled with the controller's, up to 403 MHz, is
      driver work); HS gear 5, which the chip (UFS 4.0) has and the
      device tree's clock table does not reach.
      The same kernel has `FONT_TER16x32` (owner's stopgap for the
      small console text); NOT seen: no console is bound in the running
      system, it shows at the next early-boot prompt.
    - Other misses looked for the same evening (owner asked for a search for
      similar misses; a read-only sweep of
      the running tablet, not a review of every driver):
      - Freed blocks were never told to the storage (no `discard`, the
        weekly `fstrim.timer` off). The image enables the timer now
        (`rootfs/check-rootfs.sh` checks it); on the tablet enabled and
        run once: 199.3 GiB trimmed in 3 s.
      - Three interconnect providers never reach `sync_state` and hold
        their buses at the maximum: they wait for the two bandwidth
        monitors (`24091000.pmu`, `240b6400.pmu`; `QCOM_ICC_BWMON=m`
        but not in the installed module set) and for the crypto engine
        `1dfa000.crypto` (no driver configured). Costs power awake, not
        speed.
        Done in kernel r54 (linux-gts9p 7.4.0-24, on the tablet since
        18:51, wrote `boot` and `vendor_boot`): `QCOM_ICC_BWMON=y`, and
        patch 0198 disables the crypto engine's node (`CRYPTO_DEV_QCE`
        depends on `BROKEN` in this release). Both monitors are bound
        and vote (idle 2086000 and 4577000 kB/s, the second 9155000
        after a memory copy); `sync_state` is pending only for gcc and
        gpucc (the GMU) now. Nothing slower: one core copies memory at
        22.2 GB/s as before, storage 1.2 and 1.6 GB/s as before; 0
        failed units, fingerprint start ready at 32.5 s.
        **No saving that can be measured this way**: battery power at
        the login screen, brightness 1, 180 s each: r53 2755 and
        2692 mW, r54 2659 and 2735 mW. (2.7 W for an idle tablet with
        a nearly dark screen is a lot; where it goes is not looked at.)
      - The command line has `clk_ignore_unused pd_ignore_unused
        regulator_ignore_unused`. Costs power; any of the three may be
        what keeps a device working. OPEN: one at a time.
      - Scheduler `none` against `mq-deadline`: 4 to 6 % more small
        random reads, nothing else. Done: gts9p-device -21 has a udev
        rule for the UFS disks only (`60-gts9p-storage.rules`); on the
        tablet since the same restart, `sda` shows `[none]`.
      - Fine: all three processor clusters reach their top frequency
        (md5 on one core: 343, 605, 649 MB/s for A510, A715, X3); one
        core copies memory at 22 GB/s; the GPU reaches 680 MHz; Wi-Fi
        160 MHz HE at 1.4 to 1.9 Gbit/s with power save, its PCIe link
        at 5 GT/s x1 with ASPM; AES-XTS 5 GB/s on the X3; the other
        clocks at 19.2 MHz are ones that belong there.
      - Not checkable now: USB speeds, the SD slot, the camera path.
    - Stage 1 was not done by this assistant (its safeguards stopped
      that analysis); the owner had it done elsewhere, the answers are
      sections 8 and 9 of docs/ENCRYPTION-PIN-ANALYSIS.md.
  - Owner, 2026-12-29: the fingerprint target shows the old picture (the
    plain ring) again. Cause: the target picture and the four animations
    are the owner's own files in `/etc` (`gts9p-fingerprint-target.svg`,
    `gts9p-fingerprint-animations/`), in no package, and the release
    install started from a clean image. Put back from the laptop's copy
    (ignored `device/fingerprint-target/`). The overlay reads them when
    it starts: visible after the next login or restart; NOT yet seen by
    the owner.
  - The same day the owner asked for them to be in the packages. The five files
    are Android's own: compared with AOSP `frameworks/base`, tag
    `android-16.0.0_r1`, `packages/SystemUI/res/raw`, the four animations
    are equal byte for byte and `udfps_lockscreen_fp.json` converts to the
    very `target.svg` (an older tag, android-15, differs in two layer
    names only). So `galaxy-companion-gts9p` -27 ships them from AOSP
    (Apache-2.0, notice in the package), not from the firmware extract;
    the overlay looks in `/etc` first, then in
    `/usr/share/gts9p-fingerprint`. Built, installed on the tablet; the
    hand-placed copies in `/etc` compared equal and were removed. The
    overlay parses; the symbols with the new package are NOT yet seen by
    the owner (next login or restart).
  - Automatic brightness, a correction: "Plasma 6.8 has none" (entry of
    2026-12-27) was wrong. KWin 6.8.4 on the tablet reports "Automatic
    brightness: supported, disabled" for the built-in screen
    (`kscreen-doctor -o`); it is the setting "Automatically adapt to
    environment". It was never tried here. Before it replaces
    `gts9p-auto-brightness`: ours gives the light sensor back before
    sleep, because a claimed sensor kept the sensor DSP sampling and woke
    the SoC about 19 times a second; whether KWin's does is NOT measured.
    The two must not run together (ours takes a brightness change that
    is not its own for the user's).
  - Plasma's automatic brightness tried (owner: yes to a test; 2026-12-28, on
    the tablet over SSH, the screen not watched; ours was
    already switched off by the owner). Switched on with
    `kscreen-doctor output.DSI-1.autoBrightness.enable`.
    - It has no curve of its own: the stored curve was one point, 100 %
      at 0 lux, and the backlight went from 124 to 2047 (the maximum) at
      141 lux within 8 s. A brightness set as the user (6 %, where it
      was) replaced the curve by the point 141 lux, 6 %: it learns from
      what the user sets, and until it has points for other light it has
      nothing to go by. Ours starts with a curve.
    - Sleep: 31 s by RTC alarm, kernel r52. Both off: AOSD left 50
      times, CXSD twice, 31.2 s in CXSD. Plasma's on: 50 times, twice,
      31.1 s. No difference: KWin lets the sensor go for the sleep. (One
      run in between ended after 11 s: the pen digitizer's interrupt,
      the pen was moved.) The brightness after the wake was the one
      before.
    - Owner: if Plasma's own works, ours can be dropped later, which is less
      code to maintain.
    - Left: Plasma's on, ours off, for the owner to judge by eye. NOT
      seen: how it follows changing light, the dark, daylight, and what
      PowerDevil's dimming does with it. The Companion's switch still
      means ours; `gts9p-auto-brightness`'s own text still says Plasma
      has none.
  - Companion 0.4.3, 2026-12-29 (owner: no preset finger names, only
    "Fingerprint N" as Samsung has it): the fingerprint page no longer asks
    which finger. "Add fingerprint" enrols at once into the first free of
    fprintd's ten names and shows the print as "Fingerprint N", N being
    that name's place, so the lowest free number. Each saved print has a
    button for a name of the owner's own (empty: the number again); names
    are kept in `~/.config/galaxy-companion-kde/fingerprint-names.json`
    and go when the print is deleted, here or elsewhere. On the tablet:
    0.4.3-1 installed, the 177 tests pass there (stand-ins, no reader
    asked). The image is rebuilt with it and with
    `galaxy-companion-gts9p` -27, and `rootfs/check-rootfs.sh` passes.
    NOT seen: the page itself on the tablet; an enrolment through it.
  - Companion 0.4.1: the "Display & touch" page had the only coloured icon
    of the sidebar (owner). Breeze has no `video-display-symbolic` and
    answered with the coloured `video-display`; now `monitor-symbolic`.
    The icon test compares with the theme's files now, which also showed
    `dialog-error-symbolic` (Dualboot's error row) to be such a stand-in.
  - Samsung's dynamics, worked out from the library by reading its code
    (laptop only, nothing of it run; notes and a model in the private
    `device/audio-research/`). The order is: a boost for quiet signals
    (up to +7 dB below -15 dBFS, about +2 dB at full level), the ten EQ
    bands, a bass part of its own below 375 Hz (two compressors), the
    70 Hz high-pass, ten bands above 375 Hz measured with an FFT and
    applied as one linear-phase filter, a level control that does not
    engage, a limiter at 0 dBFS. Left and right separately. Our chain
    has no quiet-signal boost, places the band thresholds 2 to 5 dB off,
    uses the mean of left and right and limits at -2 dBFS: for pink noise
    the model gives Samsung 4 to 7 dB more level than ours at ordinary
    volume, which fits the owner's impression that One UI has more punch. NOT
    checked
    against the real library's output. In the speaker chain since the
    entry above.
  - Companion 0.4.0: a page of its own, "Display & touch", takes
    automatic brightness, the screen colours and increased touch
    sensitivity from System and double tap to wake from Battery, and has
    a new button that forgets the brightness the service learned
    (`gts9p-device` -19: `gts9p-auto-brightness gain` and `reset`; the
    running service follows the kept file). The 169 tests pass (run on the
    tablet, no screen). On the tablet the service logged the reset and the
    restore of the kept factor, which stood at its upper limit, 5.00, and
    was left as the owner had it. The page itself is NOT yet seen by the
    owner. One test had reached the session service that really runs on
    the tablet and switched the torch on (found by the failing test,
    switched off again): the window test now gets a stand-in.
  - Rounded corners at Plasma's default scale of 2.15 (owner: they look wrong):
    the masks were about 13 panel pixels instead of 20 and
    the right and bottom ones ended 2 to 3 pixels before the edge. Qt
    gives the next whole number (3) as the screen's scale, a surface
    anchored to the right or bottom is placed on whole logical pixels, and
    Qt Quick's software renderer puts items on whole logical pixels too.
    `gts9p-screen-corners` -7 works the scale out from the panel's pixels,
    anchors every mask at the top left with margins that are whole panel
    pixels, and paints the corner. On a screenshot of the tablet all four
    masks are the 20 pixel rounding, at the edges; compared pixel by pixel
    with the ideal mask where the wallpaper allows it (top left, top
    right, bottom right). NOT yet judged by the owner on the panel. Seen
    on the way and not ours: at this scale the rightmost pixel column of a
    screenshot is black, with and without the masks.
- From here on every partition write and every start of recovery or
  Download Mode is asked for again: the permission for the test system
  ended with this install.
