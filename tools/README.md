# Tools

Scripts for the computer and the tablet. The beginning of each script explains it
in full. Read [docs/SAFETY.md](../docs/SAFETY.md) before you run one that writes
to the tablet.

## Building

| Tool | What it does |
|---|---|
| `rootless-builder.sh` | Runs a command in an ARM or x86-64 Arch system, without root |
| `build-kernel-series.sh` | Builds the kernel from mainline Linux and the patch series |
| `bundle-kernel.sh` | Makes the boot images from it |
| `build-packages.sh` | Builds the packages in the right order |
| `make-repo.sh` | Makes the signed package repository |
| `make-install-zip.sh` | Makes the installation ZIP for the recovery |
| `make-merge-zip.py` | Makes the ZIP that gives Linux the whole storage |
| `fetch-ultra-files.sh` | Fetches the two speaker files the image needs |
| `verify-upstream.sh` | Checks hashes and signatures of the port's RPMs |
| `ci-kernel-plan.py` | Tells GitHub Actions which kernels to try |
| `build-kernel.sh` | The older way, with the port's own script; kept as a fallback |

## Backup and recovery

| Tool | Writes to the tablet? | What it does |
|---|---|---|
| `backup-partitions.sh` | No | Saves the small partitions and the partition tables |
| `twrp/restore-boot-set.sh` | With `write` | Puts the boot images of a kernel package back |
| `twrp/merge-update-binary` | **Yes** | Gives the storage of `userdata` to Linux; runs inside the ZIP |
| `oneui-boot-set.sh` | **Yes** | From a rooted One UI: back to Linux, or TWRP. Not used any more |
| `patch-twrp-tzfix.py` | No | Changes a recovery image so that it starts on One UI 8 and 9 firmware |

`twrp/test-merge.sh` and `twrp/test-restore.sh` test two of them without a tablet.

## Checking

| Tool | What it does |
|---|---|
| `check.sh` | Runs every check that needs no tablet: scripts and recipes, the packages' tests, the secure element's guards, Galaxy Companion's tests. GitHub runs the same for each push |
| `check-tree.py` | The first part of it: files that parse, complete patches, nothing private in the repository |

`check.sh needs PART` lists the Arch packages that a part needs.

## Measuring and research

| Tool | What it does |
|---|---|
| `sleep-report.sh` | Shows what the tablet does in sleep |
| `disk-bench.py` | Measures the storage ([results](../docs/STORAGE-SPEED.md)) |
| `collect-oneui.sh` | Collected, read-only, how One UI drives the hardware |
| [`fingerprint-probe`](fingerprint-probe/README.md) | Read-only check of the fingerprint path |
| [`weaver-probe`](weaver-probe/README.md) | The only program that sends Weaver commands; also part of the early boot |

The two probes talk to the secure element. Their rules are in
[docs/FINGERPRINT-TODO.md](../docs/FINGERPRINT-TODO.md) and CLAUDE.md.
