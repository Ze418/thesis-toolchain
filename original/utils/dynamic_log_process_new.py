import os, re, subprocess
from pathlib import Path
from dataclasses import dataclass
import csv

from utils.dynamic_run_new import runValgrind_new




def process_val_log_new(log_gcc, log_clang,TEST_DIR, BIN_GCC,BIN_CLANG,dynamic_log_gcc,dynamic_log_clang,BIN_DIR_VAL,src,csv_out):

    # Match ONLY the headers you care about
    HEADER_RE = re.compile(
        r"^\s*==\d+==\s*(?P<kind>"
        r"(?:Use of uninitialised value)|"
        r"(?:Conditional jump or move depends on uninitialised value\(s\))|"
        r"(?:Invalid (?:read|write) of size)|"
        r"(?:Invalid free)|"
        r"(?:Mismatched free)"
        r")"
    )

    ORIGIN_CREATED_RE = re.compile(r"==\d+==\s+Uninitialised value was created by .*")
    ORIGIN_STACK_RE   = re.compile(r"\s*==\d+==\s+by .* \((?P<file>.*?):(?P<line>\d+)\)")
    ORIGIN_HEAP_RE    = re.compile(r"==\d+==\s+Address .* is .* allocated by thread .*")
    MALLOC_FRAME_RE   = re.compile(r"\s*==\d+==\s+at .* \((?P<file>.*?):(?P<line>\d+)\)")
    GLOBAL_RE         = re.compile(r"==\d+==\s+Uninitialised value was created by a global variable at (?P<file>.*?):(?P<line>\d+)")

    # Use-site frames: "at 0x...: func (file.c:123)"
    FRAME_RE = re.compile(r"\s*==\d+==\s+at .* \((?P<file>.*?):(?P<line>\d+)\)")
    # Optional: variable name hints (works when compiler emits it in DWARF and Valgrind prints it)
    VAR_HINT_RE = re.compile(r"==\d+==\s+.*(?:variable|member)\s+'(?P<var>[^']+)'")

    def norm(s: str) -> str:
        return s.strip()

    @dataclass(frozen=True)
    class VgWarn:
        kind: str
        use_file: str|None
        use_line: int|None
        decl_file: str|None
        decl_line: int|None
        var: str|None
        caller_file: str|None = None
        caller_line: int|None = None
        alloc_file: str|None = None
        alloc_line: int|None = None

    BAD_MEMORY_KINDS = {"InvalidRead", "InvalidWrite", "InvalidFree", "MismatchedFree"}
    UNINIT_KINDS     = {"UninitValue", "UninitCondJump"}

    def category_of(kind: str) -> str:
        if kind in BAD_MEMORY_KINDS: return "BadMemory"
        if kind in UNINIT_KINDS:     return "Uninit"
        return "Other"

    def norm_key_file(s):  # wrapper to be explicit
        return norm(s) if s else s

    def key_for_badmemory(w: VgWarn):
        # 1) If we found a heap allocation origin, key by that site
        if w.alloc_file and w.alloc_line:
            return ("BadMemoryAlloc", norm_key_file(w.alloc_file), int(w.alloc_line), w.kind)
        # 2) Otherwise, use the use-site + immediate caller (if available)
        if w.use_file and w.use_line:
            return ("BadMemoryUse", norm_key_file(w.use_file), int(w.use_line),w.kind)
        return None

    def key_for_uninit(w: VgWarn):
        # uninit with origin -> origin key; else tag as UninitNoOrigin at use site
        if w.decl_file and w.decl_line:
            return ("UninitOrigin", norm_key_file(w.decl_file), int(w.decl_line), w.kind)
        if w.use_file and w.use_line:
            return ("UninitNoOrigin", norm_key_file(w.use_file), int(w.use_line),w.kind)
        return None

    def best_key(w: VgWarn):
        cat = category_of(w.kind)
        if cat == "BadMemory":
            return key_for_badmemory(w)
        if cat == "Uninit":
            return key_for_uninit(w)
        # fallback for others: prefer origin, else use-site
        if w.decl_file and w.decl_line:
            return ("OtherOrigin", norm_key_file(w.decl_file), int(w.decl_line), w.kind)
        if w.use_file and w.use_line:
            return ("OtherUse", norm_key_file(w.use_file), int(w.use_line), w.kind)
        return None

            
    def parse_block(block_lines: list[str]) -> VgWarn|None:
        kind = None
        use_file = use_line = None
        decl_file = decl_line = None
        var = None

        # 1) header = error kind
        m0 = HEADER_RE.search(block_lines[0].strip())
        if not m0:
            # Not a memcheck error header we care about
            return None
        kind_raw = m0.group("kind")
        # Optional normalization (so keys are stable)
        if kind_raw.startswith("Invalid read"):
            kind = "InvalidRead"
        elif kind_raw.startswith("Invalid write"):
            kind = "InvalidWrite"
        elif kind_raw.startswith("Use of uninitialised value"):
            kind = "UninitValue"
        elif kind_raw.startswith("Conditional jump or move depends on uninitialised"):
            kind = "UninitCondJump"
        elif kind_raw.startswith("Invalid free"):
            kind = "InvalidFree"
        elif kind_raw.startswith("Mismatched free"):
            kind = "MismatchedFree"
        else:
            kind = kind_raw  # fallback



        frames = []  # [(file, line, func)?] we at least need file/line
        for ln in block_lines[1:]:
            m = FRAME_RE.search(ln)   # use .search, not .match
            if m:
                frames.append((m.group("file"), int(m.group("line"))))

        use_file = use_line = caller_file = caller_line = None
        if frames:
            use_file, use_line = frames[0]
            if len(frames) > 1:
                caller_file, caller_line = frames[1]

        # origin/alloc detection
        decl_file = decl_line = var = None
        alloc_file = alloc_line = None
        for i, ln in enumerate(block_lines):
            if ORIGIN_CREATED_RE.search(ln) or GLOBAL_RE.search(ln) or ORIGIN_HEAP_RE.search(ln):
                mv = VAR_HINT_RE.search(ln)
                if mv and not var:
                    var = mv.group("var")
                # for stack/global origin, grab next frame as decl
                for ln2 in block_lines[i+1:]:
                    ms = ORIGIN_STACK_RE.search(ln2) or GLOBAL_RE.search(ln2) or FRAME_RE.search(ln2)
                    if ms:
                        decl_file, decl_line = ms.group("file"), int(ms.group("line"))
                        break
                break

        # explicit heap allocation origin (“was created by a heap allocation”)
        for i, ln in enumerate(block_lines):
            if ORIGIN_HEAP_RE.search(ln):
                for ln2 in block_lines[i+1:]:
                    mm = FRAME_RE.search(ln2)
                    if mm:
                        alloc_file, alloc_line = mm.group("file"), int(mm.group("line"))
                        break
                break

        return VgWarn(kind, use_file, use_line, decl_file, decl_line, var,
                    caller_file=caller_file, caller_line=caller_line,
                    alloc_file=alloc_file, alloc_line=alloc_line)

    def unique_valgrind_warnings(blocks: list[list[str]]) -> set[tuple]:
        """Return a set of unique keys across all blocks (strict preferred, lenient fallback)."""
        seen: set[tuple] = set()
        for b in blocks:
            w = parse_block(b)
            if not w: 
                continue
            key = best_key(w)
            if key:
                seen.add(key)
        return seen


    base_names_clang = {
      d for d in os.listdir(log_clang)
    if os.path.isdir(os.path.join(log_clang, d))}
    base_names_gcc = {
      d for d in os.listdir(log_gcc)
    if os.path.isdir(os.path.join(log_gcc, d))}



    blocks_gcc, blocks_clang,program_incorrect = runValgrind_new(log_gcc, log_clang,TEST_DIR, BIN_GCC,BIN_CLANG,dynamic_log_gcc,dynamic_log_clang,BIN_DIR_VAL)

    # program_seen_clang: program -> set of unique warning keys (deduplication)
    program_seen_clang: dict[str, set[tuple]] = {}

    # program_all_clang: program -> list of all keys ever reported (raw, with duplicates)
    program_all_clang: dict[str, list[tuple]] = {}


    # program_seen_clang: program -> set of unique warning keys (deduplication)
    program_seen_gcc: dict[str, set[tuple]] = {}

    # program_all_clang: program -> list of all keys ever reported (raw, with duplicates)
    program_all_gcc: dict[str, list[tuple]] = {}

    program_incorrect = set()

    
    for prog_name in base_names_gcc:
        block_gcc = blocks_gcc.get(prog_name)
        all_keys_gcc = program_all_gcc.setdefault(prog_name, [])
        seen_gcc = program_seen_gcc.setdefault(prog_name, set()) 
        case_keys_gcc  = unique_valgrind_warnings(block_gcc) 
        seen_gcc |= case_keys_gcc
        all_keys_gcc.extend(case_keys_gcc)

    for prog_name in base_names_clang:
        block_clang = blocks_clang.get(prog_name)
        all_keys_clang = program_all_clang.setdefault(prog_name, [])
        seen_clang = program_seen_clang.setdefault(prog_name, set())
        case_keys_clang  = unique_valgrind_warnings(block_clang) 
        seen_clang |= case_keys_clang
        all_keys_clang.extend(case_keys_clang)


    gcc_counts = 0

    for prog, keys in program_seen_gcc.items():
        if(len(keys) != 0):
            print(f"🔎 {prog}: {len(keys)} unique gcc errors")
            gcc_counts = gcc_counts+ len(keys)
            for key in keys:
                print(f"{key}\n")
    print(f"gcc found {gcc_counts} unique errors")
    clang_counts = 0

    for prog, keys in program_seen_clang.items():
        if(len(keys) != 0):
            print(f"🔎 {prog}: {len(keys)} unique clang errors")
            clang_counts =clang_counts + len(keys)
            for key in keys:
                print(f"{key}\n")
    print(f"clang found {clang_counts} unique errors")
    

    def normalize_error_tuple(t):
        """(file_or_path, line, kind) -> (basename, line, kind)"""
        cat,file_or_path, line, kind = t
        return (cat,os.path.basename(file_or_path), line, kind)

    def normalize_error_dict(err_dict):
        """
        Dict[str, Set[Tuple[str,int,str]]] -> same shape, but file element basenamed.
        """
        norm = {}
        for prog, errs in err_dict.items():
            norm[prog] = { normalize_error_tuple(e) for e in errs }
        return norm


    program_seen_gcc_norm   = normalize_error_dict(program_seen_gcc)
    program_seen_clang_norm = normalize_error_dict(program_seen_clang)
    mergederror = set()

    for errs in program_seen_gcc_norm.values():
        mergederror.update(errs)
    for errs in program_seen_clang_norm.values():
        mergederror.update(errs)

    print("Unique errors from both GCC and Clang:\n")
    for cat, file, line, kind in mergederror:
        print(f"{cat},{file} {line} {kind}")


  

    # ---- helpers ----
    def build_index(src_root: Path) -> dict[str, list[Path]]:
        """basename -> [absolute paths]"""
        idx: dict[str, list[Path]] = {}
        for p in src_root.rglob("*.c"):
            idx.setdefault(p.name, []).append(p)
        return idx

    def get_code_line(index: dict[str, list[Path]],
                    cache: dict[Path, list[str]],
                    program_basename: str,
                    lineno: int) -> str:
        """Return exact source line (1-based), or an error marker."""
        matches = index.get(program_basename, [])
        if not matches:
            return "<FILE_NOT_FOUND>"
        src_path = matches[0]  # policy: first match
        if src_path not in cache:
            try:
                cache[src_path] = src_path.read_text(encoding="utf-8", errors="replace").splitlines()
            except OSError as e:
                return f"<IO_ERROR:{e}>"
        lines = cache[src_path]
        if not (1 <= lineno <= len(lines)):
            return f"<LINE_OUT_OF_RANGE:{lineno}/{len(lines)}>"
        return lines[lineno - 1]

    index = build_index(Path(src)) 
    cache: dict[Path, list[str]] = {}
    big_dict = {
        "gcc": program_seen_gcc_norm,
        "clang": program_seen_clang_norm,
    }
    os.makedirs(os.path.dirname(csv_out), exist_ok=True)
    with open(csv_out, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        # NOTE: fixed your header (you missed a comma between KeyType and ErrorKind)
        w.writerow(["Compiler", "Program", "Line", "KeyType", "ErrorKind", "CodeLine"])

        for compiler, errors in big_dict.items():
            for prog_name, unique_keys in errors.items():
                # unique_keys expected: iterable of (cat, file, line, kind)
                for cat, file, line, kind in (unique_keys or []):
                    # Program column: use the file/basename carried in the tuple (as in your code).
                    # If you prefer the dict key, swap `file` -> `prog_name`.
                    try:
                        lineno = int(line)
                    except Exception:
                        code = f"<BAD_LINE_NUMBER:{line}>"
                    else:
                        code = get_code_line(index, cache, file, lineno)
                    w.writerow([compiler, file, line, cat, kind, code])

        # footer comments
        f.write(f"# no correct test suites available for programs {program_incorrect}\n")
        f.write(f"# found errors : {len(mergederror)}\n")
