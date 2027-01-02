#!/usr/bin/python3 -I
# SPDX-License-Identifier: MIT
"""Checks of the repository's files that run nothing of them (tools/check.sh
static): every script parses, every recipe names files that exist and have the
hashes it gives, the patch series is complete, and nothing private and nothing
binary is tracked that does not belong here.

    check-tree.py [DIRECTORY]      the checkout, default: this one

Needs git, bash and busybox.  What the search for private data finds is told
by file and line only, never by its text: the output may be public.
"""
import hashlib
import json
import re
import subprocess
import sys
import xml.etree.ElementTree as ElementTree
from pathlib import Path

ROOT = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).parents[1]).resolve()
problems = []


def problem(where, what):
    problems.append(f"{where}: {what}")


def run(*command, data=None, cwd=ROOT):
    return subprocess.run(command, cwd=cwd, input=data, capture_output=True, check=False)


def tracked():
    names = subprocess.run(["git", "-C", str(ROOT), "ls-files", "-z"],
                           capture_output=True, check=True).stdout.decode().split("\0")
    found = {name: ROOT / name for name in names if name}
    return {name: path for name, path in found.items() if path.is_file() and not path.is_symlink()}


# ---------------------------------------------------------------- scripts

def interpreter(name, data):
    """'python', 'bash', 'sh', 'busybox' or None for a file that is no script."""
    first = data.split(b"\n", 1)[0].decode(errors="replace") if data.startswith(b"#!") else ""
    for word, kind in (("python", "python"), ("busybox", "busybox"), ("bash", "bash"), ("sh", "sh")):
        if re.search(rf"[/ ]{word}[0-9.]*\b", first):
            return kind
    if name.endswith(".py"):
        return "python"
    if name.endswith((".sh", ".install")) or Path(name).name == "PKGBUILD":
        return "bash"
    return None


def scripts(files):
    shells = {"bash": ["bash", "-n"], "sh": ["sh", "-n"], "busybox": ["busybox", "sh", "-n"]}
    count = 0
    for name, path in files.items():
        data = path.read_bytes()
        kind = interpreter(name, data)
        if kind is None:
            continue
        count += 1
        if kind == "python":
            try:
                compile(data, name, "exec", dont_inherit=True)
            except (SyntaxError, ValueError) as error:
                problem(name, error)
        else:
            # The ramdisks' other programs run under busybox too, whatever they say.
            if kind == "sh" and name.startswith("packages/gts9p-early-boot/"):
                kind = "busybox"
            result = run(*shells[kind], str(path))
            if result.returncode:
                problem(name, result.stderr.decode(errors="replace").strip())
    return f"{count} scripts parse"


def data_files(files):
    count = 0
    for name, path in files.items():
        try:
            if name.endswith(".json"):
                json.loads(path.read_text())
            elif name.endswith((".policy", ".svg", ".xml")):
                ElementTree.parse(path)
            else:
                continue
        except (ValueError, ElementTree.ParseError) as error:
            problem(name, error)
        count += 1
    return f"{count} JSON and XML files parse"


# ---------------------------------------------------------------- recipes

RECIPE = r"""
set -e; CARCH=aarch64; srcdir=/nonexistent/src; pkgdir=/nonexistent/pkg; startdir=$PWD
source ./PKGBUILD
p() { printf '%s\n' "$1" "$(($# - 1))" "${@:2}"; }
p pkgname "${pkgname[@]}"; p pkgver "$pkgver"; p pkgrel "$pkgrel"; p arch "${arch[@]}"
p source "${source[@]}"; p sha256sums "${sha256sums[@]}"; p b2sums "${b2sums[@]}"
p package "$(compgen -A function | grep -c '^package' || :)"
p install "${install:-}"
"""


def recipe(name, folder):
    result = run("bash", "-c", RECIPE, cwd=folder)
    if result.returncode:
        problem(name, "does not load: " + result.stderr.decode(errors="replace").strip())
        return None
    lines = iter(result.stdout.decode().splitlines())
    return {key: [next(lines) for _ in range(int(next(lines)))] for key in lines}


def recipes(files):
    found = [name for name in files if Path(name).name == "PKGBUILD"]
    for name in found:
        folder = (ROOT / name).parent
        values = recipe(name, folder)
        if values is None:
            continue
        for key in ("pkgname", "pkgver", "pkgrel", "arch"):
            if not "".join(values[key]):
                problem(name, f"no {key}")
        if values["package"] == ["0"]:
            problem(name, "no package()")
        sources = values["source"]
        for kind, algorithm in (("sha256sums", "sha256"), ("b2sums", "blake2b")):
            sums = values[kind]
            if sums and len(sums) != len(sources):
                problem(name, f"{len(sources)} sources, {len(sums)} {kind}")
            for source, wanted in zip(sources, sums):
                local = folder / source
                if "://" in source or wanted == "SKIP" or not local.is_file():
                    continue
                if hashlib.new(algorithm, local.read_bytes()).hexdigest() != wanted:
                    problem(name, f"{source} is not the file of its {kind} entry")
        if sources and not values["sha256sums"] and not values["b2sums"]:
            problem(name, "sources without checksums")
        named = {source for source in sources if "://" not in source}
        for source in named | set(filter(None, values["install"])):
            if str((folder / source).relative_to(ROOT)) not in files:
                problem(name, f"{source} is not in the repository")
        for patch in folder.glob("*.patch"):
            if patch.name not in named and patch.name not in (ROOT / name).read_text():
                problem(name, f"{patch.name} is not used")
    return f"{len(found)} package recipes load, their files are there"


# ---------------------------------------------------------------- patches

def numbered(where, names):
    """0001 and up, each number once."""
    numbers = [int(name[:4]) for name in names]
    if numbers != list(range(1, len(numbers) + 1)):
        problem(where, "the numbers are not 0001 and up, each once, in order")


def patches(files):
    every = [name for name in files if name.endswith(".patch")]
    for name in every:
        result = run("git", "apply", "--numstat", "-", data=files[name].read_bytes())
        if result.returncode:
            problem(name, result.stderr.decode(errors="replace").strip())
    folder = "packages/linux-gts9p/patches"
    series = [line.strip() for line in (ROOT / folder / "series").read_text().splitlines()
              if line.strip() and not line.startswith("#")]
    there = {Path(name).name for name in every if str(Path(name).parent) == folder}
    for name in sorted(there - set(series)):
        problem(f"{folder}/series", f"lacks {name}")
    for name in sorted(set(series) - there):
        problem(f"{folder}/series", f"names {name}, which is not there")
    numbered(f"{folder}/series", series)
    told = re.search(r"^(\d+) patches on mainline", (ROOT / folder / "README.md").read_text(), re.M)
    if not told or int(told[1]) != len(series):
        problem(f"{folder}/README.md", f"does not say that there are {len(series)} patches")
    others = {}
    for name in every:
        path = Path(name)
        if str(path.parent) != folder and re.match(r"\d{4}-", path.name):
            others.setdefault(str(path.parent), []).append(path.name)
    for where, names in others.items():
        numbers = [name[:4] for name in names]
        if len(numbers) != len(set(numbers)):
            problem(where, "two patches have the same number")
    return f"{len(every)} patches are whole, the kernel series has all its {len(series)}"


# ---------------------------------------------------------------- workflows

def workflows(files):
    count = 0
    for name in files:
        if not name.startswith(".github/workflows/"):
            continue
        count += 1
        text = files[name].read_text()
        for action in re.findall(r"^\s*(?:- )?uses:\s*(\S+)", text, re.M):
            if not action.startswith("./") and not re.search(r"@[0-9a-f]{40}$", action):
                problem(name, f"{action} is not pinned to a commit")
        if not re.search(r"^permissions:$", text, re.M):
            problem(name, "does not limit its permissions")
    return f"{count} workflows use pinned actions"


# ---------------------------------------------------------------- private data

PRIVATE = {
    "a home directory": r"/home/(?!builder\b)[A-Za-z0-9_.-]+",
    "a mounted disk's path": r"/run/media/[A-Za-z0-9_.-]+",
    "a private IP address": r"(?<![\d.])(?:10\.\d{1,3}|192\.168|172\.(?:1[6-9]|2\d|3[01])|169\.254"
                            r"|100\.(?:6[4-9]|[7-9]\d|1[01]\d|12[0-7]))\.\d{1,3}\.\d{1,3}(?![\d.])",
    "a hardware address": r"(?i)(?<![0-9a-f:])(?:[0-9a-f]{2}:){5}[0-9a-f]{2}(?![0-9a-f:])",
    "a serial number": r"\bR[0-9][0-9A-Z][A-Z][0-9A-Z]{7}\b",
    "a UUID": r"(?i)\b[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}\b",
    "a private key": r"-----BEGIN [A-Z ]*PRIVATE KEY",
}
# Made up, or the same on every tablet.
KNOWN = {
    "192.168.1.20", "10.0.0.2", "10.0.0.9",         # the Companion's tests
    "10.66.0.1", "10.66.0.19",                      # the USB network's two ends
    "02:81:0a:00:00:01", "02:81:0a:00:00:02",
    "98101B32-BBE2-4BF2-A06E-2BB33D000C20",         # kinds of partitions
    "1B81E7E6-F50D-419B-A739-2AEEF8DA3335",
    "0FC63DAF-8483-4772-8E79-3D69D8477DE4",
    "11111111-1111-1111-1111-111111111111",
}
PICTURES = re.compile(r"docs/images/[a-z0-9-]+\.(png|jpg)")
SIGNATURES = (b"\x89PNG\r\n\x1a\n", b"\xff\xd8\xff")
NEVER = re.compile(r"(?i)(^(device|work|out)/|\.(img|bin|mbn|elf|fw|mdt|b\d\d|dtb|dtbo|ko|so|o|rpm|apk|zip|gz|xz|zst|lz4"
                   r"|tar|key|pem|p12|kdbx)$)")


def private(files):
    for name, path in files.items():
        data = path.read_bytes()
        if NEVER.search(name):
            problem(name, "a kind of file that is not kept here")
        if b"\0" in data:
            if not PICTURES.fullmatch(name) or not data.startswith(SIGNATURES):
                problem(name, "a binary file")
            elif b"Exif\0" in data or b"eXIf" in data:
                problem(name, "a picture with the camera's notes (place, device)")
            continue
        if len(data) > 1 << 20:
            problem(name, "larger than 1 MiB")
        for number, line in enumerate(data.decode(errors="replace").splitlines(), 1):
            for what, pattern in PRIVATE.items():
                # Patches from the mailing lists carry message IDs.
                if what == "a UUID" and name.endswith(".patch"):
                    continue
                if any(found[0] not in KNOWN for found in re.finditer(pattern, line)):
                    problem(f"{name}:{number}", f"looks like {what}")
    return f"{len(files)} files hold no private addresses, paths, keys or firmware"


def main():
    files = tracked()
    for part in (scripts, data_files, recipes, patches, workflows, private):
        before = len(problems)
        said = part(files)
        if len(problems) == before:
            print("ok  ", said)
    for line in problems:
        print("FAIL", line)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
