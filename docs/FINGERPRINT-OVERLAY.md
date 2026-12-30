# How Samsung's under-display fingerprint overlay works (SM-X810, One UI)

> Research notes from before the port's reader worked. The port now draws the
> target with `packages/gts9p-fingerprint-target` (Qt) and darkens the rest of
> the screen in the kernel; where this text describes the port's older overlay,
> it is out of date. [STATUS.md](STATUS.md) says what works.

Date 2026-12-25. This documents **how stock Android / One UI drives the
under-display (FOD) fingerprint on the Galaxy Tab S9+**: the "tap the sensor, a
bright circle lights the finger while the rest of the screen looks unchanged"
effect. It is written for the Linux port — each Samsung piece is mapped to where
the port reproduces it. Evidence is from the live One UI capture in
`device/oneui-2026-12-24/` (read-only adb pull from the running tablet) plus the
reverse-engineered driver in `work/upstream/.../packaging/libfprint/el721.c`.

## The core physics (why there is an overlay at all)

The EL721 is an **optical** sensor under the OLED. It is a tiny camera: it needs
the panel to emit bright light through itself, down onto the finger; the light
reflects off the ridge/valley pattern and comes back to the sensor. A finger in
the dark reads nothing. So "the overlay" is not decoration — the bright circle
**is the light source for the capture**. The panel must hit roughly 600–900 nits
behind the finger for an adequate signal-to-noise ratio.

The trick that makes "the rest of the screen looks unchanged": the panel is
driven bright (globally, on this device), and a **dim/mask layer** is composited
over everything *except* a circular hole at the sensor. The darkening cancels the
brightness boost everywhere but the finger, so the user perceives one glowing
disc and no change elsewhere. Boost + mask must land on the **same frame**, or
you see a flash.

## Samsung's stack, top to bottom

### 1. Framework + SystemUI (the overlay window and the policy)
- `FingerprintService` / `BiometricService` arbitrate auth and talk to the HAL.
- Samsung's SystemUI (AOSP ancestor: `UdfpsController` + `UdfpsView`) owns the
  on-screen overlay: it draws the **fingerprint icon** and the bright **pressed
  circle** at the sensor location, takes the finger-down, and tells the display
  framework to raise brightness. (AOSP's own `UdfpsController` is explicitly the
  class that "shows/hides the UDFPS overlay, handles UDFPS touch events, and
  coordinates triggering of high-brightness mode".)
- Android's `DisplayManager` carries a dedicated **`UdfpsObserver`** and
  **`HbmObserver`** — confirmed live in `device/oneui-2026-12-24/display/display.txt`
  (`UdfpsObserver { mUdfpsRefreshRateEnabled }`, `HbmObserver { mHbmMode, mHbmActive }`,
  `mMaxBrightnessForNonHbmLux=420.0`). During FOD the framework pins the refresh
  rate and forces HBM.

### 2. Composition (SurfaceFlinger → SDM/HWComposer)
- The dim/mask is a **composited layer**, not purely panel-side. The live HWC log
  shows `SDM: HWCSession::Init: disable_mask_layer_hint_: 0` and per-plane
  `block_sec_ui:` flags — Qualcomm SDM's mask-layer path, which Samsung uses to
  lay the dark FOD mask with the circular cutout.

### 3. Panel driver (Samsung `ss_*` display driver inside the SDE/DRM)
- This is the heart of the illumination. The Samsung "SS" panel driver prints its
  state on every brightness change (`device/oneui-2026-12-24/base/dmesg.txt`):
  `ss_op_copy_state : ... bl_level: 86 ... finger_mask_updated=0 ...` and
  `ss_brightness_dcs : ... level:86 candela:104CD hbm:0 ...`.
- Two fields matter: **`finger_mask_updated`** (the panel's FOD-mask flag) and
  **`hbm:`** with **`candela:`** in `ss_brightness_dcs`. When FOD fires, the
  driver sends DCS commands to the DDIC that set the FOD mask and jump `candela`
  to the FOD HBM level with `hbm:1`. `early_te`/TE in the same line is how it
  aligns the change to the panel's tearing-effect/vsync so boost+mask are atomic.
- On this panel the boost is **global HBM** (a whole-panel DCS brightness jump),
  which is exactly why a dark compensation mask is required. (Contrast: some
  panels have hardware *local* HBM that brightens only the disc; this one does
  not — hence the mask approach.)

### 4. Touch controller (STM `stm_fts1ba90a`, via the `sysinput` touch HAL)
- The touch HAL exposes FOD sysfs — live: `sysinput:Touch: supportSysFs: fod_pos, 1`
  and `fod_info, 1`. The controller is told the FOD rectangle; a press **inside**
  it, while FOD is armed, is reported as a dedicated finger event
  (`BTN_TOOL_FINGER`, plus `KEY_WAKEUP` to wake from Always-On Display) rather
  than an ordinary touch, so the tap is not consumed by the UI and can wake the
  screen right at the sensor.

### 5. Sensor + secure capture (EL721 optical + Qualcomm TrustZone)
- Once lit, the EL721 captures the illuminated ridge image. On this device the SPI
  transport **and** the matcher live in TrustZone (QSEE TA); the Android HAL
  (`vendor.fingerprint-default`, running live) only orchestrates power, the
  capture trigger and the result. No frame data crosses into the normal world.

## The exact sequence of one tap

1. Reader armed → touch controller loaded with the FOD rect; SystemUI shows the
   fingerprint icon at the sensor.
2. Finger down inside the rect → dedicated FOD touch event (wakes AOD if needed).
3. SystemUI draws the bright disc + dim mask; framework forces HBM + refresh rate.
4. Panel driver commits the mask + global-HBM `candela` jump via DCS, aligned to
   TE so boost and mask appear on one frame (`finger_mask_updated=1`, `hbm:1`).
5. After the bright frame is actually on screen, the HAL triggers the optical
   capture; TrustZone matches.
6. Release: HBM off, mask removed, icon/animation plays success/fail. Note AOD
   triggers give no touch-up, so a timeout is the fallback for turning HBM off.

## Where the device's FOD geometry is

- Panel backlight device: `/sys/class/backlight/ae94000.dsi.0`, FOD attribute
  `fod_mode` (`1`/`0`).  Touch FOD attributes: `fod_rect`, `fod_enable`,
  `fod_state` on the STM touch device.
- FOD rectangle (screen px, `left top right bottom`): **Tab S9+ `798 2583 954 2738`**
  (Tab S9 Ultra `854 2732 994 2872`). Centre of that rect = where the disc goes.

## How the Linux port mirrors each Samsung piece

| Samsung / One UI | Linux port |
|---|---|
| SystemUI draws icon + disc, dims rest | `/usr/libexec/galaxy-companion-fingerprint-overlay` (GTK4 layer-shell OVERLAY surface): draws white disc, fills the rest black with a circular hole |
| Framework forces global HBM | libfprint writes `fod_mode=1` to the panel backlight (`el721.c` `udfps_light`) |
| Panel aligns boost+mask to TE; HAL waits for it | Overlay waits for `wp_presentation` "frame presented", then signals `Presented`; only then does the driver raise HBM (`el721-touch-light.h`, `el721-ui-lease.h`) |
| Dim compensates the boost | Overlay darkens everything but the disc, tuned to the panel's FOD brightness (`/etc/gts9p-fingerprint-dim`, ~52% at level 615) with a black guard ring |
| FOD-aware touch event | kernel `stm_fts1ba90a.c` `fod_rect`/`fod_enable`/`fod_state`; libfprint programs the rect |
| Secure capture/match in TZ | `el721-qtee.c` (QSEE/QTEE); same TrustZone boundary |
| IPC SystemUI↔HAL | files in `/run/gts9u-fingerprint*` + the `FingerprintTarget1` D-Bus API on `galaxy-companion-hardware` |

On the KDE **lock screen** KWin shows only its greeter, so the overlay sends
`kde_lockscreen_overlay_v1` `allow(surface)` once it has its layer-shell role and
before the first buffer. Since kernel patches 0114-0129 the panel driver does the
darkening and the round light itself. See `docs/log/2026-12-25.md`.

## Samsung's icon / graphics assets (where they live)

The port draws a plain disc; Samsung's actual FOD **icon, pressed ripple and
lockscreen/AOD fingerprint graphics** are proprietary assets inside the firmware
(`SAMFW.COM_SM-X810_..._X810XXS6FZL2_fac.zip`, present in `~/Desktop/x810-fp`).
They are drawables/animations in **SystemUI** and Samsung's biometric-UI package:

- `system_ext/priv-app/SystemUI/SystemUI.apk` → `res/drawable*/` — names like
  `*fingerprint*`, `*fod*`, `*udfps*`, `*biometric*`. The selectable lockscreen
  "fingerprint animation effect" styles ship as a set here too.

Extraction chain (nothing touches the tablet; all on the laptop):
`unzip` the firmware zip → `AP_*.tar.md5` → `tar x` → `super.img.lz4` →
`lz4 -d` → `super.img` (sparse) → `simg2img` then `lpunpack` → `system_ext.img`
(ext4) → `debugfs`/mount read-only → pull `SystemUI.apk` → `apktool d` to decode
resources. Intermediates are tens of GB.

**Licensing:** these are Samsung-copyright assets — reference/personal use only;
they cannot ship in the Arch port. That is why the port renders its own disc. If
a nicer icon is wanted, draw an original one in the overlay's Cairo `_draw()`.

### Extracted 2026-12-25 — what Samsung actually ships (One UI 9, FZL2)

Pulled `SystemUI.apk` from `super.img` (system_ext, EROFS) of the FZL2 firmware.
Assets kept **outside the repo** (copyright) at `~/x810-fw-extract/samsung-fod-assets/`.
The FOD UI is **vector + Lottie**, no rasters. Relevant files:

- `res/raw/udfps_aod_fp.json` — fingerprint icon on Always-On Display, **white
  `#FFFFFF`**, 4 layers, 60 fps, ~6 s loop (the slow pulse under a sleeping screen).
- `res/raw/udfps_lockscreen_fp.json` — fingerprint icon on the lock screen,
  **green `#B7F29F`**, 1 layer, 46 frames.
- `res/drawable/ic_fingerprint.xml`, `ic_kg_fingerprint.xml` — static vector
  fingerprint glyphs (keyguard one tinted the same green).
- `res/layout/udfps_{touch_overlay,keyguard_view,enroll_view,aod_lock_icon}.xml`
  — the AOSP-lineage UDFPS overlay view hierarchy.
- `res/raw/fingerprint_dialogue_*_lottie.json` + `biometricprompt_sfps_*` — the
  BiometricPrompt (in-app auth) animations; palette `#474747` grey, `#A8DAB5`
  success-green, `#D3E3FD` accent-blue (Material, not the FOD disc).

**Colour summary (answers "what colour is the illumination"):**
- The **illumination** that lights the finger for the optical capture is **white**
  at high brightness (all sub-pixels on = max photon flux; AOD icon is white, and
  the physics needs ~600–900 nits). This is a brightness/HBM command
  (`ss_brightness_dcs … candela: … hbm:1`), not a tinted asset.
- The **"press here" indicator** is tinted: **green `#B7F29F` on the lock screen**,
  **white on AOD**. Green is the long-standing optical-FOD choice (OLED has the
  most/brightest green sub-pixels; good ridge contrast).
