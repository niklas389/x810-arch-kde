# Encryption

How to use the encryption: turning it on, the PIN, the recovery key, and what
to do when something goes wrong. How it works inside is in
[ENCRYPTION-PLAN.md](ENCRYPTION-PLAN.md).

## What it protects

The whole system is encrypted. Before it starts, the tablet asks for a PIN or
the recovery key.

| Situation | Protected? |
|---|---|
| Lost or stolen while switched off | Yes |
| Lost or stolen while on or asleep | Only by the lock screen: the key is in memory |
| Someone takes the tablet, changes its startup software and gives it back | No: the bootloader is unlocked, and the changed software could record the PIN |

A PIN can be short because the tablet's secure element slows down guessing.
After five wrong PINs in a row it makes you wait 54 seconds, then 4.5 minutes,
then 13.5 minutes. Restarting does not shorten the wait.

![The countdown after too many wrong PINs](images/startup-wait.png)

## Turning it on

You need a charger and about 20 minutes. Your files stay in place, but back up
anything that matters first.

1. Run `sudo gts9p-encryption encrypt`, confirm, and restart. Or use the
   Encryption page of Galaxy Companion.
2. At the start, choose a temporary passphrase. The tablet encrypts its
   storage and then starts. If it is interrupted, it goes on at the next
   start (tested in a virtual machine only).
3. Create the recovery key and **write it down**. It is shown only once:

       sudo systemd-cryptenroll --recovery-key /dev/disk/by-partlabel/linuxroot

4. Restart once and open the tablet with the recovery key, to be sure that it
   works.
5. Run `sudo gts9p-encryption pin` and restart. Open the tablet as before; it
   then asks for the new PIN twice.
6. Remove the temporary passphrase. First list the keys:

       sudo cryptsetup luksDump /dev/disk/by-partlabel/linuxroot

   Each entry under "Tokens" names the key slot of the recovery key or the
   PIN. The slot under "Keyslots" that no token names is the passphrase.
   Remove only that one; you are asked for another key, such as the recovery
   key:

       sudo cryptsetup luksKillSlot /dev/disk/by-partlabel/linuxroot NUMBER

7. Back up the header as described below.

![The progress while the storage is encrypted](images/startup-encrypting.png)

<sub>Photographed in a virtual machine with a very small storage.</sub>

## The PIN

- Six digits or more. Eight are better, and no date: at one try every 13.5
  minutes, all dates can be tried within a year.
- To change it, choose "Change boot PIN" in Galaxy Companion or run
  `sudo gts9p-encryption pin`, then restart. The PIN is only ever typed at the
  start, where no other software is running.
- To remove it, run `sudo gts9p-encryption pin-off`. This asks for the
  recovery key.

## The recovery key

It opens the tablet when the PIN is forgotten, during a wait, or if the secure
element fails. Type it in the same field as the PIN, using "Full keyboard".
Capital letters and missing dashes are accepted.

Without the PIN and the recovery key, **the data is lost**.

## The header backup

The header is a small area of the storage that holds the keys in protected
form. If it is damaged, nothing opens the storage any more.

    sudo gts9p-encryption header-backup FILE

- Move the file off the tablet and store it as carefully as a key: every key
  that was valid when it was made opens the storage with it.
- Make a new backup after changing a PIN or key, and destroy the old one.
  `sudo gts9p-encryption status` tells you when the backup is out of date.

## If the tablet does not start

If the start fails before the prompt appears, the startup software can be
restored from a computer, with the tablet in recovery (hold Volume Up and
Power). The encrypted storage is not touched.

    tools/twrp/restore-boot-set.sh compare work/out/linux-gts9p-VERSION-aarch64.pkg.tar.zst
    tools/twrp/restore-boot-set.sh write   work/out/linux-gts9p-VERSION-aarch64.pkg.tar.zst

`compare` only reads. `write` shows what it will change, asks first, and saves
the previous contents on the computer.

## Commands

| `sudo gts9p-encryption …` | What it does |
|---|---|
| `status` | Shows the state, keys, backup and pending requests |
| `encrypt` | Encrypts the storage at the next start |
| `pin` | Sets or changes the PIN at the next start |
| `pin-off` | Removes the PIN |
| `cancel` | Withdraws a pending request |
| `header-backup FILE` | Saves a copy of the header |
| `engine` | Moves an older encrypted storage to the hardware engine |
