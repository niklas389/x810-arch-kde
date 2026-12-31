# What the bootloader allows

Can the unlock warning or the bootloader's logo be changed? Can the bootloader be
locked again with keys of our own? **No, to both.** The answers come from reading
Samsung's firmware for the SM-X810 (One UI 7 `X810XXS5CYG1`, One UI 9
`X810XXS6FZL2`) on a computer. Nothing was tried on the tablet.

On this tablet only `abl` is from One UI 7; the other parts came with One UI 9
([SAFETY.md](SAFETY.md)).

## The unlock warning and the logo

- Both are pictures in the partition `imagefv`, next to those of Download Mode.
- `imagefv` carries a Samsung signature from the same root as `abl` and
  TrustZone, and the boot configuration lists it as the same type of image. So
  it is most likely checked at every start, and only Samsung can sign a new one.
- Unlocking does not help: it switches off the verification of Android's
  partitions, not that of the bootloader's own.
- The code that does the check was not found. Assume the worst: a changed
  `imagefv` could leave a tablet that neither starts nor has a Download Mode.

**Never write `imagefv`.**

What can be changed is everything from the kernel on: how long the logo stays,
and the splash after it.

## Locking it again with our own keys

The hope was a verified start, and encryption without a PIN. It does not work:

- **No way to store a key.** Qualcomm's code for a user's key is still in `abl`,
  but nothing ever stores one. There is no command and no partition for it.
- **Samsung checks a second signature.** At every start `abl` checks Samsung's own
  signature on `vbmeta`, `boot`, `init_boot`, `vendor_boot` and `recovery`, with a
  key built into it. On a locked tablet an image without it is refused.
- **There may be no way back.** One UI 8 and later cannot be unlocked. Getting out
  of a locked state would need Samsung's full package, which brings that newer
  `abl`.

**Never lock the bootloader** while anything but Samsung's software is installed.

## What follows for the encryption

While unlocked, `abl` reports the same state to TrustZone whatever system is
started. A key that the hardware releases by itself would therefore go to every
system, also one that a thief installs. So the encryption needs something the
owner enters: [ENCRYPTION-PIN-ANALYSIS.md](ENCRYPTION-PIN-ANALYSIS.md).
