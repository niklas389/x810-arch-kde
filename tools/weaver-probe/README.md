# Weaver: questions to the secure element, and the slot tests

`gts9p-weaver-probe` talks to the Weaver applet of the K250A secure element
through the HwVault trusted app. Stages 2 and 4 of `docs/ENCRYPTION-PLAN.md`;
the layouts are from sections 8, 11 and 13 of
`docs/ENCRYPTION-PIN-ANALYSIS.md`.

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

The trusted app's name table calls the read and the write
`KV1_ENHANCED_WEAVER_READ` / `_WRITE`. They are its only ones and take a raw
slot, key and value; for `0x2727` / `0x2728` it has no handler (seen on the
tablet: status 1000; section 14 of the analysis).

That is its whole allowlist (`CLAUDE.md`, "Weaver"). `weaver_send()` refuses
everything else, `check-weaver-commands` refuses to let anything else be
compiled, and `test-guard` tries the guard with every command and many slots
before the tool is linked. The fingerprint driver's allowlist is a different
one and is not touched.

Modes: none (config and wait), `select`, `throttle` (the wait only),
`write SLOT KEYFILE VALUEFILE`, `read SLOT KEYFILE [VALUEFILE]` (then the
wait), `write-read ...`, `update` (wait, update, wait). The files hold 1 to
32 raw bytes; a value read is compared with VALUEFILE and never printed. Each
answer ends with the number of messages the trusted app's log shows going to
the element: a read can be answered from the trusted app's memory.

Build: `UPSTREAM=... QTEE=... ./build.sh`, with the tree of a
`gts9p-fingerprint` package build (see the script).

Run, on the tablet, as root, with the owner's yes each time:

- the fingerprint start must have run (the trusted app is loaded);
- keep fprintd from starting meanwhile (`systemctl mask --runtime fprintd`,
  unmask afterwards);
- the element takes one `KV2_INIT` per power-on: `modprobe -r
  gts9p_k250a_power`, `modprobe gts9p_k250a_power` right before;
- one mode per run.
