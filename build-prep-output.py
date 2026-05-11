#!/usr/bin/env python3
"""
Adapted prepare-content-for-kb runner.
No catalog DB required — works directly from the filesystem.

Source  : C:/transcript-pool-kb/data/
Output  : C:/transcript-pool-kb/prep-output/
"""

from __future__ import annotations

import io
import math
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

# Force UTF-8 output on Windows terminals
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")

SOURCE_ROOT = Path("C:/transcript-pool-kb/data")
OUTPUT_ROOT = Path("C:/transcript-pool-kb/prep-output")
CHUNK_CAP = 450  # warn if estimated chunks >= this

# ---------------------------------------------------------------------------
# Category auto-classification (keyword scoring on folder name)
# ---------------------------------------------------------------------------

CATEGORY_KEYWORDS: dict[str, list[str]] = {
    "ai_automation": [
        "ai automation", "voice ai", "n8n", "chatgpt", "claude code", "llm",
        "ai agent", "ai builder", "ai infrastructure", "cortex", "amplify",
        "ai sidehustle", "ai for sales", "ai outreach", "ai model factory",
        "systems integrator", "system kit", "second brain", "ai for kids",
        "ai program", "ai engineering", "build anything with ai",
        "ai personal brand", "ai search", "entity seo",
    ],
    "ai_content_media": [
        "ai video", "ai content", "ai image", "ai art", "ai ugc", "ai creator",
        "ai design", "ai short film", "ai atelier", "ai ads", "ai faceless",
        "ai guy", "ai art sellers", "ai first designer", "create insane",
        "ai publishing", "overkill studio", "scroll stopping",
    ],
    "affiliate_marketing": [
        "affiliate", "super affiliate",
    ],
    "ecommerce_dropshipping": [
        "ecom", "ecommerce", "dropshipping", "shopify", "dtc", "siba ecom",
        "social brands", "ecom vsl", "digital empire", "food business",
        "anthony camacho", "god tier ecom", "origins", "zakaria", "ecom masterclass",
    ],
    "email_marketing": [
        "email", "list leverage", "email masters",
    ],
    "paid_ads_creative": [
        "meta ads", "facebook ads", "google ads", "ppc", "ad creative",
        "ads mastery", "ads course", "ads blueprint", "ads that sell",
        "barry hott", "building ads", "master meta", "scale mechanics",
        "neuro creative", "creative strategist", "sam piliero",
        "ads 2.0", "paid ads", "samar hussain",
    ],
    "lead_gen_agency": [
        "agency", "lead gen", "pay per lead", "local agency",
        "insider accelerator", "insider group", "land premium clients",
        "get clients", "soowei", "consulting mastery",
    ],
    "copywriting_offers_funnels": [
        "copywriting", "copy skool", "funnel", "vsl", "offer", "jon benson",
        "ai copy", "pitch", "writing workshop", "novelist", "crowbar writing",
        "copy academy",
    ],
    "youtube_social_growth": [
        "youtube", "social", "reels", "shorts", "instagram", "tiktok",
        "faceless", "view shorts", "acs syndicate", "youtube automation",
        "anna hickman", "matt giaro", "substack", "heycreator",
        "make money from facebook", "viral", "100k youtube", "short-form",
        "ethical repost", "review cash engine",
    ],
    "seo_organic_content": [
        "seo", "organic", "google maps", "gsc mastery", "reddit sniper",
        "rank articles", "knowledge graph", "matt giaro passive traffic",
        "ai search", "entity seo",
    ],
    "sales_outreach": [
        "linkedin", "outreach", "sign clients", "calls from linkedin",
        "discovery demo", "ty frankel", "book 2-5 calls",
    ],
    "coaching_consulting": [
        "mindcraft", "coaching", "consulting", "mastermind", "peter crone",
        "emily mcdonald", "vinh giang", "stage bundle", "eckhart tolle",
        "dark night", "transurfing", "renee garcia", "energymaxxing",
        "rich schefren", "zenith mind", "dan koe", "kortex",
    ],
    "productivity_ops": [
        "productivity", "systems", "ops", "second brain", "infrastructure",
        "claude code kit", "vibe coding", "cursor ai", "system kit",
        "30-day cursor",
    ],
    "finance_investing": [
        "credit", "finance", "investing", "credit club", "credit stacking",
    ],
    "business_ideas_research": [
        "business ideas", "side hustle", "freelance", "biz while traveling",
        "1k per day", "5k per month", "genflow", "growth accelerator",
        "heyCreator", "bot to bestseller", "book marketing", "novel fiction",
        "writing autocrit", "ilovecreatives",
    ],
}

HANDLE_MAP: dict[str, str] = {
    "ai_automation": "ai-automation",
    "ai_content_media": "ai-content-media",
    "affiliate_marketing": "affiliate-marketing",
    "ecommerce_dropshipping": "ecommerce-dropshipping",
    "email_marketing": "email-marketing",
    "paid_ads_creative": "paid-ads-creative",
    "lead_gen_agency": "lead-gen-agency",
    "copywriting_offers_funnels": "copywriting-offers-funnels",
    "youtube_social_growth": "youtube-social-growth",
    "seo_organic_content": "seo-organic-content",
    "sales_outreach": "sales-outreach",
    "coaching_consulting": "coaching-consulting",
    "productivity_ops": "productivity-ops",
    "finance_investing": "finance-investing",
    "business_ideas_research": "business-ideas-research",
}

DISPLAY_MAP: dict[str, str] = {
    "ai_automation": "AI Automation & Agents",
    "ai_content_media": "AI Content & Media",
    "affiliate_marketing": "Affiliate Marketing",
    "ecommerce_dropshipping": "Ecommerce & Dropshipping",
    "email_marketing": "Email Marketing",
    "paid_ads_creative": "Paid Ads & Creative",
    "lead_gen_agency": "Lead Gen & Agency",
    "copywriting_offers_funnels": "Copywriting & Funnels",
    "youtube_social_growth": "YouTube & Social Growth",
    "seo_organic_content": "SEO & Organic Content",
    "sales_outreach": "Sales & Outreach",
    "coaching_consulting": "Coaching & Consulting",
    "productivity_ops": "Productivity & Systems",
    "finance_investing": "Finance & Investing",
    "business_ideas_research": "Business Ideas Research",
}


MANUAL_OVERRIDES: dict[str, str] = {
    "0 to 100 - My AI-Powered Content Secrets REPLAY": "ai_content_media",
    "Adrian Per - The Filmmaker's Academy": "ai_content_media",
    "Ai_for_kids_toi_bootcamp": "ai_automation",
    "Albert Shiney - The 1% in AI (Exclusive One)": "ai_automation",
    "Chris Rocheleau - The 5D Ad Course + NeuroCreative Workshop": "paid_ads_creative",
    "Dorian Sydein-Covin - AIprogram - Proven Method to Build & Monetize Your First AI Model to Earn $10K Monthly": "ai_automation",
    "Jody Raynsford - CultBrand Academy": "coaching_consulting",
    "Jon Mac - Elevate (CoursesBetter.com)": "coaching_consulting",
    "Maria Wendt - 24 Courses + Upsell": "youtube_social_growth",
    "Master class_transcript_done": "coaching_consulting",
    "mega": "SKIP",
    "mega-2_transcript_done": "SKIP",
    "Patrick Bet-David – Black Friday Digital Course Mega Bundle 2025": "coaching_consulting",
    "Raw recordings Live classes": "SKIP",
    "Real Estate Video Editing Course By Brad Zeimer": "ai_content_media",
    "Rosanna Mary Horsfall - In Demand Designer": "business_ideas_research",
    "THE Discovery & Demo System Course": "sales_outreach",
    "TK Kader - Unstoppable SaaS GTM Program": "business_ideas_research",
    "Turn Content Into Clients (Done-For-You System)": "youtube_social_growth",
    "Wendy Breakstone – AI-For-Income Accelerator + Vault": "ai_automation",
    "Zac Hansen - Evergreen Ads + Upsells": "paid_ads_creative",
    "The Angel Epoxy Workshop": "business_ideas_research",
}


def classify_folder(name: str) -> str:
    """Return best-fit primary_category or 'UNKNOWN'."""
    if name in MANUAL_OVERRIDES:
        return MANUAL_OVERRIDES[name]
    lower = name.lower()
    scores: dict[str, int] = {}
    for cat, keywords in CATEGORY_KEYWORDS.items():
        score = sum(1 for kw in keywords if kw in lower)
        if score:
            scores[cat] = score
    if not scores:
        return "UNKNOWN"
    return max(scores, key=lambda c: scores[c])


# ---------------------------------------------------------------------------
# Transcript helpers
# ---------------------------------------------------------------------------

def clean_title(filename: str) -> str:
    """Strip extension and leading index numbers for a readable title."""
    stem = Path(filename).stem
    # remove leading digits/dashes/dots
    stem = re.sub(r"^[\d\s\-\.]+", "", stem).strip()
    return stem or Path(filename).stem


def strip_metadata(text: str) -> str:
    """Remove lines beginning with # (metadata headers)."""
    lines = [ln for ln in text.splitlines() if not ln.startswith("#")]
    return "\n".join(lines).strip()


def read_transcript(path: Path) -> tuple[str | None, str]:
    """Return (stripped_content, status). status = READY|EMPTY|ENCODING_ERROR."""
    try:
        raw = path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return None, "ENCODING_ERROR"
    stripped = strip_metadata(raw)
    if not stripped:
        return "", "EMPTY"
    return stripped, "OK"


def estimate_chunks(text: str) -> int:
    words = len(text.split())
    return math.ceil(words / 180)


def first_200_words(text: str) -> str:
    words = text.split()[:200]
    return " ".join(words)


# ---------------------------------------------------------------------------
# File filtering: skip .extracted.txt and .structured.*.txt variants
# ---------------------------------------------------------------------------

def is_canonical_txt(path: Path) -> bool:
    name = path.name
    if ".extracted." in name:
        return False
    if re.search(r"\.structured\.\d+", name):
        return False
    return name.endswith(".txt")


# ---------------------------------------------------------------------------
# Output writers
# ---------------------------------------------------------------------------

def write_brief(out_path: Path, title: str, src: Path, status: str,
                words: int, chunks: int, preview: str) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    if status == "EMPTY":
        content = f"""# {title}

**Source**: `{src}`
**Status**: EMPTY

This file has no content after stripping metadata. Possible causes:
- File is a stub
- File is all-comment (only `#` lines)
- Encoding broke the strip

Skipping. No KB document will be created.
"""
    elif status == "ENCODING_ERROR":
        content = f"""# {title}

**Source**: `{src}`
**Status**: ENCODING_ERROR

File could not be decoded as UTF-8. Skipping.
"""
    elif status == "OVERSIZED":
        content = f"""# {title}

**Source**: `{src}`
**Status**: OVERSIZED
**Word count**: {words:,}
**Estimated chunks**: {chunks}

## Issue

This transcript is estimated to produce {chunks} chunks, exceeding the worker
KNOWLEDGE_MAX_CHUNKS=450 cap. Options:

1. Split the source file into multiple smaller files (~40k words each)
2. Bump worker `KNOWLEDGE_CHUNK_TARGET_TOKENS` from 220 to 400
3. Skip this file (rest of folder still publishes)

## Stripped content preview

{preview}
[...]
"""
    else:
        content = f"""# {title}

**Source**: `{src}`
**Status**: READY
**Word count**: {words:,}
**Estimated chunks**: {chunks}

## Stripped content preview

{preview}
[...]
"""
    out_path.write_text(content, encoding="utf-8")


def write_manifest(out_dir: Path, folder_name: str, src_folder: Path,
                   category: str, handle: str, display: str,
                   rows: list[dict], ts: str) -> None:
    ready = [r for r in rows if r["status"] == "READY"]
    oversized = [r for r in rows if r["status"] == "OVERSIZED"]
    empty = [r for r in rows if r["status"] == "EMPTY"]
    enc_err = [r for r in rows if r["status"] == "ENCODING_ERROR"]

    table_lines = []
    for r in rows:
        table_lines.append(
            f"| {r['status']} | `{r['file']}` | {r['words']:,} | {r['chunks']} |"
        )

    table = "\n".join(table_lines) if table_lines else "_(no files)_"

    notes = []
    if oversized:
        notes.append(f"- **{len(oversized)} OVERSIZED file(s)** will be skipped by the publisher unless split or chunk target is bumped.")
    if empty:
        notes.append(f"- **{len(empty)} EMPTY file(s)** — no content after strip. Review source.")
    if enc_err:
        notes.append(f"- **{len(enc_err)} ENCODING_ERROR file(s)** — not valid UTF-8. Fix encoding before publish.")
    if category == "UNKNOWN":
        notes.append("- **Category UNKNOWN** — operator must assign `primary_category` manually before publish.")
    if not notes:
        notes.append("- No issues detected.")

    notes_text = "\n".join(notes)
    total_chunks = sum(r["chunks"] for r in rows if r["status"] == "READY")

    content = f"""# Prep Manifest — {folder_name}

**Generated**: {ts}
**Source folder (disk)**: `{src_folder}`

## Inferred classification

- `primary_category`: `{category}`
- Handle target: `{handle}`
- Display name: {display}
- Layer: `raw`

## File breakdown

| Status | Count |
|---|---:|
| READY | {len(ready)} |
| OVERSIZED | {len(oversized)} |
| EMPTY | {len(empty)} |
| ENCODING_ERROR | {len(enc_err)} |
| **Total** | **{len(rows)}** |

**Total publishable chunks (READY only)**: ~{total_chunks:,}

## Per-file breakdown

| Status | File | Words | Est. chunks |
|---|---|---:|---:|
{table}

## Notes

{notes_text}

## Next step

See `HANDOFF.md` for the `promote-folders-to-kb` invocation.
"""
    (out_dir / "MANIFEST.md").write_text(content, encoding="utf-8")


def write_handoff(out_dir: Path, folder_name: str, src_folder: Path,
                  category: str, handle: str, ready_count: int,
                  total_chunks: int) -> None:
    cmd = (
        f'bash ~/.claude/skills/promote-folders-to-kb/scripts/batch-promote.sh \\\n'
        f'  --folder-path "{src_folder}" \\\n'
        f'  --category "{category}" \\\n'
        f'  --max-concurrent 1 \\\n'
        f'  --skip-register'
    )
    content = f"""# Handoff to promote-folders-to-kb

Prep package: `{out_dir}`

## Operator review checklist

- [ ] Open `MANIFEST.md` and confirm file counts match expectations
- [ ] Check OVERSIZED count — non-zero means some files won't ship
- [ ] Confirm handle target `{handle}` is correct for this content
- [ ] Confirm `primary_category` = `{category}` is correct

## Run

When ready:

```bash
{cmd}
```

This will:
1. Run dry-run to show the publish plan
2. Pause for operator confirmation
3. POST each READY file to handle `{handle}`
4. Wait for INDEXED
5. Run reconciliation (drift = 0 = clean)

## Expected outcome

- ~{ready_count} documents → handle `{handle}`
- ~{total_chunks:,} total chunks indexed (READY files only)
- Reconcile drift = 0
"""
    (out_dir / "HANDOFF.md").write_text(content, encoding="utf-8")


# ---------------------------------------------------------------------------
# Per-folder processor
# ---------------------------------------------------------------------------

def process_folder(src_folder: Path, ts: str) -> dict:
    folder_name = src_folder.name
    category = classify_folder(folder_name)
    handle = HANDLE_MAP.get(category, "UNKNOWN")
    display = DISPLAY_MAP.get(category, "Unknown")

    # collect all canonical .txt files recursively
    txt_files = sorted(
        [p for p in src_folder.rglob("*.txt") if is_canonical_txt(p)]
    )

    rows: list[dict] = []
    out_dir = OUTPUT_ROOT / folder_name
    out_dir.mkdir(parents=True, exist_ok=True)

    for f in txt_files:
        stripped, status = read_transcript(f)
        if status == "ENCODING_ERROR":
            words, chunks = 0, 0
            preview = ""
            final_status = "ENCODING_ERROR"
        elif status == "EMPTY":
            words, chunks = 0, 0
            preview = ""
            final_status = "EMPTY"
        else:
            words = len(stripped.split())
            chunks = estimate_chunks(stripped)
            preview = first_200_words(stripped)
            final_status = "OVERSIZED" if chunks >= CHUNK_CAP else "READY"

        title = clean_title(f.name)
        # relative path within folder for brief filename
        rel = f.relative_to(src_folder)
        brief_path = out_dir / rel.parent / (rel.stem + ".brief.md")

        write_brief(brief_path, title, f, final_status, words, chunks, preview)

        rows.append({
            "file": f.name,
            "status": final_status,
            "words": words,
            "chunks": chunks,
        })

    write_manifest(out_dir, folder_name, src_folder, category, handle, display, rows, ts)

    ready = [r for r in rows if r["status"] == "READY"]
    total_chunks = sum(r["chunks"] for r in ready)
    write_handoff(out_dir, folder_name, src_folder, category, handle, len(ready), total_chunks)

    return {
        "folder": folder_name,
        "category": category,
        "handle": handle,
        "total": len(rows),
        "ready": len(ready),
        "oversized": len([r for r in rows if r["status"] == "OVERSIZED"]),
        "empty": len([r for r in rows if r["status"] == "EMPTY"]),
        "enc_err": len([r for r in rows if r["status"] == "ENCODING_ERROR"]),
        "chunks": total_chunks,
    }


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> None:
    ts = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    OUTPUT_ROOT.mkdir(parents=True, exist_ok=True)

    folders = sorted([d for d in SOURCE_ROOT.iterdir() if d.is_dir()])
    print(f"Found {len(folders)} source folders under {SOURCE_ROOT}")
    print(f"Output -> {OUTPUT_ROOT}\n")

    summary_rows: list[dict] = []
    unknown_folders: list[str] = []

    for i, folder in enumerate(folders, 1):
        result = process_folder(folder, ts)
        summary_rows.append(result)
        if result["category"] == "UNKNOWN":
            unknown_folders.append(folder.name)
        status_str = (
            f"READY={result['ready']} OVERSIZED={result['oversized']} "
            f"EMPTY={result['empty']} chunks~={result['chunks']}"
        )
        print(f"[{i:3}/{len(folders)}] {folder.name[:60]}")
        print(f"         category={result['category']}  {status_str}")

    # write global summary
    total_ready = sum(r["ready"] for r in summary_rows)
    total_chunks = sum(r["chunks"] for r in summary_rows)
    total_oversized = sum(r["oversized"] for r in summary_rows)
    total_empty = sum(r["empty"] for r in summary_rows)
    total_files = sum(r["total"] for r in summary_rows)

    # group by handle
    by_handle: dict[str, list[dict]] = {}
    for r in summary_rows:
        by_handle.setdefault(r["handle"], []).append(r)

    handle_table = []
    for h, rows in sorted(by_handle.items()):
        fc = len(rows)
        rc = sum(r["ready"] for r in rows)
        cc = sum(r["chunks"] for r in rows)
        handle_table.append(f"| `{h}` | {fc} | {rc} | ~{cc:,} |")

    folder_table = []
    for r in summary_rows:
        flag = " ⚠️" if r["category"] == "UNKNOWN" or r["oversized"] > 0 else ""
        folder_table.append(
            f"| {r['folder'][:55]} | `{r['category']}` | {r['ready']} | {r['oversized']} | ~{r['chunks']:,} |{flag}"
        )

    summary = f"""# Prep Summary — All Folders

**Generated**: {ts}
**Source**: `{SOURCE_ROOT}`
**Folders processed**: {len(folders)}

## Totals

| Metric | Count |
|---|---:|
| Folders | {len(folders)} |
| Total transcript files | {total_files} |
| READY | {total_ready} |
| OVERSIZED | {total_oversized} |
| EMPTY | {total_empty} |
| Est. total chunks (READY) | ~{total_chunks:,} |

## By handle

| Handle | Folders | READY files | Est. chunks |
|---|---:|---:|---:|
{"".join(chr(10)+l for l in handle_table)}

## Unknown category folders ({len(unknown_folders)})

{"None" if not unknown_folders else chr(10).join(f"- {f}" for f in unknown_folders)}

## Per-folder breakdown

| Folder | Category | READY | OVERSIZED | Est. chunks | |
|---|---|---:|---:|---:|---|
{"".join(chr(10)+l for l in folder_table)}
"""

    (OUTPUT_ROOT / "SUMMARY.md").write_text(summary, encoding="utf-8")
    print(f"\n✓ Done. {total_ready} READY files across {len(folders)} folders (~{total_chunks:,} chunks)")
    print(f"  OVERSIZED={total_oversized}  EMPTY={total_empty}  UNKNOWN_CATEGORY={len(unknown_folders)}")
    print(f"  Output: {OUTPUT_ROOT}")
    print(f"  Global summary: {OUTPUT_ROOT / 'SUMMARY.md'}")


if __name__ == "__main__":
    main()
