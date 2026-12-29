# Disk encryption + boot PIN — rationale

Companion to `docs/ENCRYPTION-PIN-BUILD.md`. That doc is the *how*; this one is
the *why it is Tier C* and the honest security ceiling. The reverse-engineering
evidence (the TA function/address map, dispatch table, decompiled read/write
paths) is **not** in the repo — it is build-irrelevant and kept in the off-repo
analysis note with the firmware.

From laptop RE; the interface has since been confirmed on the tablet with test
keys (2026-12-29, `docs/log/2026-12-29.md`).

> This reverses an earlier decision. The release decision (2026-12-25)
> was encryption with **no** password at boot. A boot-time PIN pad is the
> opposite — a secret entered at every boot. That is a deliberate change of
> goal, recorded here.

---

## 1. Why Tier C, and what it costs

A short PIN is only worth having if wrong guesses are **throttled in hardware**.
Three ways to encrypt this tablet:

| Tier | What | Hardware throttle | Effort |
|---|---|---|---|
| A | Encrypt `/home`, open at first login | no | small |
| B | Boot-time PIN pad → whole root, **software** key | no | large |
| C | Same pad, key gated by **Weaver** (as Android) | **yes** | very large |

Tier A and B have no hardware retry limit, so a 6-digit PIN on a copied disk is
brute-forceable offline — argon2id raises the per-guess cost but doesn't cap the
guesses. Only **Weaver** caps them: the failure counter and back-off live inside
the K250A secure element, so they can't be reset by copying the disk, rebooting,
or booting another OS — and that holds **even with the bootloader unlocked**,
because nothing in it depends on the (fixed, public) verified-boot root of trust.
That independence is the whole reason Weaver, unlike a keymaster-wrapped key,
makes a short PIN safe against someone holding the hardware.

The cost is a full early-boot TEE + element + PIN-pad environment (the pad exists,
the element's part does not: `docs/ENCRYPTION-PLAN.md`, stage 5), plus a one-time provisioning write. That write
is a plain, reversible slot operation; the device-encrypted build also creates one
persistent credential (record 8) in the element, separate from the fingerprint's
credentials — a persistent but non-destructive write, under the owner's allowlist
and approval (BUILD §5.3, §9).

## 2. The honest ceiling — evil-maid

The bootloader is unlocked and cannot be relocked (`docs/BOOTLOADER.md`), and the
early boot (`init_boot`, `vendor_boot`) is plaintext. Nothing cryptographically verifies the
unlock UI at boot. So an attacker who takes the tablet, tampers the pad to record
the PIN, and returns it can later capture the PIN — no boot-PIN scheme on an
unlocked bootloader fixes this. A boot PIN therefore protects **data at rest on a
device taken once** (lost/stolen, powered off), **not** a device an attacker can
handle and give back. dm-verity doesn't fix it without a trusted
boot root we don't have. State this to the owner plainly; it is the ceiling of
any scheme here, Weaver or not.

This is why the key model (BUILD §1) keeps a 32-byte high-entropy `secret` as the
actual LUKS key and an always-present offline **recovery passphrase** — the PIN's
only job is to gate the element, and the data survives any element failure.

## 3. What the analysis settled

The analysis confirmed the interface in BUILD §2–§6 and corrected earlier drafts on
three points a builder could otherwise re-assume wrongly:

- **The live read/write are the command ids BUILD §2 lists, not the older pair some
  references name** — only the ids in §2 are handled; the older ones return
  command-not-found. Confirmed on-device.
- **A provisioned slot's value is device-bound and encrypted at rest**, done by the
  TA itself and transparent to the caller — the round-trip still takes only `wkey`
  and `secret`, with no extra inputs supplied by the client.
- **A fresh slot is unseeded and both calls fail until it is seeded** — expected for
  a tablet whose One UI was reset with no screen lock ever set; the store is
  otherwise intact (the fingerprint's credentials read back). The build seeds the
  state itself rather than reproduce One UI's setup, and the first write creates the
  persistent credential and moves the slot to its encrypted state (BUILD §5).

The caller gate is enforced by the TA at session open and is already satisfied by
the owner's client; a Linux client reuses that session setup (BUILD §6). Building to
these command ids with a transparent round-trip is building exactly what One UI's
own stack does. The detailed mechanism behind all of this is in the off-repo
analysis note.
