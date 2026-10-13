
import os, re, subprocess
import xml.etree.ElementTree as ET
from pathlib import Path
from dataclasses import dataclass
# Define paths
UNINIT_RX = re.compile(r"uninitiali[sz]ed|maybe-?uninitiali[sz]ed", re.I)

def run(cmd):
    r = subprocess.run(cmd, text=True, capture_output=True)
    return r.returncode, r.stdout, r.stderr

def compile_only(compiler, src, obj_out,randomizer_h):
    flags = ["-std=c11","-O2","-g","-Wall","-Wuninitialized","-fno-diagnostics-color","-I",str(randomizer_h),"-c","-o", str(obj_out)]
    if compiler == "gcc":
        flags.insert(flags.index("-Wuninitialized")+1, "-Wmaybe-uninitialized")
    return run([compiler] + flags + [src])

def link_exe(compiler, src, exe_out,randomizer,verifier):
    flags = ["-std=c11","-O2","-g","-fno-diagnostics-color","-o", str(exe_out)]
    return run([compiler] + flags + [src, randomizer, verifier])

def rel_from_src(path,src):
    return Path(os.path.relpath(path, src))



def compile_new(src,verifier,randomizer,randomizer_h,bin_gcc,bin_clang,log_gcc,log_clang):
    found_any = 0

    for root, _, files in os.walk(src):
        for fn in files:
            if not fn.endswith(".c"):
                continue
            src = Path(root) / fn
            rel = rel_from_src(src)
            rel_noext = rel.with_suffix("")  # strip .c

            # 1) compile-only to collect diagnostics per compiler
            for compiler, warn_root, bin_root in (
                ("gcc",   log_gcc,   bin_gcc),
                ("clang", log_clang, bin_clang),
            ):
                obj_out = bin_root / rel.with_suffix(".o")
                obj_out.parent.mkdir(parents=True, exist_ok=True)

                rc, so, se = compile_only(compiler, str(src), obj_out,randomizer_h)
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
                    rc2, so2, se2 = link_exe(compiler, str(src), exe_name,randomizer,verifier)
                    if rc2 != 0:
                        log_dir = warn_root / rel_noext
                        log_dir.mkdir(parents=True, exist_ok=True)              # <-- ensure log dir
                        (log_dir / f"{compiler}_link_errors.log").write_text(so2 + se2)


    if not found_any:
        print("No uninitialized warnings found by either GCC or Clang.")
   