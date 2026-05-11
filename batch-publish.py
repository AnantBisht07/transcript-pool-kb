#!/usr/bin/env python3
"""
Batch publisher — publishes canonical .txt transcripts from a list of source
folders to a given KB handle. Skips .extracted / .structured variant files
and empty files.

Usage:
    python batch-publish.py --handle <handle> --folders-file <file>
    python batch-publish.py --handle <handle> --folder <path> [--folder <path> ...]
"""

from __future__ import annotations

import argparse
import io
import json
import re
import sys
import urllib.request
import urllib.error
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")

PIPELINE_ROOT = Path("C:/Users/p/Downloads/INTERNAL_ADMIN_KB/INTERNAL_ADMIN_KB")
sys.path.insert(0, str(PIPELINE_ROOT))

from tools.lib import auth_helper, strip_transcript  # noqa: E402


def is_canonical(path: Path) -> bool:
    name = path.name
    if re.search(r"\.extracted\.", name) or name.endswith(".extracted"):
        return False
    if re.search(r"\.structured\.\d+", name):
        return False
    return name.endswith(".txt")


def clean_title(path: Path) -> str:
    stem = path.stem
    stem = re.sub(r"^[\d\s\-\.]+", "", stem).strip()
    return stem or path.stem


def publish_file(jwt: str, handle: str, source: Path, title: str,
                 topic: str, api_base: str) -> tuple[bool, str]:
    try:
        raw = source.read_text(encoding="utf-8", errors="replace")
    except Exception as e:
        return False, f"read error: {e}"

    # strip metadata lines
    lines = [ln for ln in raw.splitlines() if not ln.startswith("#")]
    content = "\n".join(lines).strip()
    if not content:
        return False, "empty after strip"

    payload = json.dumps({
        "title": title,
        "topic": topic,
        "content": content,
        "contentType": "text/plain",
    }).encode("utf-8")

    req = urllib.request.Request(
        f"{api_base}/v2/handles/{handle}/knowledge/documents",
        data=payload,
        headers={
            "authorization": f"Bearer {jwt}",
            "content-type": "application/json",
        },
        method="POST",
    )
    try:
        resp = urllib.request.urlopen(req)
        data = json.loads(resp.read())
        return True, data.get("documentId", "?")
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="replace")
        return False, f"HTTP {e.code}: {body[:120]}"
    except Exception as e:
        return False, str(e)


def collect_files(folders: list[Path]) -> list[tuple[Path, str]]:
    result = []
    for folder in folders:
        if not folder.exists():
            print(f"  WARN: folder not found: {folder}")
            continue
        for f in sorted(folder.rglob("*.txt")):
            if is_canonical(f):
                result.append((f, clean_title(f)))
    return result


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--handle", required=True)
    p.add_argument("--folder", action="append", dest="folders", default=[])
    p.add_argument("--topic", default="transcript")
    p.add_argument("--api-base", default="https://api.arjun.tv")
    args = p.parse_args()

    folders = [Path(f) for f in args.folders]
    files = collect_files(folders)

    if not files:
        print("No canonical .txt files found.")
        return

    print(f"Handle : {args.handle}")
    print(f"Folders: {len(folders)}")
    print(f"Files  : {len(files)} canonical .txt files")
    print()

    jwt = auth_helper.get_jwt()
    ok = skipped = failed = 0

    for i, (src, title) in enumerate(files, 1):
        success, result = publish_file(jwt, args.handle, src, title, args.topic, args.api_base)
        if success:
            ok += 1
            print(f"[{i:4}/{len(files)}] OK  {title[:65]}")
        elif "empty after strip" in result:
            skipped += 1
            print(f"[{i:4}/{len(files)}] SKIP (empty)  {title[:55]}")
        else:
            failed += 1
            print(f"[{i:4}/{len(files)}] FAIL  {title[:55]}  -> {result}")

        # refresh JWT every 200 files (55-min TTL)
        if i % 200 == 0:
            jwt = auth_helper.get_jwt(force_refresh=True)
            print(f"  [JWT refreshed at file {i}]")

    print()
    print(f"Done. OK={ok}  SKIPPED={skipped}  FAILED={failed}  TOTAL={len(files)}")


if __name__ == "__main__":
    main()
