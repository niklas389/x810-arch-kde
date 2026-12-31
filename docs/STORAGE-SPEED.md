# Storage speed

What the encryption costs, measured on the tablet with
`tools/disk-bench.py /var/tmp [CPUS]`. Each figure is the median of three runs.

| Not bound to certain cores | Not encrypted | Storage controller (in use) | Processor (dm-crypt) |
|---|---|---|---|
| Large files, write | 1976 MB/s | 1645 MB/s | 409 MB/s * |
| Large files, read | 2144 MB/s | 1761 MB/s | 1074 MB/s |
| Small reads (4 KiB), one at a time | 13142 /s | 12844 /s | 8666 /s |
| Small writes (4 KiB), synced | 6489 /s | 6407 /s | 5818 /s |
| Small reads (4 KiB), 4 threads | 58681 /s | 57270 /s | 36209 /s |

With the storage controller, small reads and writes keep 97 to 99 % of their
speed and large ones about four fifths, at about the same processor load.

\* Measured under less favourable conditions and before unused blocks were given
back, so it says little about dm-crypt itself; see below.

In the tables that follow, the share of all processors that was busy is in
brackets.

## Through the storage controller

The setup in use, measured on 2026-12-30 with linux-gts9p 7.4.0-47 (kernel r62):
512-byte sectors, free space trimmed, at the login screen, on battery, scheduler
`none`, as for the baseline.

| | not pinned | on cores 3-6 | on cores 0-2 |
|---|---|---|---|
| Sequential write, 1 MiB | 1645 MB/s (7.1 %) | 1657 MB/s (7.2 %) | 1119 MB/s (9.1 %) |
| Sequential read, 1 MiB | 1761 MB/s (7.0 %) | 1773 MB/s (7.4 %) | 1187 MB/s (8.3 %) |
| Random read 4 KiB, depth 1 | 12844 /s (5.3 %) | 12810 /s (5.2 %) | 7244 /s (7.3 %) |
| Random write 4 KiB, synced | 6407 /s (3.0 %) | 6461 /s (3.0 %) | 4549 /s (4.6 %) |
| Random read 4 KiB, 4 threads | 57270 /s (14.5 %) | 57308 /s (14.2 %) | 19761 /s (19.1 %) |

Against the baseline below, not pinned and on the middle cores: small
reads and writes at 97 to 99 %, sequential writes at 83 %, sequential
reads at 82 %. The processors are about as busy as without encryption
(the same share within a point, for less sequential work done: 7 to 13 %
more per megabyte). On the small cores 83 to 91 %; four threads there
72 % in this run and 95 % (26006 a second) in the one half an hour
before, so that figure is not a steady one. That earlier run, in the
owner's session on the charger (16:40): 1516 to 1673 MB/s written and
1571 to 1783 read not pinned, the other small figures the same.

### The effect of a trim

Written in full, the flash was slow; after a trim it was fast.
Encrypting in place writes every block of the partition, the unused ones
too. Right after the rewrite, before any trim, the engine wrote 461 MB/s
sequentially (read 1596); after `fstrim /` (199 GiB given back, 3 s) 1480
and more. One sequence on one tablet: the flash's write buffer was full
again in the same reading (`wb_cur_buf` 0x108 before, 0x1000 after), and
what the trim did was not told apart from what the buffer's recovery did. The first reading of the dm-crypt root (below) was taken in
that state as well, so its sequential write figure says little about
dm-crypt. From early boot -18 on the check after an encryption gives the
unused blocks back (`e2fsck -E discard`), and `gts9p-encryption engine`
runs `fstrim` when it is done.

## Through the processor (dm-crypt)

One reading (2026-12-30, kernel r60, 4096-byte sectors, not trimmed), in a running
session and on the charger, so not under the baseline's conditions.

| | not pinned | on cores 3-6 | on cores 0-2 |
|---|---|---|---|
| Sequential write, 1 MiB | 409 MB/s (8.9 %) | 363 MB/s (8.0 %) | 353 MB/s (9.2 %) |
| Sequential read, 1 MiB | 1074 MB/s (13.1 %) | 1112 MB/s (13.0 %) | 505 MB/s (11.6 %) |
| Random read 4 KiB, depth 1 | 8666 /s (4.7 %) | 8708 /s (4.5 %) | 5513 /s (6.1 %) |
| Random write 4 KiB, synced | 5818 /s (3.7 %) | 5898 /s (3.3 %) | 3933 /s (4.5 %) |
| Random read 4 KiB, 4 threads | 36209 /s (14.8 %) | 35630 /s (14.9 %) | 20605 /s (19.1 %) |

The kernel encrypts with the processor's AES instructions (`xts-aes-ce`)
there. Without dm-crypt's read and write queues sequential reads were 932
MB/s and writes 271 (409 with them), small reads and writes 5 to 8 %
better; with the processors held at
full clock reads reached 1572 MB/s. On a small, freshly made test volume
on `userdata` dm-crypt wrote 0.73 to 0.86 GB/s and read 0.84 to 0.96,
the engine 1.1 to 1.4 and 1.6 to 1.7. How the engine is used:
[ENCRYPTION-PLAN.md](ENCRYPTION-PLAN.md).

## Without encryption (baseline)

Root file system not encrypted, kernel r57 (linux-gts9p 7.4.0-31, the link at
HS gear 5 under load), scheduler `none`, on battery, at the login screen,
2026-12-29.

| | not pinned | on cores 3-6 (middle) | on cores 0-2 (small) |
|---|---|---|---|
| Sequential write, 1 MiB | 1976 MB/s (7.7 %) | 1983 MB/s (7.8 %) | 1353 MB/s (9.5 %) |
| Sequential read, 1 MiB | 2144 MB/s (8.0 %) | 2136 MB/s (7.9 %) | 1425 MB/s (8.9 %) |
| Random read 4 KiB, depth 1 | 13142 /s (5.2 %) | 13253 /s (5.3 %) | 8269 /s (6.8 %) |
| Random write 4 KiB, synced | 6489 /s (3.1 %) | 6559 /s (3.1 %) | 5013 /s (4.0 %) |
| Random read 4 KiB, 4 threads | 58681 /s (13.9 %) | 58954 /s (13.5 %) | 27410 /s (19.8 %) |

Every figure depends on the cores the benchmark runs on, so a comparison
needs all three columns, under the same conditions.
Raw reads of 64 MiB blocks reach 2.2 to 2.9 GB/s. Earlier kernels, for the
record: r52 275 MB/s sequential (the engine's clock at 19.2 MHz); r53 1164
and 1210 MB/s (100 MHz); r56 1259 and 1359 MB/s not pinned (the clock
following the controller, the link at gear 4).

