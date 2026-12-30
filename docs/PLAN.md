# Plan

The one list of what comes next, 2026-12-30. Where things stand:
[STATUS.md](STATUS.md). Rules for the tablet: [SAFETY.md](SAFETY.md), CLAUDE.md.

The first plan (inventory, boot chain, installer, first start, gaps in KDE, own
kernel, splash) is done; Android is gone.

## 1. Finish the kernel round

Restarts are free only while the root file system is not encrypted: afterwards
each one stops at the prompt. So everything that needs many restarts comes
first.

- [x] r56 (linux-gts9p 7.4.0-26): installed; the storage engine's clock follows
      the controller, 100 to 403 MHz.
- [x] Storage baseline on r56, not pinned and pinned to the middle and to the
      small cores: the table in [STATUS.md](STATUS.md).
- [x] The engine's clock after a sleep: off while the controller sleeps, then
      100 MHz idle and 403 MHz under load as before; 1.8 GB/s read.
- [x] Storage link at HS gear 5 (linux-gts9p 7.4.0-31, r57): about 2.0 GB/s
      sequential where gear 4 gave 1.3; the baseline in STATUS.md is r57's.
- [ ] Idle power with the screen on (about 2.55 W): the 60 Hz mode now
      runs the panel's own 60 Hz drive and saves 0.6 to 0.8 W (r60,
      Companion switch in 0.4.4). Next: the owner's look at r60's 60 Hz
      mode, also below 20 and above 400, and at the Companion's switch;
      the owner's answer on the three ways of sending the switch (the
      little flash at 100 and 400); then a refresh rate that follows a
      still picture, if the switch can be made invisible.
      The link and controller power-down of r58 works and saves under
      30 mW; a collapse of the whole display subsystem is not written
      and its saving is a guess.
- [x] The login screen after a wake by the power key (gts9p-device -23):
      works for the owner; the picture comes about 3 s after the press.
- [ ] Shorten those 3 s: gts9p-device -24 takes 0.6 s off the hook's part;
      the owner to try a real press. The rest is the kernel's resume and
      the panel's own power-on, not looked at.
- [x] `pd_ignore_unused` and `regulator_ignore_unused` dropped (linux-gts9p
      7.4.0-30): nothing changed, neither function nor idle power.
      `clk_ignore_unused` stays: without it everything worked, but the idle
      tablet drew 0.3 W more.

## 2. The secure element before the root file system

Stage 5 of [ENCRYPTION-PLAN.md](ENCRYPTION-PLAN.md), with the root still plain.

- [x] The owner's rule for the boot's own Weaver client (2026-12-30): slot 15
      is the PIN's, the sender stays the program built from
      `tools/weaver-probe`.
- [x] First build: firmware partition mounted read-only, modules, rail, the
      read-only configuration query; then one read of slot 15 with the test
      key. Seen on the tablet 1.8 s after the kernel's start: status 0, the
      value equal, both runs in 0.9 s.
- [x] The fingerprint start after it in the same boot is as before. At
      first it was not: the test removed `qcomtee` again and the second
      loading broke the fingerprint start for that boot. Since
      gts9p-early-boot -8 the module stays; seen with the read test and in
      every boot of the rehearsal.
- [x] The boot's own flow, in the virtual machine with a stand-in for the
      element (gts9p-early-boot -14, on the tablet as linux-gts9p -41):
      argon2id in the ramdisk, slot, salt and cost as a token in the LUKS
      header, the tool's mode `serve` (the value goes to a file in memory
      for `cryptsetup`, never printed), a wait served in one session, the
      recovery key taken at any time, a PIN set or changed at a start on
      request.
- [x] The same on the tablet (2026-12-30), with the self-test's volume, a
      PIN that protects nothing and answers from a file: a PIN set over
      slot 15's test value, opened by it at the next start, wrong PINs up
      to the wait of 54 s and through it, the count and the wait across a
      restart, another PIN set. The fingerprint start after each.
- [x] The owner at the keyboard: a PIN typed on the screen. Done on the
      root itself (2026-12-30); the test volume is removed.
- [ ] A finger after the root's PIN was set (the service is ready).
- [ ] Screens that last: the keyboard without touch and a wait of minutes
      still stand as they are drawn. Panel off after a while without touch,
      and a number pad instead of the keyboard for a PIN.
- [x] A way to take a PIN off again: `gts9p-encryption pin-off` removes
      the PIN's key slot and token with another key (seen on the tablet
      with a copy of the test volume). The element keeps the value until
      another PIN is set; the command says what that means for older
      copies of the header.
- [x] The request for a PIN from the running system: `gts9p-encryption
      pin`. No button in the Companion yet.
- [ ] Changing the PIN from the running system as well, not only at a
      start (owner, 2026-12-30). There the fingerprint service holds the
      trusted app, and the element takes one session per power-on: to be
      worked out.

## 3. Before encrypting

Gaps found in the review of 2026-12-29.

- [x] A way back that does not lie inside the encrypted volume. The earlier
      boot images are in `/var/lib/gts9p-kernel/previous`, out of reach when an
      early boot fails. `tools/twrp/restore-boot-set.sh` puts the boot set
      of a kernel package back from the laptop, with the tablet in
      recovery; written down in [ENCRYPTION-PLAN.md](ENCRYPTION-PLAN.md),
      tested with a stand-in for adb (`tools/twrp/test-restore.sh`).
- [x] The same rehearsed on the tablet (2026-12-30 03:26, with the owner's
      yes): into recovery by `systemctl reboot --reboot-argument=recovery`,
      `compare` (all four as in the package), `rewrite` of `init_boot` with
      what it held (copied to the laptop first, read back), the system
      started again.
- [x] A copy of the LUKS header: `gts9p-encryption header-backup FILE`
      (seen on the tablet with the test volume), and `status` says when the
      header has changed since the last one.
- [ ] Off the tablet with it after every change of the slots; each step of
      section 4 says so.
- [x] The requests come from a command, `gts9p-encryption encrypt` and
      `pin` (linux-gts9p -42, -43). `encrypt` wants the partition's name typed
      at a terminal: that is the owner's yes, and nothing else creates the
      request. No button in the Companion yet.
- [x] The notice "up to 40 minutes" is from before the storage fix: a 4 GiB
      file on the tablet took 18 s, 17 minutes for the partition at that
      rate; the notice says about 20.
- [x] A copy of the owner's data off the tablet: not needed (owner,
      2026-12-30: nothing on it yet that matters; should it be lost, so be
      it).

Fixes to the early start (`packages/gts9p-early-boot`):

All three are in gts9p-early-boot -7 (on the tablet as linux-gts9p -36), tried
in a virtual machine (`packages/gts9p-early-boot/test-vm`) and, the plain
start only, on the tablet.

- [x] `init` looks for the root's label before it looks at the partition, and by
      label again after opening. It should check `PARTLABEL=linuxroot` first and
      then use `/dev/mapper/root`, so that another file system with the same
      label cannot stand in.
- [x] `init` should accept the recovery key typed in upper case or without
      dashes; `cryptsetup` itself refuses both.
- [x] Refuse to encrypt on a low battery without a charger; nothing checks the
      battery today.

## 4. Encrypt, then the PIN

1. Encrypt in place with a temporary passphrase. **Done 2026-12-30** (the
   second request; the first was refused by the check, see the log).
2. The owner runs `systemd-cryptenroll --recovery-key` personally and writes the
   key down. **Done 2026-12-30** (key slot 1).
3. The storage controller's engine, before the keys are settled (a rewrite
   gives every slot a new number and the volume a new key):
   1. linux-gts9p 7.4.0-45 (kernel r62 with `dm-inlinecrypt`, early boot
      -16) on the tablet: `boot`, `init_boot`, `vendor_boot`; a start, still
      through dm-crypt. **Done 2026-12-30.**
   2. A sleep and wake with a test mapping open on `userdata`, then
      `userdata` put back as it was. **Done 2026-12-30.**
   3. The owner runs `sudo gts9p-encryption engine` (both keys, about half
      an hour) and restarts: the root through the engine. **Done
      2026-12-30**; the keys are in slots 2 (recovery) and 3 (passphrase).
   4. Storage speed, same script and cores as the baseline. **Done in the
      owner's session on the charger** (STATUS.md); the baseline's
      conditions (login screen, on battery) came with step 8.
4. Cold start with the recovery key alone. **Done 2026-12-30** (the owner).
5. The PIN in Weaver slot 15, as a further key slot; a start with it.
   **Done 2026-12-30** (the owner; key slot 0).
6. Remove the temporary passphrase **by its slot number**. **Done
   2026-12-30** (the owner; slot 3). `--wipe-slot=password` also removes
   other plain slots (seen on the laptop).
7. Header backup, off the tablet. **Done 2026-12-30** (in `device/` on the
   laptop; a second copy somewhere else is the owner's to make).
8. Storage speed again under the baseline's conditions: at the login
   screen, on battery, all three columns. **Done 2026-12-30** (STATUS.md).

## 5. Afterwards

- [ ] Recovery: the owner has seen faults in TWRP and would rather have a
      recovery based on LineageOS' in its place, as other systems for
      this tablet use (2026-12-30). Looked into on the web the same day
      (log): no such image exists for the SM-X810 by itself; it would be
      built from a community device tree, as a userdebug build (root
      shell over adb after a tap, unsigned ZIPs after a question, classic
      installer scripts still run; no `awk`, `sgdisk` or `zstd` in it).
      Nothing of it is tried. The owner's choice (2026-12-30): the
      OrangeFox build that the maintainer of that tree uses, first. It
      has TWRP's kernel and needs TWRP's three device-tree changes; it
      also writes its settings to `persist`, so the image to try is the
      variant that does not know `persist`, `efs` and `sec_efs` (log;
      prepared on the laptop, not flashed). Either way: the present TWRP image and its checksum
      kept at hand, a write of `recovery` only with a yes that names
      partition and file, and the way back shown on the new one before
      TWRP is given up.
- [ ] Findings of the security review of 2026-12-30 (log), in its order:
  - [x] No test PIN on the tablet while the root's lives (early boot
        -20, virtual machine): the self-test's volume gets no PIN and is
        not asked for by one while the root has a PIN token, the element
        test reads nothing then; `test-vm`'s element has the one record
        for all slots. Whether two slots can ever live side by side
        needs another seed rule, which is the owner's to give.
  - [x] The resume of an interrupted encryption repaired the header's
        records by itself (`cryptsetup repair`), the door that
        cryptsetup closed in 2022. Since early boot -20 (virtual machine
        and files) repair sees only a record that cryptsetup protected
        with its digest, nothing is ever decrypted, and a real power cut
        is still put right. Left over: two faults of cryptsetup's own
        at the very end of an encryption (log, 2026-12-30).
  - [x] A new PIN was written without asking for a pending wait first:
        the Weaver tool serves the wait before it writes (no new
        command; early boot -20, virtual machine with stand-ins; the
        tool's part unseen until the tablet has such a wait).
  - [x] Whether a right read of another slot clears slot 15's count of
        failures: it does not (tried on the tablet 2026-12-30 with test
        values, the PIN off): the count is the slot's own, and the wait
        cannot be gone round that way. The same test showed that a
        write to slot 14 takes slot 15's value away (its right key no
        longer matches and counts as a failure).
  - [x] The prompt (early boot -20, virtual machine): no power-off while
        a wait is pending; key popovers off; dates refused as PINs;
        eight digits recommended.
  - [ ] A check at each start in the running system that `boot`,
        `init_boot`, `vendor_boot`, `dtbo` are the package's and that
        `recovery` and the header's epoch are as last seen (shows the
        simple kind of tampering, not the careful kind).
  - [ ] Switch off after some hours asleep or locked (a wake timer): the
        key is in memory while the tablet sleeps.
  - [x] Kernel: `KEXEC_FILE` without `KEXEC_SIG` lets root start an
        unsigned kernel past the lockdown (read in the source): both
        kexec options and the crash-dump kernel are off in r63 (built,
        virtual machine; not on the tablet yet).
  - [ ] `lockdown=confidentiality` and `init_on_free=1` to be tried for
        what they break and cost.
  - [ ] `pin-off` leaves the old value in the element: the next start
        could overwrite slot 15 with random bytes (CLAUDE.md says what
        slot 15 carries: the owner's word first).
  - [ ] A root that must be encrypted: the early boot starts a plain
        `linuxroot` without a word today.
  - [ ] The self-test and the secure element test out of the early boot
        that is installed for good.
- [ ] The encryption in the Companion (owner, 2026-12-30): a page that
      offers to encrypt while the root is not encrypted, and afterwards
      shows and manages it: recovery key, PIN set and changed, the
      header's copy, what to do after a lockout. `gts9p-encryption` is
      what it calls; the yes for encrypting stays a person's. Settled by
      the review: the page never takes a PIN or a key. A PIN is changed
      by a request and typed at the next start on the early boot's own
      keyboard; what needs a key typed (PIN off, a recovery key, the
      rewrite) is shown as a command for a terminal. Being built.
- [ ] Encryption progress and long waits in the prompt's own look, dim and
      moving (OLED).
- [x] `super` is swap behind zswap (2026-12-30, log). Left: the game
      again; the start by itself; a copy of `device/super-kept/` and of
      the partition's image off the laptop; a whole installation from a
      ZIP with the kept copy.
- [ ] Games (log, 2026-12-30: the processor is the limit). Keeping the main
      thread on the fastest core made one game a quarter faster; no
      launcher for it unless a second game shows the same (the owner).
      ntsync comes with kernel r65: seen in use by Proton or not?
- [ ] GTK 4 draws with cairo since gts9p-device -27: look at the
      fingerprint target on the lock screen and at a Steam dialog.
- [ ] The fingerprint target as a Qt program (the owner's idea,
      2026-12-30): built and tested off the tablet, `gts9p-fingerprint-target`
      0.1.0-1, installed switched off. Left: the owner's yes to install it;
      a finger on the lock screen, at a Steam dialog and in both upright
      positions; the light's timing against the old one. Then it goes into
      `rootfs/packages.txt`, switched on, and `20-gts9p-gtk4.conf` of
      gts9p-device can go once the GTK one is no longer the fallback.
- [ ] Try Mesa's commit 8a494f248a70 (flushes lost between command buffers;
      its message is not in the release notes up to 26.3.3) against the
      broken blocks of GTK 4, with the scrolling list of switches.
- [ ] Report the broken blocks to Mesa (Turnip, Adreno 740): upstream's
      test shows them within seconds, still with 26.3.3. Mesa issue 15792
      (open) describes the like on Adreno 725 and 750: add ours there? The
      owner decides before anything is posted.
- [ ] The number pad at the start a little smaller (the owner; not urgent).
- [ ] `systemd-oomd` stays out for now (the owner, 2026-12-30).
- [ ] Heat: the CPU zones have no cooling device, only the hardware's
      limiter (it works: 88 to 89 degrees under full CPU load). A long
      load of CPU and graphics together has not been tried.
- [ ] A new install ZIP; the packing with the changes of 2026-12-28 has not run.
      A root encrypted at install gets the engine's layout from the start
      (early boot -16 does that); the rootfs image and `check-rootfs.sh`
      have not run with -45 yet.
- [ ] Standby drain (0.85 % per hour) and the 2.7 W of an idle screen.
- [ ] The stutter while scrolling: the blind comparison that was prepared.
- [ ] The display that stays dark after the first press of the power key at the
      login screen, and goes off again with the second.

## Upkeep

- [ ] A signed `[x810]` package repository, placed before Arch's in
      `pacman.conf`, so that an update keeps our patched `ffmpeg` and
      `networkmanager`. **Until then no full `pacman -Syu` on the tablet without
      reading the package list first**: it can replace both.
- [ ] `gts9p-pen-cursor` works with exactly one KWin version: rebuild it with
      every KWin update, also with a repository of our own. Without that the pen
      circle is gone and the cursor back.
- Updates of upstream: new RPM names and hashes in the PKGBUILDs,
  `tools/verify-upstream.sh`, rebuild, `rootfs/check-rootfs.sh`.
- The kernel follows mainline through GitHub Actions
  (`.github/workflows/kernel.yml`). `tools/bundle-kernel.sh` cannot run there
  while it takes the Bluetooth firmware from the last image build.
- Releases have no git tags, and r54 as installed matches no single commit.
  From now on: tag what is installed.
- A quick CI job for the static checks and the Companion's tests.

## Decisions

| Date | Decision |
|---|---|
| 2026-12-25 | First login after a boot takes the password; the finger works from then on |
| 2026-12-25 | Android goes with the release installation (done 2026-12-28) |
| 2026-12-25 | Vivid, the uncalibrated panel, stays the default for colours |
| 2026-12-28 | Firefox stays as it is, with software decoding where it wants it |
| 2026-12-28 | Plasma's automatic brightness replaces ours if it proves good |
| 2026-12-29 | Encrypted root with a PIN at boot; device-encrypted Weaver slot |
| 2026-12-29 | The secure element is brought up before root first, encryption after |
| 2026-12-29 | Slot 15 is the only slot used |
| 2026-12-29 | PIN of six digits or more |
| 2026-12-29 | Recovery key made by `systemd-cryptenroll` |
