#!/usr/bin/python3 -I
# SPDX-License-Identifier: MIT
"""What .github/workflows/kernel.yml builds, as its "builds" output.

push, pull_request   the pinned release
workflow_dispatch    the pinned release or BASE_TAG, with DEBUG=true for tests
schedule             the newest point release of the pinned series and the
                     newest mainline release, if they are newer than the pinned
                     one: a failure there says what the next update has to fix
"""
import json
import os
import re
import sys
import urllib.request
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent / 'build-kernel-series.sh'
TAG = re.compile(r'v(\d+)\.(\d+)(?:\.(\d+)|-rc(\d+))?')


def order(tag):
    """Sort key: v7.5-rc1 < v7.5 < v7.5.1."""
    major, minor, point, rc = TAG.fullmatch(tag).groups()
    return int(major), int(minor), int(rc) - 1000 if rc else int(point or 0)


def newer(pinned, versions):
    tags = ['v' + v for v in versions if TAG.fullmatch('v' + v)]
    tags = [t for t in tags if order(t) > order(pinned)]
    point = [t for t in tags if order(t)[:2] == order(pinned)[:2]]
    later = [t for t in tags if order(t)[:2] > order(pinned)[:2]]
    return [max(group, key=order) for group in (point, later) if group]


def build(tag, debug=False, pinned=False):
    label = tag + (' debug' if debug else '')
    return {'name': label if pinned else 'try ' + label, 'base_tag': '' if pinned else tag,
            'debug': '1' if debug else '0',
            'artifact': 'kernel-x810-' + tag + ('-debug' if debug else '')}


def main():
    pinned = re.search(r'^base_tag=(v\S+)$', SCRIPT.read_text(encoding='utf-8'), re.M)[1]
    event = os.environ.get('EVENT', 'push')
    if event == 'schedule':
        with urllib.request.urlopen('https://www.kernel.org/releases.json', timeout=30) as reply:
            versions = [r['version'] for r in json.load(reply)['releases']]
        builds = [build(tag) for tag in newer(pinned, versions)]
    else:
        tag = os.environ.get('BASE_TAG', '').strip() if event == 'workflow_dispatch' else ''
        if tag and not TAG.fullmatch(tag):
            sys.exit('not a kernel release: %r' % tag)
        debug = event == 'workflow_dispatch' and os.environ.get('DEBUG') == 'true'
        builds = [build(tag or pinned, debug, tag in ('', pinned))]
    print('builds=' + json.dumps(builds))


if __name__ == '__main__':
    main()
