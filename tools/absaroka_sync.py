"""Keep a project's copy of absaroka.json in step with the shared Absaroka repo.

Copy this script into a project that uses Absaroka data. Each project keeps a
pinned copy of absaroka.json in its own tree and reads only that copy.

    # update the copy from a local checkout, or from GitHub at a branch, tag or commit
    python3 tools/absaroka_sync.py --dest state/absaroka.json --source ../absaroka
    python3 tools/absaroka_sync.py --dest state/absaroka.json --ref main

    # report whether the copy still matches; exits 1 if it does not
    python3 tools/absaroka_sync.py --dest state/absaroka.json --ref main --check
"""
import argparse
import json
import sys
import urllib.request
from pathlib import Path

RAW = "https://raw.githubusercontent.com/quarterback/absaroka/{ref}/absaroka.json"


def load_source(args):
    if args.source:
        return (Path(args.source) / "absaroka.json").read_text()
    with urllib.request.urlopen(RAW.format(ref=args.ref), timeout=30) as response:
        return response.read().decode("utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dest", type=Path, required=True, help="the project's copy of absaroka.json")
    where = parser.add_mutually_exclusive_group(required=True)
    where.add_argument("--source", help="a local checkout of the absaroka repo")
    where.add_argument("--ref", help="a branch, tag or commit of quarterback/absaroka on GitHub")
    parser.add_argument("--check", action="store_true", help="compare only; do not write")
    args = parser.parse_args()

    upstream = load_source(args)
    version = json.loads(upstream)["version"]
    current = args.dest.read_text() if args.dest.exists() else None
    if args.check:
        if current == upstream:
            print(f"{args.dest}: matches Absaroka {version}")
            return 0
        held = json.loads(current)["version"] if current else "missing"
        print(f"{args.dest}: differs from Absaroka {version} (copy is {held})")
        return 1
    args.dest.parent.mkdir(parents=True, exist_ok=True)
    args.dest.write_text(upstream)
    print(f"{args.dest}: wrote Absaroka {version}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
