import os, re, subprocess
from pathlib import Path
import xml.etree.ElementTree as ET
from typing import List, Dict






HEADER_RE = re.compile(
    r"^\s*==\d+==\s*(?P<kind>"
    r"(?:Use of uninitialised value)|"
    r"(?:Conditional jump or move depends on uninitialised value\(s\))|"
    r"(?:Invalid (?:read|write) of size)|"
    r"(?:Invalid free)|"
    r"(?:Mismatched free)"
    r")"
)

def extract_inputs(xml_path):
    try:
        root = ET.parse(xml_path).getroot()
        return [inp.text.strip() for inp in root.findall(".//input")]
    except Exception as e:
        print(f" Error parsing {xml_path}: {e}")
        return []
    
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




def runValgrind(log_gcc, log_clang,TEST_DIR, BIN_GCC,BIN_CLANG,dynamic_log_gcc,dynamic_log_clang,BIN_DIR_VAL ):
    program_incorrect = set()
    gcc_blocks: dict[str, list[list[str]]] = {}
    clang_blocks: dict[str, list[list[str]]] = {}
    base_names_clang = {
    d for d in os.listdir(log_clang)
    if os.path.isdir(os.path.join(log_clang,d))}

    base_names_gcc = {
        d for d in os.listdir(log_gcc)
        if os.path.isdir(os.path.join(log_gcc, d))}

    for prog_name in base_names_clang:
            this_block = clang_blocks.setdefault(prog_name, [])
            # Find test cases folder named after the base C file name
            prog_test_dir = os.path.join(TEST_DIR, prog_name)
            # choose suffix based on compiler
            suffix = ".clang"
            obj_path = os.path.join(BIN_CLANG, prog_name + ".c" +suffix)
            Path(os.path.dirname(obj_path)).mkdir(parents=True, exist_ok=True)
            if not os.path.isdir(prog_test_dir) :
                print(f"No test dir for {prog_name}")
                program_incorrect.add(prog_name)
                continue
            log_path = os.path.join(dynamic_log_clang, f"{prog_name}.log")
     
            with open(log_path, "w") as log_file:
                for xml in sorted(os.listdir(prog_test_dir)):
                    if not xml.endswith(".xml") or xml == "metadata.xml":
                        continue
                    inputs = extract_inputs(os.path.join(prog_test_dir, xml))
                    if(inputs==[]):
                        print(f"No test for {prog_name}")
                        continue
                    input_txt_path = os.path.join(BIN_DIR_VAL, "input.txt")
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
                        cwd=BIN_DIR_VAL,
                        stdout=subprocess.DEVNULL,        # hide program stdout
                        stderr=subprocess.PIPE,           # capture only Valgrind diagnostics
                        text=True
                    )
                    stderr = proc.stderr
                    clang_block = extract_blocks(stderr)
                    for b in clang_blocks:
                        header = b[0].strip()
                        log_file.write(f"\n[{prog_name}] {header}\n")
                        log_file.write("\n".join(b))
                        log_file.write("\n" + "="*80 + "\n")
                        log_file.flush()  #
                    this_block.extend(clang_block)
                        
    

            
    for prog_name in base_names_gcc:
            this_block=gcc_blocks.setdefault(prog_name, [])
            # Find test cases folder named after the base C file name
            prog_test_dir = os.path.join(TEST_DIR, prog_name)
            # choose suffix based on compiler
            suffix = ".gcc"
            obj_path = os.path.join(BIN_GCC, prog_name + ".c" +suffix)
            Path(os.path.dirname(obj_path)).mkdir(parents=True, exist_ok=True)
            if not os.path.isdir(prog_test_dir) :
                print(f"No test dir for {prog_name}")
                program_incorrect.add(prog_name)
                continue
            log_path = os.path.join(dynamic_log_gcc, f"{prog_name}.log")
            with open(log_path, "w") as log_file:
                for xml in sorted(os.listdir(prog_test_dir)):
                    if not xml.endswith(".xml") or xml == "metadata.xml":
                        continue
                    inputs = extract_inputs(os.path.join(prog_test_dir, xml))
                    if(inputs==[]):
                        print(f"No test for {prog_name}")
                        continue
                    input_txt_path = os.path.join(BIN_DIR_VAL, "input.txt")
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
                        cwd=BIN_DIR_VAL,
                        stdout=subprocess.DEVNULL,        # hide program stdout
                        stderr=subprocess.PIPE,           # capture only Valgrind diagnostics
                        text=True
                    )
                    stderr = proc.stderr
                    gcc_block = extract_blocks(stderr)
                    for b in gcc_blocks:
                        header = b[0].strip()
                        log_file.write(f"\n[{prog_name}] {header}\n")
                        log_file.write("\n".join(b))
                        log_file.write("\n" + "="*80 + "\n")
                        log_file.flush()  
                    this_block.extend(gcc_block)


    return gcc_blocks, clang_blocks,program_incorrect