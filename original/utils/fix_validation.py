import os, re, subprocess
import xml.etree.ElementTree as ET
from pathlib import Path
from dataclasses import dataclass
import csv

SRC_DIR="/home/l/lize/Documents/sv-benchmarks/fix-project/Arrays/c_new"
clang_output =Path("/home/l/lize/Documents/sv-benchmarks/fix-project/Arrays/c_new/compile/clang/output")
gcc_output =Path("/home/l/lize/Documents/sv-benchmarks/fix-project/Arrays/c_new/compile/gcc/output")
TEST_DIR = "/home/l/lize/Documents/sv-benchmarks/Arrayst"        #
VERIFIER_PATH = "/home/l/lize/Documents/sv-benchmarks/fix-project/Arrays/utils/verifier.c"  # Path to verifier stub
RANDOMIZER_PATH = "/home/l/lize/Documents/sv-benchmarks/fix-project/Arrays/utils/randomizer.c"
H_PATH = "/home/l/lize/Documents/sv-benchmarks/fix-project/Arrays/utils/randomizer.h"
BIN_GCC        = Path("/home/l/lize/Documents/sv-benchmarks/fix-project/Arrays/c_new/compile/gcc/output/bin")
BIN_CLANG      = Path("/home/l/lize/Documents/sv-benchmarks/fix-project/Arrays/c_new/compile/clang/output/bin")

log_gcc = "/home/l/lize/Documents/sv-benchmarks/fix-project/Arrays/c_new/valgrind/output/gcc" 
log_clang="/home/l/lize/Documents/sv-benchmarks/fix-project/Arrays/c_new/valgrind/output/clang" 
# Path to verifier stub
BIN_DIR ="/home/l/lize/Documents/sv-benchmarks/fix-project/Arrays/c_new/valgrind/build/bin"

# Ensure output directories exist
os.makedirs(gcc_output, exist_ok=True)
os.makedirs(clang_output, exist_ok=True)
os.makedirs(BIN_GCC, exist_ok=True)
os.makedirs(BIN_CLANG, exist_ok=True)
os.makedirs(log_clang, exist_ok=True)
os.makedirs(log_gcc , exist_ok=True)


for p in (gcc_output, clang_output, BIN_GCC, BIN_CLANG):
    p.mkdir(parents=True, exist_ok=True)

UNINIT_RX = re.compile(r"uninitiali[sz]ed|maybe-?uninitiali[sz]ed", re.I)

def run(cmd):
    r = subprocess.run(cmd, text=True, capture_output=True)
    return r.returncode, r.stdout, r.stderr

def compile_only(compiler, src, obj_out):
    flags = ["-std=c11","-O2","-g","-Wall","-Wuninitialized","-fno-diagnostics-color","-I",str(H_PATH),"-c","-o", str(obj_out)]
    if compiler == "gcc":
        flags.insert(flags.index("-Wuninitialized")+1, "-Wmaybe-uninitialized")
    return run([compiler] + flags + [src])

def link_exe(compiler, src, exe_out):
    flags = ["-std=c11","-O2","-g","-fno-diagnostics-color","-o", str(exe_out)]
    return run([compiler] + flags + [src, RANDOMIZER_PATH, VERIFIER_PATH])

def rel_from_src(path):
    return Path(os.path.relpath(path, SRC_DIR))

found_any = 0

for root, _, files in os.walk(SRC_DIR):
    for fn in files:
        if not fn.endswith(".c"):
            continue
        src = Path(root) / fn
        rel = rel_from_src(src)
        rel_noext = rel.with_suffix("")  # strip .c

        # 1) compile-only to collect diagnostics per compiler
        for compiler, warn_root, bin_root in (
            ("gcc",   gcc_output,   BIN_GCC),
            ("clang", clang_output, BIN_CLANG),
        ):
            obj_out = bin_root / rel.with_suffix(".o")
            obj_out.parent.mkdir(parents=True, exist_ok=True)

            rc, so, se = compile_only(compiler, str(src), obj_out)
            warn_text = so + se  # some toolchains mix, but usually stderr

            if UNINIT_RX.search(warn_text):
                found_any += 1
                # write warnings log next to program name
                log_dir = warn_root / rel_noext
                log_dir.mkdir(parents=True, exist_ok=True)
                (log_dir / f"{compiler}_warnings.log").write_text(warn_text)

            # 2) optional: try linking to exe (for later valgrind), but only if compile succeeded
            # 2) optional: try linking to exe (for later valgrind), but only if compile succeeded
            if rc == 0:
                exe_name = (bin_root / rel_noext).with_suffix(f".{compiler}")
                exe_name.parent.mkdir(parents=True, exist_ok=True)          # ensure bin dir
                rc2, so2, se2 = link_exe(compiler, str(src), exe_name)
                if rc2 != 0:
                    log_dir = warn_root / rel_noext
                    log_dir.mkdir(parents=True, exist_ok=True)              # <-- ensure log dir
                    (log_dir / f"{compiler}_link_errors.log").write_text(so2 + se2)


if not found_any:
    print("No uninitialized warnings found by either GCC or Clang.")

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

def extract_blocks(stderr: str):
    lines = stderr.splitlines()
    blocks, cur = [], None
    for ln in lines:
        if HEADER_RE.search(ln):        # start a new block we care about
            if cur:
                blocks.append(cur)
            cur = [ln]
        elif cur is not None:           # inside a matching block
            cur.append(ln)
            if ln.strip() == "":        # blank line ends the block
                blocks.append(cur)
                cur = None
        # if ln doesn't match header and we're not inside a block, ignore it
    if cur:                             # flush trailing block w/o blank line
        blocks.append(cur)
    return blocks



def extract_inputs(xml_path):
    try:
        root = ET.parse(xml_path).getroot()
        return [inp.text.strip() for inp in root.findall(".//input")]
    except Exception as e:
        print(f" Error parsing {xml_path}: {e}")
        return []
    


base_names_clang = {
    d for d in os.listdir(clang_output)
    if os.path.isdir(os.path.join(clang_output, d)) and d != "bin"
}
base_names_gcc = {
    d for d in os.listdir(gcc_output)
    if os.path.isdir(os.path.join(gcc_output, d)) and d != "bin"
}




# program_seen_clang: program -> set of unique warning keys (deduplication)
program_seen_clang: dict[str, set[tuple]] = {}

# program_all_clang: program -> list of all keys ever reported (raw, with duplicates)
program_all_clang: dict[str, list[tuple]] = {}


# program_seen_clang: program -> set of unique warning keys (deduplication)
program_seen_gcc: dict[str, set[tuple]] = {}

# program_all_clang: program -> list of all keys ever reported (raw, with duplicates)
program_all_gcc: dict[str, list[tuple]] = {}

program_incorrect = set()

for prog_name in base_names_clang:
        full_c_path = os.path.join(SRC_DIR, prog_name+ ".c")
        # Find test cases folder named after the base C file name
        prog_test_dir = os.path.join(TEST_DIR, prog_name)
        # choose suffix based on compiler
        suffix = ".clang"
        # target object path
        obj_path = os.path.join(BIN_CLANG, prog_name + ".c" +suffix)
        Path(os.path.dirname(obj_path)).mkdir(parents=True, exist_ok=True)
        if not os.path.isdir(prog_test_dir) :
            print(f"No test dir for {prog_name}")
            program_incorrect.add(prog_name)
            continue
        log_path = os.path.join(log_clang, f"{prog_name}.log")
        seen = program_seen_clang.setdefault(prog_name, set())
        all_keys = program_all_clang.setdefault(prog_name, [])
        with open(log_path, "w") as log_file:
            for xml in sorted(os.listdir(prog_test_dir)):
                if not xml.endswith(".xml") or xml == "metadata.xml":
                    continue
                inputs = extract_inputs(os.path.join(prog_test_dir, xml))
                if(inputs==[]):
                    print(f"No test for {prog_name}")
                    continue
                input_txt_path = os.path.join(BIN_DIR, "input.txt")
                with open(input_txt_path, "w") as f:
                    f.write("\n".join(inputs) + "\n")
                log_file.write(f"Test Case: {xml}\nInputs: {inputs}\n---\n")
                # Valgrind: quiet + detailed leaks + treat leaks as errors + distinct exit code on error
                vg_args = [
                    "valgrind",
                    "--quiet",
                    "--leak-check=full",
                    "--show-leak-kinds=definite,indirect,possible",
                    "--track-origins=yes",
                    "--errors-for-leak-kinds=definite,indirect,possible",
                    "--undef-value-errors=yes",
                    "--error-exitcode=99",   # returncode==99 if any error/leak found
                    obj_path
                ]

                proc = subprocess.run(
                    vg_args,
                    cwd=BIN_DIR,
                    stdout=subprocess.DEVNULL,        # hide program stdout
                    stderr=subprocess.PIPE,           # capture only Valgrind diagnostics
                    text=True
                )
                stderr = proc.stderr
                blocks = extract_blocks(stderr)
                case_keys  = unique_valgrind_warnings(blocks) 
                new_keys = case_keys - seen
                seen |= case_keys  
                all_keys.extend(case_keys)
                case_error_count = len(case_keys)
                for b in blocks:
                    header = b[0].strip()
                    log_file.write(f"\n[{prog_name}] {header}\n")
                    log_file.write("\n".join(b))
                    log_file.write("\n" + "="*80 + "\n")
                    log_file.flush()  #
                    log_file.write(f"{ case_error_count} errors in this case \n")
                    
 

        
for prog_name in base_names_gcc:
        full_c_path = os.path.join(SRC_DIR, prog_name+ ".c")
        # Find test cases folder named after the base C file name
        prog_test_dir = os.path.join(TEST_DIR, prog_name)
        # choose suffix based on compiler
        suffix = ".gcc"
        # target object path
        seen = program_seen_gcc.setdefault(prog_name, set())
        all_keys = program_all_gcc.setdefault(prog_name, [])
        obj_path = os.path.join(BIN_GCC, prog_name + ".c" +suffix)
        Path(os.path.dirname(obj_path)).mkdir(parents=True, exist_ok=True)
        if not os.path.isdir(prog_test_dir) :
            print(f"No test dir for {prog_name}")
            program_incorrect.add(prog_name)
            continue
        log_path = os.path.join(log_gcc, f"{prog_name}.log")
        with open(log_path, "w") as log_file:
            for xml in sorted(os.listdir(prog_test_dir)):
                if not xml.endswith(".xml") or xml == "metadata.xml":
                    continue
                inputs = extract_inputs(os.path.join(prog_test_dir, xml))
                if(inputs==[]):
                    print(f"No test for {prog_name}")
                    continue
                input_txt_path = os.path.join(BIN_DIR, "input.txt")
                with open(input_txt_path, "w") as f:
                    f.write("\n".join(inputs) + "\n")
                log_file.write(f"Test Case: {xml}\nInputs: {inputs}\n---\n")
                # Valgrind: quiet + detailed leaks + treat leaks as errors + distinct exit code on error
                vg_args = [
                    "valgrind",
                    "--quiet",
                    "--leak-check=full",
                    "--show-leak-kinds=definite,indirect,possible",
                    "--track-origins=yes",
                    "--errors-for-leak-kinds=definite,indirect,possible",
                    "--undef-value-errors=yes",
                    "--error-exitcode=99",   # returncode==99 if any error/leak found
                    obj_path
                ]

                proc = subprocess.run(
                    vg_args,
                    cwd=BIN_DIR,
                    stdout=subprocess.DEVNULL,        # hide program stdout
                    stderr=subprocess.PIPE,           # capture only Valgrind diagnostics
                    text=True
                )
                stderr = proc.stderr
                blocks = extract_blocks(stderr)
                case_keys  = unique_valgrind_warnings(blocks) 
                new_keys = case_keys - seen
                seen |= case_keys  
                all_keys.extend(case_keys)
                case_error_count = len(case_keys)
                for b in blocks:
                    header = b[0].strip()
                    log_file.write(f"\n[{prog_name}] {header}\n")
                    log_file.write("\n".join(b))
                    log_file.write("\n" + "="*80 + "\n")
                    log_file.flush()  #
                    log_file.write(f"{ case_error_count} errors in this case \n")
                    
  
 

gcc_counts = 0

for prog, keys in program_seen_gcc.items():
    if(len(keys) != 0):
        print(f"🔎 {prog}: {len(keys)} unique gcc errors")
        gcc_counts = gcc_counts+ len(keys)
        for key in keys:
            print(f"{key}\n")

clang_counts = 0

for prog, keys in program_seen_clang.items():
    if(len(keys) != 0):
        print(f"🔎 {prog}: {len(keys)} unique clang errors")
        clang_counts =clang_counts + len(keys)
        for key in keys:
            print(f"{key}\n")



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

print("Unique errors:\n")
for cat, file, line, kind in mergederror:
    print(f"{cat},{file} {line} {kind}")

