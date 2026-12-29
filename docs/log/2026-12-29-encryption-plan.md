# 2026-12-29: how the encryption plan came about

The plan as it grew over that day, kept for its reasoning. It contradicts itself
where the tablet corrected it, and its "never" lists are older than the rule in
CLAUDE.md, which alone counts. What holds now is in
[ENCRYPTION-PLAN.md](../ENCRYPTION-PLAN.md).

## Encrypted system with a PIN at boot: review and plan

2026-12-29. A review of docs/ENCRYPTION-PIN-ANALYSIS.md and
docs/ENCRYPTION-PIN-BUILD.md (another session's laptop analysis) against this
repository, and a plan in stages. Nothing here has been built or run; nothing
was sent to the tablet's secure element. Every stage that touches the tablet
names what the owner has to allow first.

The aim: the whole system encrypted, opened at boot with a short PIN on the
screen, wrong guesses limited by the secure element (Weaver), as Android does
it; a long recovery passphrase as the second key.

## Review: what holds

- The order of the tiers, and that a key the hardware releases by itself is
  worth nothing on an unlocked tablet.
- A short PIN is only safe with a limit on guesses that the thief cannot
  reset, and the secure element is the only place for one here.
- The recovery passphrase comes first, is tested, and is never left out.
- The limit of all of it: someone who has the tablet twice can change `boot`
  or `vendor_boot` in between and catch the PIN. It protects a tablet that is
  lost or stolen while off. A sleeping tablet has its key in memory.

## Review: what is different from the documents

1. **No helper partition is needed.** `init_boot` is 8 MiB, but `vendor_boot`
   is 96 MiB with 0.3 MiB used, and its ramdisk already reaches the kernel
   together with `init_boot`'s (the Bluetooth firmware travels that way). The
   early-boot programs can go there. Not known: how large a ramdisk `abl`
   accepts; to be tried with a padded one.
2. **Touch and panel need no modules.** `TOUCHSCREEN_STM_FTS1BA90A`, the pen
   and the panel driver are built in, as are `DRM_SIMPLEDRM` and the
   bootloader's framebuffer. Only the TEE side is modules (`qcomtee`,
   `qcom_spss`, `spss_utils`).
3. **The 32 s are ours.** The secure transport is ready 32 s after boot
   because our timer starts it at 25 s (STATUS, 2026-12-25); the bring-up
   itself took about 6 s. How long it takes from an initial ramdisk is not
   known, but it is not half a minute by nature.
4. **"Read each slot's status" is not read-only.** The command map has no
   status command. A Weaver read with a wrong key is a failed guess and
   counts in the element. Truly read-only are only `WEAVER_GET_CONFIG` and
   the timeout query. The documents also mix two things under `0x2730`
   (`GET_THROTTLE_TIME` in the table, "max timeout" in the text; the max
   timeout is its own APDU, `81 E1`): which command reaches which is open.
5. **The claim everything rests on is an inference.** "The failure counter
   and the waiting time live in the element" is read from strings; the TA
   also keeps a "slot cache" that a right key resets. A thief with this
   tablet can load the same TA and send *any* command, also the ones we
   forbid ourselves. So Tier C is only worth building if all of this is
   true, and none of it is shown yet:
   - the counter survives power-off, a TA reload and another system;
   - no command gives a slot's value or resets its counter without the key
     (to check: `WEAVER_INIT 0x2725`, `WEAVER_UPDATE 0x2729`, the migration
     pair `0x2768/0x2769`, `KV2_INIT/DEINIT`);
   - the schedule is strict enough for the PIN length wanted.
   An overwrite by a thief (`WEAVER_WRITE` needs no key) only destroys the
   secret; the recovery passphrase covers that.
6. **Request layouts must be certain before a write-class command is sent.**
   The tag numbers marked "(confirm)" cannot be confirmed by trying them on
   the element. They have to come out of the decompiled parsers.
7. **The recovery passphrase needs a full keyboard at boot**, not only a
   PIN pad.
8. **A cheaper variant the documents do not have:** Weaver at the login
   screen instead of in the initial ramdisk. The system partition stays
   readable, the home directory (and what else is private) is opened after a
   normal boot, when the TEE is up anyway. It needs none of stage 5. It
   leaves Wi-Fi passwords, fingerprint templates and logs to be moved or
   left readable. A fallback if stage 5 fails, not the aim.

## The rule that stands in the way

CLAUDE.md and docs/FINGERPRINT-TODO.md: only the allowlisted read-only
commands may ever be sent to HwVault; `0x2728` is on the never-send list by
number; every unlisted command counts as forbidden. `WEAVER_READ` and
`WEAVER_WRITE` are not read-only. So stages 2 and 4 cannot start by a "yes"
in a conversation alone: the owner changes the rule in both files first, in
their own words, command by command. The fingerprint package's allowlist
patch and `check-hwvault-commands` stay as they are; a Weaver tool gets its
own list and its own checker of the same kind.

Never, in any stage: `0x277E`, any firmware update, any factory reset, any
credential or root-of-trust write, the enhanced writes and migration,
relocking the bootloader (the list in docs/ENCRYPTION-PIN-BUILD.md, section
7, stands).

## Stages

Each stage ends with a decision; the early ones are useful even if the later
ones are never done.

**1. Laptop: close the open questions in the TA.** No tablet.
- The exact request and reply layouts of `0x2726`, `0x2727`, `0x2728`,
  `0x2730` from their parsers; which command sends `81 E1`.
- Where the failure counter is kept and what the "slot cache" is.
- Whether any command returns a value or clears a counter without the key.
- What `KV2_INIT`/`KV2_DEINIT` and the fingerprint's use of the same session
  do to Weaver, and the other way round.
- Result: a go or no-go for stage 2, written into the analysis document.

**2. Tablet: two read-only questions to the element.**
Needs: the owner adds `WEAVER_GET_CONFIG 0x2726` and the timeout query to
the rule. A small probe tool with its own allowlist sends `KV2_INIT`, those
two, `KV2_DEINIT`. Answers: may Linux talk to Weaver at all; slots, sizes,
longest wait. Then the fingerprint is checked to work as before.

**3. Encrypted root with a passphrase at boot (no secure element).**
The base for everything after, and the recovery path for good.
- An early-boot environment in `vendor_boot`'s ramdisk: `cryptsetup`, an
  on-screen keyboard and PIN pad on the framebuffer (`unl0kr`, packaged by
  us; not in Arch's repositories), the busybox `init` extended.
- Kernel: nothing for dm-crypt. `CRYPTO_USER_API_SKCIPHER` built in or
  loaded early if `cryptsetup` needs it for the chosen cipher.
- Developed without touching the installed system: the new `init` asks for
  the passphrase of a small test volume (a file or a USB stick), opens it,
  and then starts the unencrypted root as today. Each try is a write of
  `vendor_boot` (and `init_boot` if `init` changes): asked for each time.
- Shown here: picture and touch before root, the ramdisk size `abl` takes,
  time added to the boot, the keyboard on this panel.
- Then the root partition itself. Not in the installer: TWRP would need its
  own `cryptsetup` and a way to type. The partition is encrypted in place
  at a start of the tablet (`gts9p-encrypt-root` in the early boot, asked
  for by `/var/lib/gts9p-arch/encrypt-root`), the same for a fresh install
  and one in use; the passphrase chosen there is the recovery passphrase.
  Swap, when `super` becomes swap, with a fresh key each boot.
- Still to do in this stage (owner, 2026-12-29: the process belongs in the UI
  later, the console text is very small): the minutes of encrypting, and the
  messages around it, in the
  keyboard's own look (a message and a bar drawn with the same library,
  fed from `cryptsetup --progress-json`) instead of console text; until
  then at least a larger console font in the next kernel build
  (`FONT_TER16x32`).
  The same screens fall under the OLED rule of stage 5: console text
  standing for the minutes of an encryption is what it forbids.
- Before the partition is encrypted (owner, 2026-12-29: measure the speed
  first, to compare with the encrypted disk later): the
  same measurements on the plain root, kept in docs/STATUS.md, and run
  again afterwards: reading and writing a large file past the page cache,
  small random reads and writes, the time of a boot, `cryptsetup
  benchmark` for what the processor does with the cipher.
  Taken 2026-12-29 with `tools/disk-bench.py`, twice: the first showed
  the storage held at 307 MB/s by a clock (fixed in kernel r53), the
  second is the baseline to compare with: 1164 MB/s written, 1210 read,
  12350 and 6396 small random reads and writes a second
  (docs/STATUS.md). `cryptsetup benchmark` needs a module the kernel
  package does not ship; `openssl` gives 5 GB/s for AES-XTS on one core.
  Owner, the same day: the other findings of that evening's sweep are
  fixed before the partition is encrypted.
- This stage can be released alone (long passphrase at boot).

**4. Weaver in the running system.** The first write-class commands.
Needs: stage 1 says go, stage 2 worked, the owner adds `WEAVER_READ 0x2727`
and `WEAVER_WRITE 0x2728` to the rule, and a backup of what matters exists.
- A slot other than the low ones Android will have used is written with a
  test key and a random value, read back, and overwritten at the end.
- The test that decides Tier C: wrong keys on our own slot; the counter and
  the wait read after a reboot, after a TA reload, and from a second system
  started from a stick. How the wait grows.
- Fingerprint checked after each step.
- If the limit can be reset or is too soft: stop. Stage 3 with a long
  passphrase is then the end state, and the cheaper variant (point 8 of the
  review) falls with it.

**5. The TEE and the secure element before root.**
- `qcomtee`, SPSS and the TA with its firmware in the ramdisk; the Weaver
  client; argon2id for PIN to key, the salt in the ramdisk.
- `init`: pad, PIN, key, Weaver read, secret, `cryptsetup open`; the wait
  shown when the element asks for one; "use the recovery passphrase" always
  offered, and used by itself when the TEE does not come up in time.
- Measured: seconds until the pad can answer.
- The panel is an OLED (owner, 2026-12-29: burn-in has to be avoided, in long
  waits after a wrong PIN and during long encryption or decryption).
  Nothing on these screens may stand still and bright for minutes. For
  every screen that can last: the pad while nobody types, the wait after
  wrong PINs (up to 13.5 minutes seen, and it has to be served with the
  tablet on), and the minutes of encrypting or decrypting in stage 3.
  What that means: low brightness from the start; after a short time
  without a touch the panel goes off, and a touch or the power button
  brings it back (the wait and the work go on meanwhile); what is shown
  during a long wait is dim, small, and moves to another place every so
  often; no white backgrounds.

**6. Provisioning and release.**
- Order as in docs/ENCRYPTION-PIN-BUILD.md, section 4: recovery key slot
  first and tested, then the slot, then the second key slot, then cold
  boots with both.
- Changing the PIN, and what to do after a lockout, in the Companion.
- A new install ZIP; the install erases the tablet.
- The enhanced path only after all of this, and only if a read-only probe
  shows the TA derives keys for us.

## Questions for whoever reads Samsung's files

Beyond stage 1's list. All of it laptop only; none of it is needed for
stage 3. Sources: the trusted app in `device/fingerprint-research/`, and
Android's `vendor` partition inside the backup of `super`
(`device/before-android-removal-2026-12-25/super.img.zst`).

1. **How One UI itself used Weaver on this tablet.** Samsung's Weaver
   service in `vendor` (the HAL that Android's lock screen talks to): which
   HwVault commands it sends for "get config", "read" and "write", in which
   order, with which commands before them in a session (`WEAVER_INIT`,
   `KV2_INIT`, an authsecret), and whether this model used the legacy or the
   enhanced pair. A sequence that is known to work is worth more than one
   put together from the parsers.
2. **What the Weaver path needs running.** For a legacy read and write:
   does the trusted app need SPSS/SPU, another trusted app (keymaster), or
   a helper on the Linux side (a storage or time listener that qcomtee's
   supplicant would have to serve)? This decides how much has to be up
   before the root file system in stage 5.
3. **Does a Weaver command make the trusted app store anything** outside
   the secure element: in RPMB or in files through a Linux-side listener,
   and where? Before root there is no place for such files, and `persist`
   must never be written.
4. **Is there a count of wrong guesses after which something is erased**,
   in the trusted app or asked of the element by it (a slot wipe, a reset),
   as opposed to only a longer wait? And what Samsung's service does when
   the wait is reported.
5. **What the allowlisted read-only answers say about Weaver.** The layout
   of the replies to `KV2_GET_INFO 0x2775` and `KV2_GET_APP_INFO 0x2778`:
   do they name the Weaver applet, its version or state? Those two may be
   sent today, so this would be the first fact from the tablet itself.

## What the answers change (2026-12-29)

The answers are sections 8 and 9 of docs/ENCRYPTION-PIN-ANALYSIS.md; they
are the other session's reading of Samsung's files, not checked by me.

- Stage 2 can go ahead once the rule allows its two commands:
  `WEAVER_GET_CONFIG 0x2726` and `0x2730`, which is the global
  longest-wait query and takes no slot and no key.
- One UI used the **enhanced** pair (`0x2766`/`0x2767`) on this tablet,
  never the legacy read and write. The legacy pair is what this plan builds
  on (it needs neither SPU nor an authsecret nor files outside the
  element), but nobody has seen it run here. So stage 4 begins with one
  legacy write and read on a slot nothing depends on, and stops there if
  that does not work as the parsers say.
  A second question back, because this tablet did migrate under One UI:
  what do `WEAVER_MIGRATION 0x2768` and `SET_MIGRATED 0x2769` leave behind,
  and where (trusted app, element, or only hermesd's flag files)? Does the
  legacy read or write check it, or act differently on a slot that holds an
  enhanced value? If legacy is closed after migration, this plan's stages
  4 to 6 have to be built on the enhanced pair, with all it needs.
- Wrong guesses only lengthen the wait; nothing is erased by them, in the
  trusted app or in Samsung's service.
- Whether the element keeps its count across power-off and whether a
  command without the key resets it is still only answered on the tablet
  (stage 4), as before.
- `KV2_GET_APP_INFO 0x2778`, on today's allowlist, selects the Weaver
  applet and returns 256 bytes of its own.

Both questions back are answered (section 10 there):

- The legacy read and write check no migration state; that state is kept
  per slot (in the element's credential store, and in the service's flag
  files), with no switch that closes legacy. So: only a slot Android never
  used. Whether the applet itself refuses the legacy commands on a tablet
  that has migrated is not in the trusted app; the first step of stage 4
  shows it, as planned.
- `KV2_GET_APP_INFO` sends one SELECT of the Weaver applet and fetches its
  information; it shares only that SELECT with `WEAVER_INIT`, not the
  commit (`81 DF`) that follows there. It writes no slot and touches no
  count, so it can be the first question to the element about Weaver, under
  the rule as it stands. Still open for it: the request's two numbers
  (channel, type) and where they go in the request. It needs the owner's
  yes like every step on the tablet that talks to the trusted app, and the
  fingerprint service out of the way while it runs.

## Before the first question to the element (owner, 2026-12-29: chip first)

The owner decided to test the path to the secure element before the root
partition is encrypted. The first step is `KV2_GET_APP_INFO 0x2778` with
`tools/fingerprint-probe` (it sends a command and prints the reply's
items), under the allowlist as it stands. What has to be known from
Samsung's files before it is sent:

For `KV2_GET_APP_INFO 0x2778`:
1. The request. Does the handler read items besides the command number?
   Which tags and types, what do they mean, what did Samsung's client pass
   as (channel, type)? Which values give the Weaver applet's information,
   and which values must not be sent because they reach something else?
2. The order. `KV2_INIT` before and `KV2_DEINIT` after, as the probe does
   for its other commands, or neither?
3. The reply. Where the status is, what it is when the applet is missing or
   cannot be selected, and whether anything is known about the 256 bytes
   (does Samsung's client read fields out of them, or log them?).
4. Next to the fingerprint service. After the Weaver applet was selected,
   does the fingerprint path select its own applet again before each of
   its commands, or does it count on the selection staying? This decides
   whether the service only has to be stopped while the probe runs or also
   restarted afterwards, and later whether an unlock at boot can leave the
   element in a state the fingerprint service does not expect.

For stage 2 (`WEAVER_GET_CONFIG 0x2726`, `0x2730`; sent only once the rule
allows them, asked now so that it is one round):
5. Do these two handlers, and `WEAVER_READ 0x2727`, go through the bring-up
   that ends in the applet's commit (`81 DF`, `grdg_updateWeaver`), as
   `WEAVER_INIT` does, or do they only select? If a query sends `81 DF`:
   what is known about it, and did One UI send it at every unlock?
6. The reply's exact tags: the configuration's (the analysis has
   `0x020000..`), and the status or result of both.
7. Do they need `WEAVER_INIT 0x2725` or `KV2_INIT` sent first to answer?

For stage 4, not needed yet:
8. Which slots One UI used (how its service picks a slot number), so that
   the first write goes to one it never touched.

Done on the tablet, 2026-12-29: the applet answered (status 0, its
256-byte item with a version of its own; docs/STATUS.md). The questions of
this section are answered in section 11 of the analysis.

Stage 2 done on the tablet, 2026-12-29 (rule in CLAUDE.md, tool
`tools/weaver-probe`): 16 slots, 32-byte keys, 32-byte values; the throttle
query answers 0. Both queries select the applet themselves and send no
commit (docs/STATUS.md). Next is stage 4, the first commands that change a
slot; before it:

What the analysis says after these runs (its sections 12 and 13, and the
reworked docs/ENCRYPTION-PIN-BUILD.md; read 2026-12-29, not checked by me):

- The throttle query's number is a wait pending now. The query, read and
  write handlers select the applet themselves (as the tablet showed).
- **Nothing commits a write.** The commit `81 DF` is sent only by
  `WEAVER_INIT 0x2725` and `WEAVER_UPDATE 0x2729`; neither the trusted app's
  write path nor One UI's service followed a write with it. So write,
  restart, read back is expected to pass; if it does not, stop.
- **`WEAVER_UPDATE` is the open danger (the analysis's G9).** It carries no
  slot, no key and no data, the trusted app clears its own "throttled" flag
  after it, and One UI sent it from its read handler. What the element does
  on it is not in any file. If it shortens or clears a pending wait, anyone
  holding the tablet can clear the wait between guesses (the bootloader is
  open, the trusted app answers any system), and a short PIN is worth
  nothing. Only the tablet can say.
- The read path asks the trusted app's own memory first
  (`wv_get_cached_value`) and may answer "still throttled, wait N" without
  asking the element. Each read's answer therefore has to be read together
  with the trusted app's log lines in it: was a message sent to the element
  or not. That memory is gone when the trusted app is reloaded; what counts
  is the element's answer.
- A write needs no key and is a plain overwrite. It destroys the value, so
  it opens nothing; but whether it resets a count or a wait is not known.
- Not answered: what a read of a never-written slot answers; whether count
  and wait are per slot or for all sixteen; which of `0x010000CB` and
  `0x010000CD` is the result and which the count.

Two more ways around the wait that stage 4 has to try, mine, not from the
analysis: a correct read of a second slot the holder wrote themselves (if
the wait or the count is shared, that could reset it), and a keyless write
to another slot while a wait is pending.

**Stage 4, the order I propose.** One slot (15) holds a random test key and
value that protect nothing; a second (14) is needed for one test only.

1. Write slot 15, read it with the right key, in one session. Shows whether
   the element takes the legacy pair at all on this migrated tablet, and
   which tag is which.
2. Restart; read again with the right key. Shows that a write lasts.
3. Wrong keys on slot 15, one per session, count and wait read after each,
   stopping at the first wait that is not zero and at six guesses at most.
   Whether the element ever locks a slot for good is not known: slot 15
   may be lost by this, and if the count is shared, all of Weaver.
4. With a wait pending, one question per raised wait: is it still there
   after the trusted app's memory is gone (rail cycled, app reloaded); after
   a restart; after `WEAVER_UPDATE` (G9); after a correct read of slot 14;
   after a keyless write to slot 14. And once: does a wait run down while
   the element's rail is off (it has no clock of its own; the analysis
   guesses that `81 DF` may be how the host moves its time on, which would
   be the dangerous reading of G9 by design).
5. The right key after the wait has passed: value back, count reset.
6. At the end both slots overwritten with new random bytes.

If any of 4 lets the wait go: stop. Stage 3 with a long passphrase is then
the end state.

**Needed first, from the owner** (the Weaver rule names commands one by
one): `WEAVER_WRITE 0x2728` and `WEAVER_READ 0x2727` for slots 15 and 14
only; `WEAVER_UPDATE 0x2729` for the G9 test only, sent only while a wait is
pending on our own slot. Still never: `WEAVER_INIT 0x2725`, the enhanced
pair, migration.

**First try, 2026-12-29: refused by the trusted app.** The rule now names
the three commands (CLAUDE.md), the tool has them. Step 1 sent, after
`KV2_INIT`:

    [0x2728][payload 88] [0x010000CC][15] [0x020000C8][32][key] [0x020000C9][32][value]
    [0x2727][payload 48] [0x010000CC][15] [0x020000C8][32][key]

Both came back with status item `0x01000001` = 1000 and one log line, "ret 0,
cmd ret 1000": no handler line, no `KV_processing_init`, no message to the
element. The wait query right after reached the element and answered 0.
Nothing was written and nothing counted. I sent no second layout.

Questions for whoever reads Samsung's files, before the next try:

1. What is status 1000 in the trusted app, and which check in
   `swd_weaver_write` / `swd_weaver_read` (or before them) returns it
   without a log line?
2. For each of the two: every item its parser asks for, with tag, type,
   order if order matters, and the lengths it accepts. Is anything needed
   beyond slot, key and value (a length of the value to read, an owner or
   user item, a flag)? Does the parser take items by tag or by position?
3. Is there a condition before the parser: a flag that only `WEAVER_INIT`
   sets, the SPU up, a migrated state, the caller? (The wait query's log
   says "weaver is already activated".)
4. Do `0x2727` / `0x2728` reach `swd_weaver_read` / `_write` in this
   build's dispatcher at all, or a stub? Compared with how `0x2766` /
   `0x2767` are dispatched.
5. With the answers: the two requests above, corrected byte for byte.

**The answer (analysis, section 14; read 2026-12-29, not checked by me):
the numbers were wrong, not the request.** This trusted app has no handler
for `0x2727` / `0x2728` at all; 1000 is its dispatcher's "no such command".
The handlers that the analysis has described all along as the read and the
write (`swd_weaver_read`, `swd_weaver_write`: raw slot, key, value, straight
to the element) are registered at **`0x2766` and `0x2767`**, the numbers
the name table calls `KV1_ENHANCED_WEAVER_READ` / `_WRITE`. No key is
derived and nothing is sealed inside them; what One UI added on top, it
added in its own service before the call. So there is one read and one
write, the pair One UI used, and "legacy or enhanced" is no longer a
question for the tablet.

Checked on the tablet, read-only (2026-12-29): the trusted app the
fingerprint start loads is file for file the One UI 9 one the analysis read
(nine parts, same checksums), not the One UI 7 one.

What that asks of the owner: the Weaver rule names `0x2727` / `0x2728`,
which do nothing here, and forbids `0x2766` / `0x2767` as "the enhanced
pair". Sending the corrected requests needs the rule to name `0x2766` and
`0x2767` instead (slots 15 and 14 only, as before). Nothing with these
numbers is built before that.

What a first run with them can meet, all visible in the answer and none
of them reaching past slot 15:

- a flag in the trusted app's memory (`DAT_001f7478`, set only by a command
  `0x2735` that nothing of ours sends): if set, a write only drops the
  cached entry and answers 1002, and a read answers from memory;
- a check of the caller per command in the dispatcher, not looked at yet:
  it may refuse our client;
- the element refusing the write.

Questions back, none of them in the way of the first write and read:

1. Section 14's list of registered numbers has no `0x2714` / `0x2715`
   (nor `0x2774`, `0x277D`), yet the fingerprint start sends the first two
   to this very file on every boot and they answer. Is the list complete?
2. Sections 13 and 14 disagree about `0x2729` and `0x2725`: 13 has update
   as one shot at `0x10de80` and init as the same thing three times at
   `0x10de84`; 14 has update at `0x10de84` and init as a stub that
   returns 0. Which is it, and does an update send `81 DF` once or three
   times? Needed before the G9 test, not before.
3. The caller check: what does it compare, and do `0x2726` / `0x2730`
   (which our client is allowed) go through the same check as `0x2766` /
   `0x2767`?
4. Which tags the read's answer carries on each path (element, memory).

**Second try, 2026-12-29: the handlers ran, and they are not raw.** The
owner changed the rule to `0x2766` / `0x2767`; the same two requests went
out with these numbers.

- Write: status 100000; log `kv_enhanced_weaver_write:704 Something wrong`,
  `swd_weaver_write: weaver_write ret (100000)`; no message to the element.
- Read: status 100007; three messages to the element (37 bytes out and 2
  back, 21 out and 34 back, 130 out and 2 back), then
  `grdg_getCredential:379 unexpected SW (6A83)`,
  `kv_enhanced_weaver_read:515 Get cred failed`.

So section 14 is wrong where it matters: `swd_weaver_read` / `_write` at
these numbers go through `kv_enhanced_weaver_read` / `_write`, and the read
starts by fetching a stored credential from the element, which for slot 15
does not exist. That is the enhanced path of the analysis's sections 6, 7
and 10 (a record per slot kept as a credential, keys derived in the trusted
app), not a raw read. The Weaver applet was not asked anything by either
command; nothing was written and no guess counted. What I told the owner
before the run, that nothing reaches past slot 15, was wrong: the read went
to the credential store. It only asked, and was told "not there".

**I stop sending `0x2766` / `0x2767` here.** A write that worked would,
by the look of the read, store a credential in the same store that holds
the fingerprint's. What it stores, under which index, and what it needs
first is not known, and the analysis has now described this code wrongly
three times (who selects the applet, which numbers have handlers, what the
handlers do). Before any further command that is not read-only:

1. `kv_enhanced_weaver_write`: the check at its line 704 that answers
   100000 before anything goes to the element; everything it needs
   (authsecret, SPU, a migration record, items); and then every message
   it sends to the element, in order, applet by applet: what it puts into
   the credential store, under which index, and whether those indices can
   meet the fingerprint's (0, 1, 11).
2. `kv_enhanced_weaver_read`: which credential `grdg_getCredential` asks
   for (index from the slot?), from which applet, what the record is, and
   what follows when it is found, down to the Weaver read `81 CB` and the
   key that goes into it.
3. Is there any command at all that reaches `grdg_readWeaver` /
   `grdg_writeWeaver` with the caller's own key (the callers the analysis
   lists: one for read, two for write)?
4. What 100000 and 100007 are.
5. Where section 14's "raw slot, key, value; no derivation" came from,
   when the tablet's log names `kv_enhanced_weaver_*` inside these very
   handlers.

What this does to the plan: a short PIN held by Weaver now needs the
enhanced path, which means writes to the credential store and probably
commands the rules name as never to be sent. Unless the answers show a
plain way, stage 3 (the long passphrase, built and waiting) is the end
state, and Weaver stays a question on paper.

**The documents were rewritten (read 2026-12-29, midday; not checked by
me).** Both are new texts: the analysis has four sections now, the build
guide ten. The section numbers used above (6, 7, 10 to 14) are those of the
earlier versions, which are gone. What the new texts say to the questions
above, set against the tablet's log:

- Question 4, in part: 100007 is `0x186a7`, the trusted app's answer for "the
  credential is not there" (analysis, section 4, migration state). That
  fits the read's log line for line (`6A83`, `Get cred failed`).
- Question 2: the credential is number 8 in the fingerprint's applet
  (SECURE_NVM). It is one record for all 16 slots, their "migration state",
  not a record per slot. So what I wrote above, "for slot 15 does not
  exist", is too narrow: the record does not exist at all.
- Question 5: the "raw" claim came from a scan that missed an indirect
  call. The new text says a slot's state decides: plain, or encrypted with
  a key derived in the trusted app, the caller seeing plain bytes either
  way.
- Questions 1 and 3 are not answered: nothing on the check that answers
  100000, and no command that reaches the plain Weaver read or write
  without the state record.

**The new build guide is wrong about this tablet in the one point that
decides it.** Section 5 says credential 8 "is present" because One UI
already migrated, and that if it were absent, reads fail with "Get cred
failed". The tablet's read failed with exactly that. So here credential 8
is absent. (Why is not known: never created, or gone with Android.) The
guide's status line, "no write has ever been sent", is also out of date:
the write request of the second try went to the trusted app and was
refused with 100000 before anything reached the element. My guess for
100000, not from the documents: the state bytes are zero after start, are
never loaded because the record is missing, and zero is none of the
states 1 to 4.

**What follows.** The same section says of credential 8: "Don't design as
if it can be re-created by us; it can't, safely." By the guide's own
account the only things that write it are the migration commands
`0x2768` / `0x2769` (never to be sent, and they stay so) and the first
write to a slot in state 1, which puts a record into the applet that holds
the fingerprint's credentials. Neither is a test with a throw-away slot.
So on this tablet, under the rules as they are, the short PIN held by
Weaver is closed, and I do not propose to open it: it would mean a write
to the fingerprint's applet on the word of an analysis that has now been
wrong about this tablet four times. Stage 3, the long passphrase, is the
end state. Section 8 of the guide still proposes "a throwaway write on
slot 14/15 and observe" (G10, G11); that was done, and the result is
above.

Left for the other session, if the owner wants the question kept open on
paper: what makes the write answer 100000 without a message to the
element; and whether anything but the migration commands and a state-1
write ever creates credential 8.

**Both answered (documents of 12:58, read 2026-12-29; not checked by me).**
Analysis 3.1 and section 4, build guide 5 and 5.1:

- The write's 100000: the write looks at the slot's state byte; the bytes
  are zero after the trusted app starts and are filled only from
  credential 8; zero is none of the states 1 to 4, so the write falls to
  its default, "Something wrong", and returns before it selects the
  applet. My guess above was right. That the write got this far also
  shows the result cache (`0x2735`) was off; with it on the answer would
  have been 1002.
- What creates credential 8: only the migration commands `0x2768` /
  `0x2769`, or a write to a slot already in state 1 or 2. The read has a
  branch of its own that would set every slot to state 1 when the record
  is missing, but the loader turns "missing" into 100007 before the read
  sees it, so that branch never runs. Nothing on the Weaver list can
  create the record.

Two things in the new text that the tablet's records do not bear out:

- "Both fail before any message reaches the element." True for the write.
  The read sent three messages (above); that is how it learned the record
  is missing. They went to the credential applet, none to Weaver.
- "Consistent with the element's credential store having been cleared
  when One UI was removed." The store was not cleared: the fingerprint's
  credentials were read back after the factory reset (STATUS, first start
  of the fingerprint services) and the boot service still reports its
  secure cache verified. Only record 8 is missing. Whether One UI ever
  made it on this tablet, or its reset removed just that one, is not
  known.

(Both were corrected in the documents of 13:04: the read's three messages
are now named, select of the credential applet, a nonce, the request for
record 8; and the store is called intact but for record 8.)

What of this is measured and what is read from the code: the tablet's log
shows that the read asks the element for a credential, is told `6A83`
(not found) and stops, and that the write stops with "Something wrong"
without a message. That the credential is number 8, that the states come
from it, and that read and write would work once it exists, is the other
session's reading of the trusted app; the log names no number, and nobody
has seen these commands work on this tablet.

Why the record is missing (owner, 2026-12-29): before this project the
owner ran a factory reset from Android, which removes the screen lock; One
UI was started and used after that, for the development here, but no
screen lock was ever set again. With what the tablet shows (the
fingerprint's credentials there, record 8 not) the likely story is: the
reset removed record 8 with the old screen lock, and One UI makes it
again only when a screen lock is set, not at its first start. Inferred,
not measured. It also means that way 1 below would need a screen lock set
in One UI, not just one start.

**The guide's three ways on (5.1), as I see them.**

1. Start One UI once so that it makes the record again. One UI is gone:
   `userdata` is 256 MiB, the storage is Linux's. It would mean undoing
   the release install and flashing stock images, and the stock package
   for this tablet in the owner's downloads carries the One UI 9
   bootloader that must never be flashed. And since it is not known that
   One UI made the record the first time, it is not known that it would
   now (it may need a screen lock set there, or more). Not proposed.
2. Do without Weaver. That is stage 3, the long passphrase, built and
   waiting. The guide calls it tier B; with a long passphrase instead of a
   short PIN its weakness (no limit on guesses) does not matter.
3. Write record 8 ourselves. A write into the applet that holds the
   fingerprint's credentials, with commands on the never-send list. The
   guide says the build must not attempt it; so do the rules; so do I.

So stage 4 ends here: nothing more is sent, and the answer for this
tablet is 2. `0x2766` / `0x2767` stay in the Weaver rule (owner, 2026-12-29:
they stay); as the tablet stands they answer 100007 and
100000 and nothing else.

**A new way on in the documents (analysis of 13:51, guide of 15:09; read
2026-12-29, not checked by me): seed the state ourselves.** The guide now
says `SET_MIGRATION_DATA 0x2769` only sets the 16 state bytes in the
trusted app's memory (one item, tag `0x020000CF`, 16 bytes) and sends
nothing to the element. With slot 15 set to a state first, write and read
are said to work without One UI. Two modes:

- State 4, "raw": write and read go to Weaver slot 15 as they are.
  Nothing is stored anywhere else. The state is gone with every start, so
  each start seeds again (one command).
- State 1, "device-encrypted", which the guide calls the owner's choice:
  the first write puts record 8 into the fingerprint's applet (inside
  `0x2767`, no command of its own), turns the slot to state 3 and stores
  the value encrypted with a key derived in the trusted app. Later starts
  need only the read.

What I hold against it, before anything is sent:

1. The same documents, two hours earlier, said the opposite of the one
   claim everything rests on. 12:58: "`0x2768`/`0x2769` are forbidden
   (they write cred #8 into the fingerprint applet)", and 5.1 said no
   allowlisted or safe way exists. 15:09: the handler of `0x2769` "writes
   only that RAM and touches no applet". Neither text says why the
   earlier one was wrong, and the evidence has been moved out of the
   repo, so I cannot even read the argument. This would be the fifth
   correction on this code; the other four were found by the tablet. If
   this one is wrong, the tablet finds it by a record written into the
   fingerprint's applet.
2. `0x2769` is on the never-send lists (CLAUDE.md, FINGERPRINT-TODO).
   Only the owner can take it off, by name, to me; the guide saying the
   owner chose a path is not that.
3. The state-1 mode writes into the fingerprint's applet on purpose. The
   record cannot be removed again with anything we may send. What a
   stored record 8 does to the fingerprint service's restore, and how
   much room the applet has, is not known.
4. What the encrypted mode buys here is small: the guess limit is the
   element's in both modes, and the derived key protects only against
   someone reading the element's memory directly.

If the owner wants to go on, the order I would take: first the answer to
point 1 (what exactly the handler of `0x2769` sends and stores, and why
the earlier text said otherwise); then the raw mode only, slot 15, test
key: `0x2769` with byte 15 = 4, stop if the log shows any message to the
element after it; then write, read, compare. The guard would allow
`0x2769` only with one 16-byte item, all bytes zero but byte 14 or 15,
and only the value 4. The state-1 mode, if ever, after that and as a
decision of its own.

**The owner's choice, and whether the documents are enough (2026-12-29,
documents of 15:21).** The owner chose the device-encrypted mode (state 1,
record 8), and had the internals of Samsung's code taken out of the two
documents: no more looking into the trusted app than the build needs.

What the documents still do not say is why `0x2769` went from "writes
record 8" to "sets memory only"; they assert the second. With the owner's
choice that weighs less than I wrote above: this mode puts record 8 into
the store on purpose, so if `0x2769` did write it, the result would be
about what the next command does anyway. And a stock tablet with a screen
lock and an enrolled finger has record 8 and the fingerprint's
credentials side by side, made by this same trusted app; that is the
ordinary state, not an exotic one. I withdraw "I do not propose to open
it". What stays: the record is written into the store the fingerprint's
credentials live in, it cannot be removed with anything we may send, and
the account of this code has been wrong four times. The fingerprint's
credentials may be the tablet's own and not replaceable. The owner
decides that risk; I name it.

Is it buildable from the documents as they are, without more analysis?
Yes, as far as I can see. Everything the tool must send is there:
`0x2769` with one item `0x020000CF` of 16 bytes (byte 15 = 1), then the
write and the read the tool already has. What is left open are
behaviours, and each can be seen on the tablet with a test key instead of
read out of Samsung's code:

1. Does `0x2769` send anything to the element (the log counts messages)?
2. Do write and read round-trip, and does the read still work after a
   restart without seeding?
3. Is the fingerprint service's restore still clean afterwards (its own
   read-only check at boot)?
4. What a wrong key costs: the wait after 1, 2, 3 ... wrong reads, and
   whether a right read clears the count (G1). This decides whether a
   short PIN is worth anything; a weak limit would mean the long
   passphrase after all.
5. Whether `WEAVER_UPDATE 0x2729` clears a pending wait without the key
   (G9). If it does, the limit is worthless against someone with the
   tablet, and the answer is again the long passphrase.
6. Which of the two result items is the count.

After that the rest is this project's own engineering: the trusted
environment and the element before the root is mounted (stage 5), no
analysis of Samsung's code needed. Order of the tests as before: on the
plain root, with test keys, before anything depends on Weaver.

Needed from the owner before step 1, by name (the rule): `SET_MIGRATION_DATA
0x2769` on the Weaver list, limited in the guard to one 16-byte item,
all bytes zero but byte 15 (or 14), value 1 only; and the yes to the
first run, which includes record 8 being written by `0x2767`.

**Third try, 2026-12-29, 16:14: it works.** Owner: `SET_MIGRATION_DATA
0x2769` added to the rule by name, yes to the run and to record 8 being
stored. Tool: new mode `seed-write-read`, which stops after the seed
unless it is answered with status 0 and without a message to the element.

- Seed, state 1 for slot 15: status 0, nothing sent to the element. The
  guide's claim holds (point 1 of the six).
- Write: status 0; five messages to the element, the third a 243-byte one
  to the credential applet (the record), the fifth the Weaver write.
- Read with the same key: status 0, the value written, wait 0.
- No kernel message, no failed unit, fingerprint service active.

So record 8 is in the credential store now, and slot 15 holds a test
value. Of the six points, 1 and the first half of 2 are answered. Next,
each a run of its own with the owner's yes:

a. Restart the tablet; check the fingerprint start's own restore (point
   3); then a bare read of slot 15, no seed (second half of point 2).
   Done 2026-12-29, 16:16: the fingerprint start reports its secure
   cache verified as before; the bare read answers status 0 with the
   value written ("Get cred success" in the trusted app's log). Points 2
   and 3 are answered, 3 as far as it goes without an enrolled finger.
b. Wrong keys on slot 15: the wait after each, whether a right read
   clears the count, which result item counts (points 4 and 6). This
   lengthens the wait on slot 15 for real; how far to go is the owner's
   call.
c. With a wait pending: `WEAVER_UPDATE`, then the wait again (point 5).

**Wrong keys, 2026-12-29, 16:22 (b and c above; details in STATUS).**

- The count is item `0x010000CB`, the result `0x010000CD` (0, 2 wrong
  key, 3 throttled). Point 6.
- A right read clears the count. Five wrong reads in a row bring a wait
  of 54000 (milliseconds by the guide). Point 4, first level only.
- `WEAVER_UPDATE` does not clear the wait. Point 5: the limit cannot be
  talked away with that command.
- The wait does not run down by the clock here. It lost 50 to 100 per
  run, and a run has the element in a session for a fraction of a second:
  it seems to count only while a session is open. Good against someone
  who cuts the power between guesses (the power was cut in every run and
  the wait stayed). But it means our boot code must keep the session open
  for the whole wait, or a user who mistypes five times never gets
  another try without the recovery passphrase.

What this is worth, if the waits do not grow: five guesses in 54 s is a
six-digit PIN's whole space in about 125 days of running the tablet, an
eight-digit one's in about 34 years. Whether the waits grow with the
count is the next thing to see.

Next, each needing the owner's yes: a mode of the tool that keeps one
session open and asks for the wait every few seconds until it is 0 (the
read-only query only, no new command), then a right read; then the
remaining four wrong reads of the ten, each waited out the same way, to
see the waits after the first. A slot or the applet stays throttled
meanwhile; the lock screen's fingerprint check is held off while a
session is open.

**The waits grow (2026-12-29, 16:32 to 16:39; details in STATUS).** With
one session kept open (tool mode `wait`) the wait runs down with the
clock, in milliseconds. Fifth failure in a row 54 s, sixth 4.5 min,
seventh 13.5 min; stopped there as agreed (over five minutes). I sent the
wrong reads before the right read, not after as I had written to the
owner: a right read clears the count, and four wrong reads after it would
have shown no wait at all.

What it is worth: the first seven guesses cost about 19 minutes of an
open session, and every further one at least 13.5 minutes if the waits
only stayed there. A six-digit PIN's whole space is then more than 25
years, a four-digit one's about three months; if the waits go on growing,
far more. Together with the two earlier results (`WEAVER_UPDATE` does not
clear the wait, cutting the power does not either) the limit is real.
Point 4 is answered as far as the seventh failure.

What it asks of the boot code (stage 5): after a refused PIN it must show
the wait and keep the session with the element open until it is over; a
restart does not shorten the wait, and with the session closed it does
not move at all.

Corrected the same day: a wait cannot be served in parts either. A new
session starts it from the full value again (810000 after 333 s of it had
been served in the session before). One unbroken session for the whole
wait, or it begins anew; a restart in the middle costs the time already
waited. The tool's `wait` takes a longer limit from the environment for
that.

Done that way at 17:09: one session of 845 s took the 810000 to 0, and the
right read after it gave the value back and set the failure count to 0.
So the whole cycle is seen on the tablet: wrong PINs, growing waits, a
wait served in one session, the right PIN clearing the count.

**Where the two documents and this project's rules disagree** (written against the
earlier versions of the two documents; the rules in
CLAUDE.md are the owner's and stand; the documents are the other session's):

- BUILD, stages 1 and 2, section 5's last line and 7.9 speak of extending
  the fingerprint probe or `el721-qtee.c` and of the fingerprint's three
  lists. The owner's Weaver rule says the opposite: only
  `tools/weaver-probe`, its own three places.
- BUILD 7.8 and 7.10: no write and no lockout test before the root is
  encrypted with a tested recovery passphrase and a backup. That is right
  for the slot that will hold the real secret. For a throw-away slot it is
  the wrong way round: nothing depends on Weaver now, the root is plain
  and can be reinstalled, so a surprise costs least before encryption. The
  owner decides the order.
- BUILD, stage 3 describes a helper partition and an 8 MiB `init_boot`.
  What is built is different (tools in `vendor_boot`'s ramdisk, stage 3
  above).
- ANALYSIS 11.7 says a second run with an explicit select "changed
  nothing". There was no second run; it was not needed. Section 12 names
  `tools/fingerprint-probe` for all of it; the config and throttle queries
  were sent by `tools/weaver-probe` in a run of their own.

## Stage 5, first look (2026-12-29)

Stage 4 is done (docs/STATUS.md). The owner agreed to the order: the
element before root first, with the root still plain; encrypting
`linuxroot` after the boot tests, because an encrypted root stops every
restart at the prompt.

What the running system does to reach the trusted app today, read from
upstream's start (`ubuntu-gts9u-fingerprint-secure`, a Python script) and
measured on the tablet (read-only):

- It loads the secure processor's modules, starts two of Android's
  daemons from the tablet's own files under Android's linker, waits for
  the secure processor's applications, then starts upstream's owner
  program, which prepares the keymaster trusted app and loads `hwvault`.
  Started at 26.7 s, ready at 32.1 s: 5.4 s of its own.
- Sizes: the daemons and their libraries 34 MiB, the firmware directory
  24 MiB; `hwvault` alone 1.2 MB in 9 files; `qcomtee.ko` 21 kB, the
  element's power module 0.3 MB.
- The secure processor can be started once per boot ("expected one
  offline SPSS processor"; "full reboot required"). If the ramdisk had to
  start all of it, it would also have to hand it over to the system that
  follows, running.

So the first question of stage 5 is which of this Weaver needs: only the
trusted app and the element's rail (1.5 MB in the ramdisk, nothing to
hand over), or the whole start. Not known; the documents do not say, and
it is not for me to read out of the trusted app. It can be asked of the
tablet without building a ramdisk: one boot with the fingerprint start
kept off, the tool loading `hwvault` by itself (`WEAVER_HWVAULT_DIR`, new
in the tool; loading sends the trusted app nothing), then the read-only
`config`, then one read of slot 15 with the right key. If the trusted
app's key for the slot depends on what the start prepares, that read is
answered as a wrong key: one counted failure, cleared by the next right
read in a normal boot, and no wait before the fifth.

Run the same day (owner's yes; docs/STATUS.md): **the trusted app and the
rail are enough.** With the fingerprint start off and no secure processor
running, the tool loaded `hwvault` itself; the configuration query and
the read of slot 15 with the right key both answered as in a normal boot,
within a second. The trusted app is unloaded when the tool ends, so
nothing is handed over. After the next restart the fingerprint start came
up as before.

What stage 5's ramdisk needs for the element, then:
- `qcomtee` and the element's power module (both small; `qcomtee` loads
  by itself today);
- the nine `hwvault` files, 1.2 MB. They are Samsung's signed files and
  come from the tablet's own firmware partition, never from the repo. In
  the running system the provisioned copy lies on the root file system,
  which will be encrypted; the early boot has to read them from the
  firmware partition itself (mounted read-only), or the kernel install on
  the tablet has to put the tablet's copy into the ramdisk it writes.
  To decide when building.
- the Weaver client. Today that is `tools/weaver-probe`, the only sender
  the rule allows, with test slots only: the boot's own client and the
  real slot need the owner to extend the rule.

Still to see: the client's run and the fingerprint start after it in one
boot (the order a real boot has).

How the first early-boot build gets there (looked up 2026-12-29, nothing
built yet):
- The files: the firmware partition `apnhlos` (vfat, 150 MiB) has them as
  `image/hwvault.b00` to `.b08`, which is where upstream's provisioning
  copies them from. The kernel has vfat and its code pages built in, so
  `init` can mount the partition read-only and point the client at
  `image/` (`WEAVER_HWVAULT_DIR`); no copy in the ramdisk, nothing of
  Samsung's in a package.
- The modules: the ramdisk loads none today. `qcomtee` is `=m` (the
  fingerprint start loads it) and the element's power module is ours and
  built outside the tree. Either both go into the vendor ramdisk with
  `insmod`, or `qcomtee` becomes built in and only ours is carried.
- The client needs glib and the QTEE library beside it; the ramdisk
  already carries shared libraries for cryptsetup and the keyboard.
- First test, root still plain: mount, modules, rail, the read-only
  `config`; then, with the root mounted but before the switch to it, one
  read of slot 15 with the test key files that lie there. What it shows:
  whether the trusted environment answers that early, how many seconds it
  costs, and whether the fingerprint start after it in the same boot is
  as before.

## What I would decide now

- Start stage 1 (laptop only) and stage 3's early-boot work; neither needs a
  rule change, and both are needed whatever stage 4 shows.
- Decide on Weaver after stage 4's test, not before: until then it is not
  known whether the element's limit is worth a short PIN.
