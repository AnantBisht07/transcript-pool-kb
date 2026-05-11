"""
Second pass: download transcripts from folders skipped by the first script
(nested subfolder structure). Uses mega-find for recursive discovery.
"""
import subprocess
import os
import sys
import io

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

MEGAFIND = "C:/Users/p/AppData/Local/MEGAcmd/mega-find.bat"
MEGAGET  = "C:/Users/p/AppData/Local/MEGAcmd/mega-get.bat"
DATA_DIR = os.path.normpath("C:/transcript-pool-kb/data")
LOG_FILE = "C:/transcript-pool-kb/download_recursive_log.txt"

def is_transcript(path):
    if not path.endswith('.txt'):
        return False
    if '.timestamps.' in path:
        return False
    if path.endswith('.extracted.txt'):
        return False
    if '.structured.' in path:
        return False
    return True

def run_mega_find(folder):
    result = subprocess.run(
        [MEGAFIND, folder],
        capture_output=True, text=True, encoding='utf-8', errors='replace',
        timeout=120
    )
    lines = result.stdout.strip().split('\n')
    return [l.strip() for l in lines if l.strip()]

def run_mega_get(remote_path, local_dir):
    try:
        result = subprocess.run(
            [MEGAGET, remote_path, local_dir + "\\"],
            capture_output=True, text=True, encoding='utf-8', errors='replace',
            timeout=300
        )
        return result.returncode, result.stderr
    except subprocess.TimeoutExpired:
        return -1, "TIMEOUT after 300s"

def safe_makedirs(path):
    # Normalize and strip trailing spaces from each component (Windows issue)
    parts = path.replace('/', os.sep).split(os.sep)
    parts = [p.rstrip() for p in parts]
    cleaned = os.sep.join(parts)
    os.makedirs(cleaned, exist_ok=True)
    return cleaned

log = open(LOG_FILE, 'a', encoding='utf-8')

def logprint(msg):
    print(msg, flush=True)
    log.write(msg + '\n')
    log.flush()

# Read the list of skipped folders from the first download log
skipped_folders = []
with open('C:/transcript-pool-kb/download_log.txt', 'r', encoding='utf-8') as f:
    lines = f.readlines()

for i, line in enumerate(lines):
    if 'No transcript .txt files found' in line:
        for j in range(i-1, max(0, i-3), -1):
            if lines[j].strip().startswith('['):
                folder = lines[j].strip().split('] ', 1)[-1].strip()
                skipped_folders.append(folder)
                break

# Resume from a specific folder index if needed (0-based, set to 0 to start fresh)
RESUME_FROM_IDX = 65  # folder 66 = index 65 (Maria Wendt – Our Ads Course 2.0)

logprint(f"Folders to reprocess (nested structure): {len(skipped_folders)}")
logprint(f"Resuming from index {RESUME_FROM_IDX} ({skipped_folders[RESUME_FROM_IDX][:60]})\n")

total_downloaded = 0
total_failed = 0
total_skipped_existing = 0

for idx, folder in enumerate(skipped_folders[RESUME_FROM_IDX:], RESUME_FROM_IDX + 1):
    logprint(f"[{idx}/{len(skipped_folders)}] {folder[:70]}")

    all_paths = run_mega_find(folder)
    transcript_paths = [p for p in all_paths if is_transcript(p)]

    if not transcript_paths:
        logprint(f"  No transcripts found (folder may contain only videos)")
        continue

    logprint(f"  Found {len(transcript_paths)} transcript files")

    folder_ok = 0
    folder_fail = 0
    folder_existing = 0

    for remote_path in transcript_paths:
        # Normalize remote path separators
        norm_remote = remote_path.replace('\\', '/')
        parts = norm_remote.split('/')
        file_name = parts[-1]
        dir_parts = [p.rstrip() for p in parts[:-1]]  # strip trailing spaces

        # Build local directory
        local_dir = os.path.join(DATA_DIR, *dir_parts)
        local_file = os.path.join(local_dir, file_name.rstrip())

        # Skip if already downloaded
        if os.path.exists(local_file):
            folder_existing += 1
            continue

        try:
            safe_makedirs(local_dir)
        except Exception as e:
            logprint(f"  MKDIR FAILED: {local_dir[:80]} | {e}")
            folder_fail += 1
            continue

        rc, err = run_mega_get(remote_path, local_dir)
        if rc == 0:
            folder_ok += 1
        else:
            folder_fail += 1
            logprint(f"  FAILED: {file_name[:50]} | {err[:80]}")

    logprint(f"  Downloaded {folder_ok} | Already existed {folder_existing} | Failed {folder_fail}")
    total_downloaded += folder_ok
    total_failed += folder_fail
    total_skipped_existing += folder_existing

logprint(f"\n=== DONE ===")
logprint(f"New downloads: {total_downloaded}")
logprint(f"Already existed (skipped): {total_skipped_existing}")
logprint(f"Failed: {total_failed}")
log.close()
