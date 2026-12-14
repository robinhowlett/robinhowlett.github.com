#!/usr/bin/env python3
"""Stop edits to a draft that has already been published.

A post is published when `_posts/YYYY-MM-DD-<slug>.*` exists on origin/source
(the deployed branch). Its `_drafts/<slug>.*` copy is then stale, and edits to it
never reach the site. Checks origin/source rather than the local `_posts/`
because a checkout on an old branch may not have the post yet.

Usage:
  scripts/check-draft-published.py               # check every draft; exit 1 if any is stale
  scripts/check-draft-published.py PATH...       # check the given files
  (as a Claude Code PreToolUse hook, reads the tool call JSON on stdin; exit 2 blocks it)
"""
import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REF = "origin/source"


def published_slugs():
    out = subprocess.run(
        ["git", "-C", ROOT, "ls-tree", "-r", "--name-only", REF, "_posts"],
        capture_output=True, text=True,
    ).stdout
    slugs = {}
    for path in out.splitlines():
        m = re.match(r"_posts/\d{4}-\d{2}-\d{2}-(.+)\.(markdown|md)$", path)
        if m:
            slugs[m.group(1)] = path
    return slugs


def stale(paths):
    slugs = published_slugs()
    hits = []
    for p in paths:
        rel = os.path.relpath(os.path.abspath(p), ROOT)
        m = re.match(r"_drafts/(.+)\.(markdown|md)$", rel)
        if m and m.group(1) in slugs:
            hits.append((rel, slugs[m.group(1)]))
    return hits


def message(hits):
    return "\n".join(
        f"{d} is already published as {p} on {REF}. Edit the published post "
        f"(from a branch off {REF}), not the draft." for d, p in hits
    )


if __name__ == "__main__":
    if len(sys.argv) > 1:
        hits = stale(sys.argv[1:])
    elif not sys.stdin.isatty() and (raw := sys.stdin.read().strip()):
        call = json.loads(raw)
        path = (call.get("tool_input") or {}).get("file_path", "")
        hits = stale([path]) if path else []
        if hits:
            print(message(hits), file=sys.stderr)
            sys.exit(2)
        sys.exit(0)
    else:
        drafts = os.path.join(ROOT, "_drafts")
        hits = stale([os.path.join(drafts, f) for f in os.listdir(drafts)]) if os.path.isdir(drafts) else []
    if hits:
        print(message(hits), file=sys.stderr)
        sys.exit(1)
