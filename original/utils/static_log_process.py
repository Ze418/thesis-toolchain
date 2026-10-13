import os, re, glob
from dataclasses import dataclass
import csv
from pathlib import Path




# 1) ANSI same as before
ANSI = re.compile(r"\x1b\[[0-9;]*m")

# 2) Parse file/line[/col]/level/msg once; col is optional now
LINE_RE = re.compile(
    r'^(?P<file>[^:\n]+):(?P<line>\d+)(?::(?P<col>\d+))?\s*:\s*'
    r'(?P<level>warning|note|error)\s*:\s*(?P<msg>.*)$'
)

VAR_IN_MSG = re.compile(r"[‘'](?P<var>[^’']+)[’']")
UNINIT = re.compile(r"(?:uninitiali[sz]ed|-W(?:maybe-)?uninitialized)", re.I)

# 3) WARNING var extractors (these work on msg)
CLANG_VAR = re.compile(
    r"variable\s+[‘'](?P<var>[^’']+)[’']\s+(?:is|was|is.*?when)\s+uninitializ", re.I
)
GCC_VAR = re.compile(
    r"[‘'](?P<var>[^’']+)[’']\s+(?:is|may be)\s+used\s+uninitializ", re.I
)

# 4) NOTE decl extractors — MATCH *ONLY* THE MESSAGE TEXT
NOTE_DECL_MSG_1 = re.compile(
    r"\b(?:variable\s+)?[‘'](?P<var>[A-Za-z_]\w*)[’']\s+(?:is\s+)?(?:declared|defined)\s+here\b",
    re.I,
)
NOTE_DECL_MSG_2 = re.compile(
    r"\binitialize\s+the\s+variable\s+[‘'](?P<var>[A-Za-z_]\w*)[’']\s+to\s+silence\s+this\s+warning\b",
    re.I,
)
NOTE_DECL_GCC = re.compile(
    r"[‘'](?P<var>[A-Za-z_]\w*)[’']\s+was\s+declared\s+here\b",
    re.I,
)

def _norm_file(p: str) -> str:
    return os.path.basename(p or "").strip()

def _norm_var(v: str) -> str:
    return (v or "").strip().lstrip("*&").rstrip("[]").lower()

def var_from(msg: str,dir) -> str | None:
    for rx in (CLANG_VAR, GCC_VAR, VAR_IN_MSG):dir
@dataclass
class Warn:
    key_type: str
    use_file: str
    use_line: int
    var: str | None
    decl_file: str | None = None
    decl_line: int | None = None

    def strict_key(self):
        # 5) Use explicit None checks
        if self.decl_file is not None and self.decl_line is not None:
            return ("decl", _norm_file(self.decl_file), int(self.decl_line), _norm_var(self.var or ""))
        return ("use", _norm_file(self.use_file), int(self.use_line), _norm_var(self.var or ""))
    





def collect_unique_uninit_by_origin(root: str,work_dir:str) -> set[tuple]:
    per_prog = set()
    for log_path in glob.glob(os.path.join(root, "*","*.log")):
        print("FOUND:", log_path,"\n")
        program = os.path.basename(os.path.dirname(log_path))
        print(program,"\n")
        current: Warn|None = None
        matched_lines = 0
        kept_warnings = 0
        with open(log_path, encoding="utf-8", errors="ignore") as f:        
            for raw in f:
                line_clean = ANSI.sub("", raw.rstrip("\n"))
                m = LINE_RE.match(line_clean)
                if not m: 
                    continue
                matched_lines += 1

                file  = m.group("file")
                line  = int(m.group("line"))
                level = (m.group("level") or "").lower()
                msg   = m.group("msg") or ""

                if level == "warning":
                    # flush previous
                    if current:
                        per_prog.add(current.strict_key())
                        kept_warnings += 1
                        print(f"{program}: {file}:{line}: {msg}")
                        current = None

                    if not UNINIT.search(msg):
                        print(f"[skip non-uninit] {program}: {file}:{line}: {msg}")
                        continue

                    current = Warn("use", use_file=file, use_line=line, var=var_from(msg,dir))

                elif level == "note" and current:
                    # Try each regex against the NOTE MESSAGE (not the whole line, since you already split)
                    m = NOTE_DECL_MSG_1.search(msg) or NOTE_DECL_MSG_2.search(msg) or NOTE_DECL_GCC.search(msg)
                    if current and m:
                        noted_var = _norm_var(m.group("var"))
                        cur_var   = _norm_var(current.var or "")
                        if (cur_var and noted_var and cur_var == noted_var) or (not cur_var):
                            current.decl_file = file      # use parsed file from LINE_RE
                            current.decl_line = line      # use parsed line from LINE_RE
                            current.key_type  = "decl"
                            if not current.var:
                                current.var = noted_var
                            
                            else:
                                    # optional: see why it didn't attach
                                    print(f"[note var mismatch] want={cur_var!r} got={noted_var!r} at {file}:{line}")
                
            # flush last
            if current:
                per_prog.add(current.strict_key())
                kept_warnings += 1

        print(f"[{program}] matched_lines={matched_lines} kept_uninit_blocks={kept_warnings} ")
    return per_prog



def build_index(src_root: Path) -> dict[str, list[Path]]:
    """Index *.c files by basename (case-sensitive)."""
    idx: dict[str, list[Path]] = {}
    for p in src_root.rglob("*.c"):
        idx.setdefault(p.name, []).append(p)
    return idx

def uniques_to_rows(uniques, compiler: str):
    """Convert your tuple form (Type, Program, Line, Var) into row dicts."""
    rows = []
    # stable ordering (file, line, type, var)
    for p in sorted(uniques, key=lambda t: (t[1], t[2], t[0], t[3])):
        rows.append({
            "Program":  p[1],
            "Compiler": compiler,
            "Type":     p[0],
            "Line":     int(p[2]),
            "Variable": p[3],
        })
    return rows


def log_process(src,gcc_log,clang_log,out_dir,work_dir):

        gcc_uniques   = collect_unique_uninit_by_origin(gcc_log,work_dir)
        clang_uniques = collect_unique_uninit_by_origin(clang_log,work_dir)

        all_rows = []
        all_rows += uniques_to_rows(gcc_uniques,   "gcc")
        all_rows += uniques_to_rows(clang_uniques, "clang")


        index = build_index(src)
        print(f"Found {sum(len(v) for v in index.values())} .c files (by basename)")

        file_cache: dict[Path, list[str]] = {}
        missing_files = bad_lines = updated = 0

        for row in all_rows:
            prog = (str(row.get("Program") or "")).strip()
            line_no = row.get("Line")

            row["CodeLine"] = ""  # default
            if not prog or line_no in (None, ""):
                continue

            try:
                lineno = int(line_no)
            except Exception:
                row["CodeLine"] = f"<BAD_LINE_NUMBER:{line_no}>"
                bad_lines += 1
                continue

            matches = index.get(prog, [])
            if not matches:
                row["CodeLine"] = "<FILE_NOT_FOUND>"
                missing_files += 1
                continue

            src_path = matches[0]  # policy: first match
            if src_path not in file_cache:
                try:
                    with src_path.open(encoding="utf-8", errors="replace") as sf:
                        file_cache[src_path] = sf.readlines()
                except OSError as e:
                    row["CodeLine"] = f"<IO_ERROR:{e}>"
                    missing_files += 1
                    continue

            lines = file_cache[src_path]
            if not (1 <= lineno <= len(lines)):
                row["CodeLine"] = f"<LINE_OUT_OF_RANGE:{lineno}/{len(lines)}>"
                bad_lines += 1
                continue

            row["CodeLine"] = lines[lineno - 1].rstrip("\r\n")
            updated += 1

        # -------- 3) Write a single CSV (no intermediate file) --------
        mode = "a" if out_dir.exists() else "w"
        with out_dir.open(mode, newline="", encoding="utf-8") as f:
            w = csv.DictWriter(
                f,
                fieldnames=["Program", "Compiler", "Type", "Line", "Variable", "CodeLine"],
                extrasaction="ignore"
            )
            w.writeheader()
            w.writerows(all_rows)

        print(f"Done. Wrote {len(all_rows)} rows → {out_dir}")
        print(f"Enriched lines: {updated}, missing files: {missing_files}, bad/out-of-range lines: {bad_lines}")


        return gcc_uniques, clang_uniques