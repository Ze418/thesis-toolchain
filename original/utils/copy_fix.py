
#!/usr/bin/env python3
from pathlib import Path
import csv
import shutil
import sys

REQUIRED_EXT   = ".c"
ALLOWED_EXTS   = {".c", ".i", ".yml"}
SUPPLEMENT_EXTS = [".i", ".yml"]
HEADER_LINE = '#include "randomizer.h"\n'
DRY_RUN = False
def read_program_names(csv_path: Path) -> list[str]:
    """Read the 2nd column (Program)."""
    programs: list[str] = []
    with csv_path.open(newline="", encoding="utf-8") as f:
        reader = csv.reader(f)
        first = True
        for row in reader:
            if not row or len(row) < 2:
                continue
            if first:
                first = False
                if row[1].strip().lower() == "program":
                    continue  # skip header
            prog = row[1].strip()
            if prog:
                programs.append(prog)
    return programs

def build_src_index(src: Path) -> dict[str, list[Path]]:
    """Map lowercase filenames to paths under src."""
    index: dict[str, list[Path]] = {}
    for ext in ALLOWED_EXTS:
        for p in src.rglob(f"*{ext}"):
            index.setdefault(p.name.lower(), []).append(p)
    return index

def inject_header(c_file: Path, header_line: str):
    """
    Insert '#include "randomizer.h"' at the top of each C file,
    only if it's not already present.
    """
    try:
        text = c_file.read_text(encoding="utf-8")
    except Exception as e:
        print(f"[WARN] Could not read {c_file}: {e}")
        return

    if "randomizer.h" in text:
        print(f"[SKIP] Header already present in {c_file}")
        return

    # Add header after shebang or comments, if any
    new_text = f"{header_line}\n{text}"
    try:
        c_file.write_text(new_text, encoding="utf-8")
        print(f"[ADD] Injected header into {c_file}")
    except Exception as e:
        print(f"[ERROR] Could not write header to {c_file}: {e}")

def fix(CSV_PATH, src,des ):
    if not CSV_PATH.is_file():
        print(f"ERROR: CSV not found: {CSV_PATH}", file=sys.stderr)
        sys.exit(2)
    if not src.is_dir():
        print(f"ERROR: src not a directory: {src}", file=sys.stderr)
        sys.exit(2)
    des.mkdir(parents=True, exist_ok=True)

    programs_raw = read_program_names(CSV_PATH)
    programs = sorted({p for p in programs_raw if p.lower().endswith(REQUIRED_EXT)})
    if not programs:
        print(f"No program names ending with {REQUIRED_EXT} were found in the CSV.")
        sys.exit(0)

    print(f"Indexing source tree under {src} ...")
    index = build_src_index(src)

    report_rows = [("Program", "MatchesFound", "DestinationFiles")]
    total_copied = 0
    total_missing = 0

    for prog in programs:
        base_name = Path(prog).name
        key_c = base_name.lower()
        stem = Path(base_name).stem
        candidate_keys = [key_c] + [f"{stem}{ext}".lower() for ext in SUPPLEMENT_EXTS]

        matched_files = []
        seen_srcs = set()
        for key in candidate_keys:
            for src_file in index.get(key, []):
                if src_file in seen_srcs:
                    continue
                seen_srcs.add(src_file)
                matched_files.append(src_file)

        if not matched_files:
            report_rows.append((prog, "0", ""))
            total_missing += 1
            print(f"[MISS] {prog}")
            continue

        copied_paths: list[str] = []
        for src_file in matched_files:
            try:
                rel = src_file.relative_to(src)
            except ValueError:
                rel = Path(src_file.name)
            dest_file = des / rel
            if not DRY_RUN:
                dest_file.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src_file, dest_file)
                # --- inject header only for .c files ---
                if dest_file.suffix == ".c":
                    inject_header(dest_file, HEADER_LINE)
            copied_paths.append(str(dest_file))
            print(f"[COPY] {src_file} -> {dest_file}")
            total_copied += 1

        report_rows.append((prog, str(len(matched_files)), ";".join(copied_paths)))

    report_path = des / "copy_report.csv"
    with report_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerows(report_rows)

    print("\nDone.")
    print(f"Programs requested: {len(programs)}")
    print(f"Files copied: {total_copied}" + (" (dry-run)" if DRY_RUN else ""))
    print(f"Programs with no matches: {total_missing}")
    print(f"Report written to: {report_path}")

