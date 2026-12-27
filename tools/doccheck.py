#!/usr/bin/env python3
"""Compile the complete programs in README.md.

A fenced ```tandem block whose first non-comment line is an `import` is a
complete program: its bare "bell" import is rewritten to this checkout's
src/main.tdm and the file is built with `tandem build`. Blocks that are
fragments (an expression, a sketch of a widget list) are left alone.

    python3 tools/doccheck.py            # README.md in the repo root
    TANDEM=../tandem/bin/tandem python3 tools/doccheck.py
"""

import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def blocks_in(text):
    out = []
    for match in re.finditer(r"```tandem\n(.*?)```", text, re.S):
        out.append(match.group(1))
    return out


def is_program(block):
    for line in block.splitlines():
        stripped = line.strip()
        if stripped == "" or stripped.startswith("//"):
            continue
        return (
            stripped.startswith("import ")
            and 'from "bell"' in block
            and ("createApp(" in block or "new App(" in block)
        )
    return False


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--readme", default=os.path.join(ROOT, "README.md"))
    args = parser.parse_args()
    tandem = os.environ.get("TANDEM", "tandem")
    with open(args.readme, "r", encoding="utf-8") as handle:
        text = handle.read()
    programs = [block for block in blocks_in(text) if is_program(block)]
    if len(programs) == 0:
        print("no complete tandem programs found in " + args.readme)
        return 1
    work = tempfile.mkdtemp(prefix=".doccheck-", dir=ROOT)
    failed = 0
    try:
        rel = os.path.relpath(os.path.join(ROOT, "src", "main.tdm"), work)
        for index, block in enumerate(programs):
            source = block.replace('from "bell"', 'from "' + rel.replace(os.sep, "/") + '"')
            path = os.path.join(work, "program-%02d.tdm" % (index + 1))
            with open(path, "w", encoding="utf-8") as handle:
                handle.write(source)
            binary = os.path.join(work, "program-%02d" % (index + 1))
            result = subprocess.run(
                [tandem, "build", path, "-o", binary],
                cwd=ROOT,
                capture_output=True,
                text=True,
            )
            if result.returncode == 0:
                print("ok   README program %d" % (index + 1))
            else:
                failed += 1
                print("FAIL README program %d" % (index + 1))
                sys.stdout.write((result.stderr or result.stdout)[-2000:])
    finally:
        shutil.rmtree(work, ignore_errors=True)
    if failed:
        print("%d of %d README programs failed to build" % (failed, len(programs)))
        return 1
    print("%d README programs built" % len(programs))
    return 0


if __name__ == "__main__":
    sys.exit(main())
