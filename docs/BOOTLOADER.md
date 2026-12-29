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

### Fourth look, 2026-12-28: the `abl` (CYG1) decompiled on the laptop
Question: lock again for a verified start and for disk encryption that needs
no password at boot. Still no. Read from the code, nothing tried on the tablet:
- Qualcomm's code for a user's key is still there: a locked tablet whose
  `vbmeta` is signed with the key in the device data would get the state
  "yellow" and start after a 5 s warning. But nothing in `abl` ever stores
  such a key; the only code that writes the field empties it.
- The device data is read and written through a firmware service, not
  directly. The `devinfo` partition saved on 2026-12-23 says "locked, never
  unlocked" although the tablet was unlocked then, so the copy that counts
  probably lies in protected storage that Linux cannot write.
- Even with a key, Samsung's own check stands in the way. At every start
  `abl` checks Samsung's second signature (`SignerVer02`, behind the image)
  on `vbmeta`, `boot`, `recovery`, `vendor_boot`, `init_boot` and one more,
  with a key built into `abl`. An image without it counts as a custom binary;
  on a locked tablet that ends in "Custom Binary(...) Blocked By OEM Lock".
  The check does not ask what Android's verification said.
- Locked with Samsung's own images, this mix (One UI 7 `abl`, One UI 9 rest)
  would at best start One UI; getting out again means Samsung's full package,
  which brings the One UI 9 `abl` that cannot be unlocked (docs/SAFETY.md).
- While unlocked, `abl` tells the keymaster the same root of trust for every
  image (a hash of the lock state, not of a key). So a key kept by the
  keymaster or the UFS key hardware is released to any system started on this
  tablet, also one flashed by a thief in Download Mode. It protects only
  against reading the storage chip outside the tablet.

What remains for encryption: a secret the owner enters. See
docs/ENCRYPTION-PLAN.md.

## What can be changed
Everything from the kernel on: how long the logo stays, and the boot splash
after it (`packages/linux-gts9p`, `packages/gts9p-device`).

## This tablet
Only `abl` is from One UI 7; the other parts came with One UI 9
(docs/SAFETY.md). The pictures in both versions are the same, except for one
Download Mode warning.
