import shutil
from pathlib import Path
import pandas as pd
import re, shutil
def categorize(bench_root: Path, target_dir: Path, subfolders: list[str], keywords: list[str]):
    keywords = re.compile(r"coverage-conditions|coverage-statements|coverage-branches|coverage-error-call")

    log = []
    # Loop through specified subfolders
    for folder in subfolders:
        src_dir = bench_root/ folder
        log.append(f"🔍 Scanning: {src_dir}")
        for yml_file in src_dir.glob("*.yml"):
            if yml_file.is_file():
                with open(yml_file, 'r') as f:
                    content = f.read()
                    if keywords.search(content):
                        base_name = yml_file.stem
                        c_file = src_dir / f"{base_name}.c"
                        i_file = src_dir / f"{base_name}.i"

                        shutil.copy(yml_file, target_dir)
                        log.append(f"📄 Copied: {yml_file}")

                        if c_file.exists():
                            shutil.copy(c_file, target_dir)
                            log.append(f"✅ Copied: {c_file}")
                        else:
                            log.append(f"❌ No matching .c file: {c_file}")

                        if i_file.exists():
                            shutil.copy(i_file, target_dir)
                            log.append(f"✅ Copied: {i_file}")
                        else:
                            log.append(f"❌ No matching .i file: {i_file}")

    log.append(f" Done! All relevant .yml and .c/.i files copied to: {target_dir}")



