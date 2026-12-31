# Weaver: questions to the secure element, and the slot tests

`gts9p-weaver-probe` talks to the Weaver applet of the K250A secure element
through the HwVault trusted app. Stages 2 and 4 of `docs/ENCRYPTION-PLAN.md`;
the layouts are from `docs/ENCRYPTION-PIN-BUILD.md`, sections 3 and 5.

| Command | ID | |
|---|---|---|
| `KV2_INIT` | `0x277b` | the trusted app's session with the element |
| `KV2_GET_APP_INFO` | `0x2778` | only with `select`: channel 1, type 0; selects the applet |
| `WEAVER_GET_CONFIG` | `0x2726` | slots, key size, value size |
| `WEAVER_GET_THROTTLE_TIME` | `0x2730` | the wait pending now; no slot, no key |
| `KV2_DEINIT` | `0x277c` | ends the session |
| write | `0x2767` | slots 15 and 14 only; overwrites, needs no key |
| read | `0x2766` | slots 15 and 14 only; a wrong key is a counted guess |
| `WEAVER_UPDATE` | `0x2729` | only after the same run saw a wait pending |
| `SET_MIGRATION_DATA` | `0x2769` | only state 1 for slot 15 or 14: one item of 16 state bytes, the others zero |

The trusted app's name table calls the read and the write
`KV1_ENHANCED_WEAVER_READ` / `_WRITE`. They are its only ones; for `0x2727` /
`0x2728` it has no handler (seen on the tablet: status 1000).

A slot has a state in the trusted app's memory, unset after each start.
Without one the write answers 100000 and the read 100007 (seen on the
tablet). `0x2769` sets it. With state 1 the first write also stores a record
(number 8) in the element's credential store, where the fingerprint's
credentials are, and later reads load the state from that record. The owner
has accepted that write (2026-12-29); nothing we may send removes the record.

Slot 14 is for tests. Slot 15 is the boot PIN's (owner, 2026-12-30): the
same read and write, with the key made from the PIN and the secret that
opens the encrypted root. The seed sends the states of all 16 slots, every
one but its own as zero, and the write after it stores them: a value set in
one slot leaves the other without its state. So nothing is written to slot
14 either while slot 15 holds the PIN's value (`CLAUDE.md`).

That is its whole allowlist (`CLAUDE.md`, "Weaver"). `weaver_send()` refuses
everything else, `check-weaver-commands` refuses to let anything else be
compiled, and `test-guard` tries the guard with every command and many slots
before the tool is linked. The fingerprint driver's allowlist is a different
one and is not touched.

Modes: none (config and wait), `select`, `throttle` (the wait only),
`write SLOT KEYFILE VALUEFILE`, `read SLOT KEYFILE [VALUEFILE]` (then the
wait), `write-read ...`, `update` (wait, update, wait),
`seed-write-read SLOT KEYFILE VALUEFILE` (a pending wait is served first,
in the same session and as `wait` serves it, and nothing more is sent if it
is not over in time: exit code 6; then state 1 for the slot; the write
only if the seed was answered with status 0 and without a message to the
element; the read only if the write was answered with status 0; exit code 3,
4 or 5 says where it stopped or that the value differs),
`seed-read SLOT KEYFILE [VALUEFILE]` (state 1 for the slot, then the read:
for tests of a slot whose state another slot's write has taken), `wait` (one session
kept open, the wait asked for every 5 s until it is 0, at most 330 s or
`WEAVER_WAIT_SECONDS` from the environment; the element's wait does not run
down between sessions and starts over with each new one, so a wait has to be
served in one) and `wait-read SLOT
KEYFILE [VALUEFILE]` (the same, then the read; no read if the wait is not 0).
The files hold 1 to
32 raw bytes; a value read is compared with VALUEFILE and never printed. Each
answer ends with the number of messages the trusted app's log shows going to
the element: a read can be answered from the trusted app's memory.

`serve SLOT OUTFILE` is the early boot's dialogue for the boot PIN
(`packages/gts9p-early-boot/init`): one session for as long as the tablet
asks for its PIN, since a wait is served only inside one. Keys come as
lines of hexadecimal digits on standard input; the answers are the lines
`wait SECONDS`, `ready`, `open` (the value is then in OUTFILE, which must
not exist beforehand), `wrong COUNT SECONDS`, `throttled COUNT SECONDS` and
`error WORD` on standard output. No read is sent while the element reports
a wait; any input during a wait ends the session. In this mode nothing of
the trusted app's log is printed, and neither key nor value anywhere but
the request and OUTFILE. It sends the commands of the other modes, no new
one; `test-guard` also tries what it takes a line and an answer for.

Build: `UPSTREAM=... QTEE=... ./build.sh`, with the tree of a
`gts9p-fingerprint` package build (see the script).

Run, on the tablet, as root. The rules in `CLAUDE.md` say when: a test that
writes or reads a slot runs only while the root has no boot PIN.

- the fingerprint start must have run (the trusted app is loaded);
  for stage 5 only, `WEAVER_HWVAULT_DIR=<the tablet's firmware directory>`
  makes the tool load the trusted app itself when the start has not run
  (a boot with the fingerprint service kept off); the app is unloaded
  again when the tool ends (seen on the tablet);
- keep fprintd from starting meanwhile (`systemctl mask --runtime fprintd`,
  unmask afterwards);
- the element takes one `KV2_INIT` per power-on: `modprobe -r
  gts9p_k250a_power`, `modprobe gts9p_k250a_power` right before;
- one mode per run.
