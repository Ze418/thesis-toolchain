import os
import subprocess
from pathlib import Path
# Define paths

def compile_and_check(src,compiler,bin, cfile_path,verifier):
    """
    Compile cfile_path with given compiler.
    Store .o file in base_outdir with same relative path as cfile_path.
    Object files are marked with compiler suffix (.gcc / .clang).
    Return (stderr, binary_path).
    """
    # relative path under SRC_DIR
    rel = os.path.relpath(cfile_path, src)

    # choose suffix based on compiler
    suffix = ".gcc" if compiler == "gcc" else ".clang"

    # target object path
    base_outdir=bin
    # flags
    flags = ["-Wall", "-O2", "-Wuninitialized"]
    if compiler == "gcc":
        flags.append("-Wmaybe-uninitialized")
    obj_path = os.path.join(base_outdir,rel + suffix)
    Path(os.path.dirname(obj_path)).mkdir(parents=True, exist_ok=True)

    cmd = [compiler] + flags + ["-g", "-O2",cfile_path, verifier, "-o", obj_path]
    result = subprocess.run(cmd, capture_output=True, text=True)

    return result.stderr



def compile(src,verifier,bin_gcc,bin_clang,log_gcc,log_clang):
    num = 0
    # Process each .c file in source directory
    for filename in os.listdir(src):
        if not filename.endswith(".c"):
            continue
    
        cfile_path = os.path.join(src, filename)
        base_name = os.path.splitext(filename)[0]
        # Compile with GCC and CLANG and check for uninitialized warnings
        gcc_warnings = compile_and_check(src,"gcc",bin_gcc, cfile_path,verifier)
        clang_warnings = compile_and_check(src,"clang",bin_clang, cfile_path,verifier)
        flag=0

        if any("uninitialized" in line for line in gcc_warnings.splitlines()):
            flag=1
            run_dir_log = os.path.join(log_gcc, base_name)
            target_log_file =os.path.join(run_dir_log, "gcc_warnings.log")
            os.makedirs(os.path.dirname(target_log_file), exist_ok=True)
            with open(target_log_file, "w") as f:
                f.write(gcc_warnings)
    

        if any("uninitialized" in line for line in clang_warnings.splitlines()):
            flag=1
            run_dir_log = os.path.join(log_clang, base_name)
            target_log_file =os.path.join(run_dir_log, "clang_warnings.log")
            os.makedirs(os.path.dirname(target_log_file), exist_ok=True)
            with open(target_log_file, "w") as f:
                f.write(clang_warnings)
        num = num+flag

    if num == 0:
        print("No unintialized variables for both gcc and clang")

