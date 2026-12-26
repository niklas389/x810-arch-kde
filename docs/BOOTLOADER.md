# What the bootloader allows

Can the unlock warning or the bootloader's logo be changed, and can the
bootloader be locked again with own keys? Three times no. From reading
Samsung's firmware files for the SM-X810 (One UI 7 `X810XXS5CYG1`, One UI 9
`X810XXS6FZL2`) on a computer, 2026-12-26. Nothing was tried on the tablet.

## The unlock warning and the logo
- Both are pictures in the partition `imagefv`, together with the Download Mode
  screens. `abl` shows them.
- `imagefv` carries a Samsung signature (ECDSA P-384) from the same root as
  `abl` and TrustZone, and the boot configuration (`xbl_config`) lists it as the
  same type of image as `abl`. So it is most likely checked at every start; a
  changed picture breaks the signature, and only Samsung can make a new one.
- Unlocking does not help. It switches off Android's verification (`boot`,
  `vendor_boot`, `super` and so on), not that of the bootloader's own parts.
- Open: the code that does the check was not found, so whether a changed
  `imagefv` stops the start or only loses the picture is unknown. Assume the
  worst: a tablet that does not start and has no Download Mode.

**Never write `imagefv`** (docs/SAFETY.md).

## Locking again with own keys
- `abl` accepts Samsung's built-in key, or a key stored in its own device data.
  No way to store one was found: no `avb_custom_key`, no command, no
  partition for it.
- While unlocked, `abl` skips the verification; that is why Linux starts, and
  why the warning appears. While locked, only Samsung's images start.
- Unlocking again may be impossible afterwards: One UI 8 and later removed it.

**Never lock the bootloader** while anything but Samsung's software is
installed.

## What can be changed
Everything from the kernel on: how long the logo stays, and the boot splash
after it (`packages/linux-gts9p`, `packages/gts9p-device`).

## This tablet
Only `abl` is from One UI 7; the other parts came with One UI 9
(docs/SAFETY.md). The pictures in both versions are the same, except for one
Download Mode warning.
