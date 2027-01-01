# How the under-display fingerprint reader is lit

The reader (EgisTec EL721) is a small camera under the OLED. It sees a finger only
if the panel lights it from above, so the bright circle on the screen is not
decoration: it is the lamp. This page explains how Samsung does that and how this
system does it. Which commands the secure element may be sent is in
[FINGERPRINT-TODO.md](FINGERPRINT-TODO.md).

## The problem

The reader needs roughly 600 to 900 cd/m², more than the panel shows in normal
use. This panel can only be made that bright as a whole, not just at the reader.
So everything but the circle has to be darkened by as much as the panel gets
brighter. If the two changes are one frame apart, the whole screen flashes.

## How this system does it

| Step | Part |
|---|---|
| 1. A program asks for a finger: lock screen, `sudo`, Galaxy Companion | `fprintd` |
| 2. The target appears at the reader | `packages/gts9p-fingerprint-target` (Qt), also on the lock screen |
| 3. A touch inside the reader's rectangle is reported | Kernel, `stm_fts1ba90a` (`fod_rect`, `fod_enable`, `fod_state`) |
| 4. The driver switches the panel to its bright mode | `packages/gts9p-fingerprint`, through `fod_mode` of the backlight device |
| 5. The kernel darkens everything but the circle **in the same frame** | Kernel, `fod_dim` in the panel and display drivers |
| 6. The reader takes its picture, and TrustZone compares it | EL721 and Samsung's trusted app |
| 7. Brightness and picture go back, again in one frame | Kernel; at the latest after 15 s |

The fingerprint picture never reaches Linux. Step 5 used to be a dark layer drawn
by the desktop, which flashed at the start and end of every read, because a
desktop cannot match its frames to a panel command. The kernel can. How it works
is in the [patch series](../packages/linux-gts9p/patches/README.md).

- The rectangle of the reader on this tablet is `798 2535 953 2690` (left, top,
  right, bottom, in pixels of the panel in portrait).
- How much is darkened follows a curve that was fitted by eye on this tablet.
- On the lock screen, KWin shows other programs only if they ask for it
  (`kde_lockscreen_overlay_v1`); the target does.

## How Samsung does it

Read from a running One UI and from the published kernel source.

| Layer | What it does |
|---|---|
| SystemUI | Draws the icon and the bright circle, asks for the high brightness, fixes the refresh rate |
| Display composer | Puts a dark layer with a round hole over the picture |
| Panel driver | Sends the brightness command timed to the panel's refresh signal, so that it meets the frame with the dark layer |
| Touch controller | Knows the reader's rectangle and reports a touch in it as an event of its own, also with the screen off |
| Fingerprint service | Starts the reading once the bright frame is on the screen |
| TrustZone | Reads the sensor and compares |

The circle is white, because all colours together give the most light. Samsung's
icon over the reader is green on the lock screen and white on the always-on
display. Its graphics are Samsung's property and are neither used nor included
here; the target of this project is drawn from scratch.
