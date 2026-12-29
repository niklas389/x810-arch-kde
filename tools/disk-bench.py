#!/usr/bin/python3
# SPDX-License-Identifier: MIT
"""How fast the file system under a directory reads and writes, past the page
cache (O_DIRECT), for comparing the root file system before and after it is
encrypted (docs/ENCRYPTION-PLAN.md, stage 3).

    disk-bench.py [DIRECTORY [CPUS]]     default /var/tmp, any processor

CPUS (like 3-6 or 0,1,2) keeps the benchmark's own threads on those
processors.  On a tablet with small and large cores the sequential numbers
depend on where the scheduler puts the reader (seen: 0.9 GB/s on a small
core, 1.2 GB/s on a middle one), so numbers that are to be compared need the
same choice.  The kernel's own threads are not held.

It writes one file of 1 GiB there and removes it at the end.  Each number is
the median of three runs:
  sequential write and read, 1 MiB blocks;
  random 4 KiB reads and writes at depth 1, 8 s each;
  random 4 KiB reads from 4 threads, 8 s.
Beside each number: the processor time the whole system spent meanwhile
(/proc/stat, all cores, so the kernel's own work for the disk counts, which
is where an encrypted disk does its encrypting), as a share of all cores
and in processor seconds per GiB moved.

Needs only Python.  Run it as the same user, on mains or battery as before,
with nothing else busy.
"""
import mmap
import os
import random
import statistics
import sys
import threading
import time

SIZE = 1 << 30
BLOCK = 1 << 20
SMALL = 4096
SECONDS = 8
RUNS = 3


def processor():
    """(busy, total) jiffies of all cores so far; waiting for the disk is
    not busy."""
    with open("/proc/stat") as stat:
        fields = [int(value) for value in stat.readline().split()[1:9]]
    user, nice, system, idle, iowait, irq, softirq, steal = fields
    return user + nice + system + irq + softirq + steal, sum(fields)


def buffer(size, fill=False):
    memory = mmap.mmap(-1, size)   # page aligned, as O_DIRECT wants
    if fill:
        memory.write(random.Random(1).randbytes(size))  # not compressible
    return memory


def sequential_write(path, block):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | os.O_DIRECT, 0o600)
    try:
        start = time.monotonic()
        for offset in range(0, SIZE, BLOCK):
            os.pwritev(fd, [block], offset)
        os.fsync(fd)
        return SIZE / (time.monotonic() - start) / 1e6
    finally:
        os.close(fd)


def sequential_read(path, block):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECT)
    try:
        start = time.monotonic()
        for offset in range(0, SIZE, BLOCK):
            os.preadv(fd, [block], offset)
        return SIZE / (time.monotonic() - start) / 1e6
    finally:
        os.close(fd)


def random_io(path, write, seed):
    """Operations per second at depth 1."""
    block = buffer(SMALL, fill=write)
    places = random.Random(seed)
    flags = (os.O_WRONLY | os.O_DSYNC if write else os.O_RDONLY) | os.O_DIRECT
    fd = os.open(path, flags)
    done = 0
    try:
        end = time.monotonic() + SECONDS
        while time.monotonic() < end:
            offset = places.randrange(SIZE // SMALL) * SMALL
            if write:
                os.pwritev(fd, [block], offset)
            else:
                os.preadv(fd, [block], offset)
            done += 1
    finally:
        os.close(fd)
    return done / SECONDS


def random_read_threads(path, threads=4):
    results = []

    def one(seed):
        results.append(random_io(path, False, seed))

    workers = [threading.Thread(target=one, args=(seed,)) for seed in range(threads)]
    for worker in workers:
        worker.start()
    for worker in workers:
        worker.join()
    return sum(results)


def measure(label, unit, moved, function, *arguments):
    """Print the median of RUNS runs and what the processors did meanwhile.
    `moved(result)` is the bytes one run moved."""
    results, busy, total, nbytes, seconds = [], 0, 0, 0, 0.0
    for _ in range(RUNS):
        before, start = processor(), time.monotonic()
        result = function(*arguments)
        after = processor()
        seconds += time.monotonic() - start
        results.append(result)
        busy += after[0] - before[0]
        total += after[1] - before[1]
        nbytes += moved(result)
    ticks = os.sysconf("SC_CLK_TCK")
    share = 100 * busy / total if total else 0
    per_gib = busy / ticks / (nbytes / (1 << 30)) if nbytes else 0
    print(f"{label:18}{statistics.median(results):8.0f} {unit:11} "
          f"processors {share:4.1f} % busy, {per_gib:6.2f} s per GiB")


def processors(text):
    """The set of processors a list like 3-6 or 0,2,4-5 names."""
    chosen = set()
    for part in text.split(","):
        first, _, last = part.partition("-")
        chosen.update(range(int(first), int(last or first) + 1))
    return chosen


def main():
    directory = sys.argv[1] if len(sys.argv) > 1 else "/var/tmp"
    if len(sys.argv) > 2:
        os.sched_setaffinity(0, processors(sys.argv[2]))
    path = os.path.join(directory, f"disk-bench-{os.getpid()}.tmp")
    free = os.statvfs(directory)
    if free.f_bavail * free.f_frsize < 3 * SIZE:
        sys.exit(f"less than 3 GiB free under {directory}: not run")
    block = buffer(BLOCK, fill=True)
    try:
        whole = lambda _result: SIZE
        small = lambda per_second: per_second * SECONDS * SMALL
        own = sorted(os.sched_getaffinity(0))
        held = ("" if len(own) == os.cpu_count()
                else ", the benchmark on " + ",".join(map(str, own)))
        print(f"{os.cpu_count()} processors{held}; three runs each, the median")
        measure("sequential write", "MB/s", whole, sequential_write, path, block)
        measure("sequential read", "MB/s", whole, sequential_read, path, block)
        measure("random read 4k", "per second", small, random_io, path, False, 7)
        measure("random write 4k", "per second", small, random_io, path, True, 7)
        measure("random read 4k x4", "per second", small, random_read_threads, path)
    finally:
        try:
            os.unlink(path)
        except FileNotFoundError:
            pass


if __name__ == "__main__":
    main()
