# Why the PIN goes through the secure element

The reasons behind the design in [ENCRYPTION-PLAN.md](ENCRYPTION-PLAN.md), and
where its protection ends. The interface itself is described in
[ENCRYPTION-PIN-BUILD.md](ENCRYPTION-PIN-BUILD.md).

## A short PIN needs a limit that cannot be copied

Three ways to encrypt the tablet were compared:

| | Way | Limits guessing? | Effort |
|---|---|---|---|
| A | Encrypt `/home` only, open it at the login | No | Small |
| B | A PIN at the start for the whole system, with a key made from the PIN | No | Large |
| C | The same, but the secure element gives out the key (as on Android) | **Yes** | Very large |

With A and B, someone who copies the storage can try PINs on a computer for as
long as they like. A slow function such as argon2id makes each try cost more,
but a million PINs of six digits stay within reach.

With C the count of wrong tries and the wait are kept in the element. Copying the
storage, restarting or starting another system does not reset them. This holds
with an unlocked bootloader too, because nothing in it depends on which system
was started. A key that TrustZone hands out by itself would not have this
property: on this tablet, every system that is started would get it.

So C was built. It costs an early boot of our own, with a number pad and access
to the secure element, and one lasting record in the element.

## What it does not protect against

The bootloader is unlocked and stays so ([BOOTLOADER.md](BOOTLOADER.md)), and
the software that asks for the PIN is not encrypted or verified. Someone who
takes the tablet, changes that software and returns it can record the PIN the
next time it is typed. No PIN at the start prevents this without a verified
boot.

The encryption therefore protects a tablet that is lost or stolen once, while
switched off. It does not protect one that was in someone else's hands and came
back.

This is also why the volume's key is a random secret and not made from the PIN,
and why there is always a recovery key: if the element fails, the data is still
there.

## What the analysis of Samsung's software settled

- Which commands read and write on this firmware. Some sources name two older
  ones, which it does not know.
- That a slot's value is encrypted for this device by the trusted app itself.
  The client passes only key and value.
- That a slot without a state is no fault. It is what a tablet has on which
  Android never had a screen lock.

An earlier decision (2026-12-25) was encryption without any password at the
start. It was given up for the reason above: without something the owner enters,
the encryption would protect nothing on this tablet.
