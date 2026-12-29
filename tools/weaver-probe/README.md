# Weaver: read-only questions to the secure element

`gts9p-weaver-probe` asks the Weaver applet of the K250A secure element two
things, through the HwVault trusted app: how many slots it has and how long
keys and values are, and the longest wait it imposes after wrong guesses.
Stage 2 of `docs/ENCRYPTION-PLAN.md`; the layouts are from sections 8 and 11
of `docs/ENCRYPTION-PIN-ANALYSIS.md`.

| Command | ID | |
|---|---|---|
| `KV2_INIT` | `0x277b` | the trusted app's session with the element |
| `KV2_GET_APP_INFO` | `0x2778` | only with `select`: channel 1, type 0; selects the applet |
| `WEAVER_GET_CONFIG` | `0x2726` | slots, key size, value size |
| `WEAVER_GET_THROTTLE_TIME` | `0x2730` | the longest wait; no slot, no key |
| `KV2_DEINIT` | `0x277c` | ends the session |

That is its whole allowlist (`CLAUDE.md`, "Weaver"). It reads no slot, writes
none and sends no key. `weaver_send()` refuses every other command, and
`check-weaver-commands` refuses to let anything else be compiled. The
fingerprint driver's allowlist is a different one and is not touched.

Build: `UPSTREAM=... QTEE=... ./build.sh`, with the tree of a
`gts9p-fingerprint` package build (see the script).

Run, on the tablet, as root, with the owner's yes each time:

- the fingerprint start must have run (the trusted app is loaded);
- keep fprintd from starting meanwhile (`systemctl mask --runtime fprintd`,
  unmask afterwards);
- the element takes one `KV2_INIT` per power-on: `modprobe -r
  gts9p_k250a_power`, `modprobe gts9p_k250a_power` right before;
- `gts9p-weaver-probe`, and only if the applet says that none is selected,
  once more (after another rail cycle) as `gts9p-weaver-probe select`.
