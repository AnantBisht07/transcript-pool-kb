import subprocess
import os
import sys
import io

# Force UTF-8 output
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

MEGACMD = "C:/Users/p/AppData/Local/MEGAcmd/mega-ls.bat"
MEGAGET = "C:/Users/p/AppData/Local/MEGAcmd/mega-get.bat"
DATA_DIR = "C:/transcript-pool-kb/data"
FOLDERS_FILE = "C:/transcript-pool-kb/existing_folders.txt"
LOG_FILE = "C:/transcript-pool-kb/download_log.txt"

def run_mega_ls(folder):
    result = subprocess.run(
        [MEGACMD, folder],
        capture_output=True, text=True, encoding='utf-8', errors='replace'
    )
    return result.stdout.strip().split('\n')

def run_mega_get(remote_path, local_dir):
    result = subprocess.run(
        [MEGAGET, remote_path, local_dir],
        capture_output=True, text=True, encoding='utf-8', errors='replace'
    )
    return result.returncode, result.stdout, result.stderr

with open(FOLDERS_FILE, 'r', encoding='utf-8') as f:
    folders = [line.strip() for line in f if line.strip()]

log = open(LOG_FILE, 'w', encoding='utf-8')

def logprint(msg):
    print(msg, flush=True)
    log.write(msg + '\n')
    log.flush()

logprint(f"Processing {len(folders)} folders...\n")

success_count = 0
fail_count = 0
skipped_count = 0

for i, folder in enumerate(folders, 1):
    logprint(f"[{i}/{len(folders)}] {folder[:70]}")
    
    # Create local folder
    local_folder = os.path.join(DATA_DIR, folder)
    os.makedirs(local_folder, exist_ok=True)
    
    # List files in MEGA folder
    lines = run_mega_ls(folder)
    
    # Filter for .txt files that are NOT timestamps files
    txt_files = []
    for line in lines:
        line = line.strip()
        if line.endswith('.txt') and '.timestamps.' not in line:
            txt_files.append(line)
    
    if not txt_files:
        logprint(f"  No transcript .txt files found, skipping.")
        skipped_count += 1
        continue
    
    logprint(f"  Found {len(txt_files)} transcript files")
    
    # Download each txt file
    folder_success = 0
    folder_fail = 0
    for txt_file in txt_files:
        remote_path = f"{folder}/{txt_file}"
        rc, out, err = run_mega_get(remote_path, local_folder + "/")
        if rc == 0:
            folder_success += 1
        else:
            folder_fail += 1
            logprint(f"  FAILED: {txt_file[:60]} | {err[:80]}")
    
    logprint(f"  Downloaded {folder_success}/{len(txt_files)}")
    success_count += folder_success
    fail_count += folder_fail

logprint(f"\n=== DONE ===")
logprint(f"Total transcripts downloaded: {success_count}")
logprint(f"Total failed: {fail_count}")
logprint(f"Folders skipped (no txt): {skipped_count}")
log.close()
