#!/usr/bin/env python3
"""Differential test runner comparing codira-lex against ref-lex."""

import argparse
import difflib
import glob
import os
import subprocess
import sys
import time


DEFAULT_CODIRA_LEX = "/root/projects/FOSS/codira-in-codira/target/codira-lex"
DEFAULT_REF_LEX = "/root/projects/FOSS/codira-in-codira/tools/ref-lex/target/release/ref-lex"
DEFAULT_DIRS = [
    "/root/projects/FOSS/Codira/examples",
    "/root/projects/FOSS/Codira/std",
]


def collect_files(dirs):
    files = []
    for d in dirs:
        files.extend(glob.glob(os.path.join(d, "**", "*.code"), recursive=True))
    return sorted(set(files))


def main():
    parser = argparse.ArgumentParser(description="Compare codira-lex vs ref-lex on .code files")
    parser.add_argument("--codira-lex", default=DEFAULT_CODIRA_LEX)
    parser.add_argument("--ref-lex", default=DEFAULT_REF_LEX)
    parser.add_argument("--parse", action="store_true", help="Compare parse trees (--parse) instead of tokens")
    parser.add_argument("--max-diffs", type=int, default=5, help="Max diff samples to print")
    parser.add_argument("dirs", nargs="*", default=DEFAULT_DIRS)
    args = parser.parse_args()

    files = collect_files(args.dirs)
    if not files:
        print("No .code files found.", file=sys.stderr)
        return 2

    identical = 0
    differing = []
    crashed = []
    ref_failed = []

    t0 = time.monotonic()
    extra = ["--parse"] if args.parse else []
    for path in files:
        ref_res = subprocess.run([args.ref_lex, *extra, path], capture_output=True)
        if ref_res.returncode != 0:
            ref_failed.append((path, ref_res.returncode, ref_res.stderr.decode("utf-8", "replace")))
            continue

        codira_res = subprocess.run([args.codira_lex, *extra, path], capture_output=True)
        if codira_res.returncode != 0:
            crashed.append((path, codira_res.returncode, codira_res.stderr.decode("utf-8", "replace")))
            continue

        if codira_res.stdout == ref_res.stdout:
            identical += 1
        else:
            differing.append((path, ref_res.stdout, codira_res.stdout))

    elapsed = time.monotonic() - t0
    total = len(files)

    print(f"Total files:    {total}")
    print(f"Identical:      {identical}")
    print(f"Differing:      {len(differing)}")
    print(f"codira-lex err: {len(crashed)}")
    if ref_failed:
        print(f"ref-lex err:    {len(ref_failed)}")
    print(f"Elapsed:        {elapsed:.2f}s")

    if crashed:
        print("\n--- codira-lex crashes/errors ---")
        for path, rc, err in crashed[: args.max_diffs]:
            print(f"[{rc}] {path}: {err.strip()}")

    if differing:
        print("\n--- Differing files ---")
        for path, ref_out, cod_out in differing[: args.max_diffs]:
            print(f"DIFF: {path}")
            ref_lines = ref_out.decode("utf-8", "replace").splitlines(keepends=True)
            cod_lines = cod_out.decode("utf-8", "replace").splitlines(keepends=True)
            diff = list(difflib.unified_diff(ref_lines, cod_lines, fromfile="ref-lex", tofile="codira-lex", n=2))
            for line in diff[:40]:
                sys.stdout.write(line)
            if len(diff) > 40:
                print(f"... ({len(diff) - 40} more diff lines)")

    return 0 if (not differing and not crashed and not ref_failed) else 1


if __name__ == "__main__":
    sys.exit(main())
