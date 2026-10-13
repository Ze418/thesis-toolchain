#!/usr/bin/env python3
import argparse, sys
from pathlib import Path
from datetime import datetime
import yaml
HERE = Path(__file__).resolve().parent
PROJECT_ROOT = HERE.parent      
UTILS_PATH = PROJECT_ROOT / "utils"


if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))   


from utils.categorization import categorize
from utils.compilation import compile
from utils.static_log_process import log_process
from utils.static_comparison import static_comparison
from utils.dynamic_run import runValgrind
from utils.dynamic_log_process import process_val_log
from utils.TP_match import tp_match
from utils.compilation_new import compile_new
from utils.dynamic_log_process_new import process_val_log_new

PIPELINE_ORDER = ["categorization","compilation","static_comparison","dynamic_log_process","TP_match","copy_fix","fix_validation"]

def ts(): return datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
def load_cfg(p: Path): return yaml.safe_load(p.read_text(encoding="utf-8"))

def resolve_rel(path_str: str) -> Path:
    """Resolve a path (like ../sv-benchmarks/c) relative to PROJECT_ROOT."""
    return (PROJECT_ROOT / Path(path_str)).expanduser().resolve()

def cmd_categorize(cfg,only=None):
    bench_root = Path(cfg["bench_root"]).expanduser().resolve()
    fix_root   = Path(cfg["run_dir"]).expanduser().resolve()
    fix_root.mkdir(parents=True, exist_ok=True)
    categories = list(cfg["categories"].keys())
    if only:
        keep = {x.strip() for x in only.split(",") if x.strip()}
        categories = [c for c in categories if c in keep] or sys.exit("[error] --only filtered all")
    keywords = cfg.get("keywords", [])
    for cat, spec in cfg["categories"].items():
        target_dir = fix_root / cat/"c"
        target_dir.mkdir(parents=True, exist_ok=True)
        categorize(bench_root, target_dir, spec.get("subfolders", []), keywords)
        print(f"[ok] categorized {cat} -> {target_dir}")

def cmd_compilation(cfg, only=None):
    fix_root   = Path(cfg["run_dir"]).expanduser().resolve()
    toolchain = Path(cfg["toolchain_dir"]).expanduser().resolve()
    verifier  = toolchain / "verifier.c"
    categories = list(cfg["categories"].keys())
    if only:
        keep = {x.strip() for x in only.split(",") if x.strip()}
        categories = [c for c in categories if c in keep] or sys.exit("[error] --only filtered all")
    for cat in categories:
        src= fix_root/cat/"c"
        bin_gcc= fix_root/cat/"gcc"/"bin"
        bin_gcc.mkdir(parents=True, exist_ok=True)
        bin_clang= fix_root/cat/"clang"/"bin"
        bin_clang.mkdir(parents=True, exist_ok=True)
        log_gcc= fix_root/cat/"gcc"/"log"
        log_gcc.mkdir(parents=True, exist_ok=True)
        log_clang= fix_root/cat/"clang"/"log"
        log_clang.mkdir(parents=True, exist_ok=True)
        compile(src,verifier,bin_gcc,bin_clang,log_gcc,log_clang)
        print(f"[ok] compiled {cat} ")

def cmd_static(cfg, only=None):
    work_root = Path(cfg["work_dir"]).expanduser().resolve()
    work_root.mkdir(parents=True, exist_ok=True)
    fix_root   = Path(cfg["run_dir"]).expanduser().resolve()
    categories = list(cfg["categories"].keys())
    if only:
        keep = {x.strip() for x in only.split(",") if x.strip()}
        categories = [c for c in categories if c in keep] or sys.exit("[error] --only filtered all")
    for cat in categories:
        src= fix_root/cat/"c"
        log_gcc= fix_root/cat/"gcc"/"log"
        log_clang= fix_root/cat/"clang"/"log"
        out_dir = work_root/cat/ "static_report.csv"
        out_dir .parent.mkdir(parents=True, exist_ok=True)
        log_process(src,log_gcc,log_clang,out_dir,work_root)
        print(f"[ok] static log filtered into table at {out_dir} ")

def cmd_static_comp(cfg, only=None):
    work_root = Path(cfg["work_dir"]).expanduser().resolve()
    work_root.mkdir(parents=True, exist_ok=True)
    fix_root   = Path(cfg["run_dir"]).expanduser().resolve()
    categories = list(cfg["categories"].keys())
    if only:
        keep = {x.strip() for x in only.split(",") if x.strip()}
        categories = [c for c in categories if c in keep] or sys.exit("[error] --only filtered all")
    for cat in categories:
        src= fix_root/cat/"c"
        log_gcc= fix_root/cat/"gcc"/"log"
        log_clang= fix_root/cat/"clang"/"log"
        out_dir = work_root/cat/ "static_report.csv"
        out_dir .parent.mkdir(parents=True, exist_ok=True)
        comp_out= work_root/cat/ "static_comparison"
        static_comparison(cat,src,log_gcc,log_clang,out_dir,work_root,comp_out)
        print(f"[ok] static analyzer report comparison saved into table at {comp_out} ")




def cmd_dynamic_run(cfg, only=None):
    test_root = Path(cfg["test_dir"]).expanduser().resolve()
    fix_root   = Path(cfg["run_dir"]).expanduser().resolve()
    categories = list(cfg["categories"].keys())
    if only:
        keep = {x.strip() for x in only.split(",") if x.strip()}
        categories = [c for c in categories if c in keep] or sys.exit("[error] --only filtered all")
    for cat in categories:
        test_dir = test_root/cat
        bin_gcc= fix_root/cat/"gcc"/"bin"
        bin_clang= fix_root/cat/"clang"/"bin"
        log_gcc= fix_root/cat/"gcc"/"log"
        log_clang= fix_root/cat/"clang"/"log"
        dynamic_log_gcc = fix_root/cat/"valgrind"/"gcc_log"
        dynamic_log_clang = fix_root/cat/"valgrind"/"clang_log"
        bin_dir_val = fix_root/cat/"valgrind"/"bin"
        runValgrind(log_gcc, log_clang,test_dir, bin_gcc,bin_clang,dynamic_log_gcc,dynamic_log_clang,bin_dir_val)
        print(f"[ok] Valgrind run finished , see filtered logs via clang and gcc at {dynamic_log_clang} and {dynamic_log_gcc}")


def cmd_dynamic(cfg, only=None):
    work_root = Path(cfg["work_dir"]).expanduser().resolve()
    test_root = Path(cfg["test_root"]).expanduser().resolve()
    fix_root   = Path(cfg["run_dir"]).expanduser().resolve()
    categories = list(cfg["categories"].keys())
    if only:
        keep = {x.strip() for x in only.split(",") if x.strip()}
        categories = [c for c in categories if c in keep] or sys.exit("[error] --only filtered all")
    for cat in categories:
        test_dir = test_root/cat
        src= fix_root/cat/"c"
        bin_gcc= fix_root/cat/"gcc"/"bin"
        bin_clang= fix_root/cat/"clang"/"bin"
        log_gcc= fix_root/cat/"gcc"/"log"
        log_clang= fix_root/cat/"clang"/"log"
        dynamic_log_gcc = fix_root/cat/"valgrind"/"gcc_log"
        dynamic_log_gcc.mkdir(parents=True, exist_ok=True)
        dynamic_log_clang = fix_root/cat/"valgrind"/"clang_log"
        dynamic_log_clang.mkdir(parents=True, exist_ok=True)
        bin_dir_val = fix_root/cat/"valgrind"/"bin"
        bin_dir_val.mkdir(parents=True, exist_ok=True)
        csv_out = work_root/cat/ "dynamic_report.csv"
        csv_out .parent.mkdir(parents=True, exist_ok=True)
        process_val_log(log_gcc, log_clang,test_dir, bin_gcc,bin_clang,dynamic_log_gcc,dynamic_log_clang,bin_dir_val,src,csv_out)
        print(f"[ok] Valgrinf log proccessd into dynamic errror table at {csv_out}")


def cmd_tp(cfg, only=None):
    work_root = Path(cfg["work_dir"]).expanduser().resolve()
    fix_root   = Path(cfg["run_dir"]).expanduser().resolve()
    fix_root.mkdir(parents=True, exist_ok=True)
    categories = list(cfg["categories"].keys())
    if only:
        keep = {x.strip() for x in only.split(",") if x.strip()}
        categories = [c for c in categories if c in keep] or sys.exit("[error] --only filtered all")
    for cat in categories:
        static_report = work_root/cat/ "static_report.csv"
        dynamic_report= work_root/cat/ "dynamic_report.csv"
        tp_report=  work_root/cat/ "tp_report.csv"
        tp_report .parent.mkdir(parents=True, exist_ok=True)
        src= fix_root/cat/"c"
        tp_match(static_report,dynamic_report ,tp_report,src)
        print(f"[ok]true positives from both static methods saved into table at {tp_report}")

def cmd_fix(cfg, only=None):
    fix_root   = Path(cfg["run_dir"]).expanduser().resolve()
    categories = list(cfg["categories"].keys())
    if only:
        keep = {x.strip() for x in only.split(",") if x.strip()}
        categories = [c for c in categories if c in keep] or sys.exit("[error] --only filtered all")
    for cat in categories:
        c_new     =    fix_root/ cat / "c_new"
        print(f"[fix] Auto copy into c_new  applied. Manual edits can be made in:")
        print(f" {c_new}")
        print("Apply your manual fixes now before validation.")
        


def cmd_fixval(cfg, only=None):
    work_root = Path(cfg["work_dir"]).expanduser().resolve()
    work_root.mkdir(parents=True, exist_ok=True)
    fix_root   = Path(cfg["run_dir"]).expanduser().resolve()
    categories = list(cfg["categories"].keys())
    test_root = Path(cfg["test_root"]).expanduser().resolve()
    toolchain = Path(cfg["toolchain_dir"]).expanduser().resolve()
    verifier  = toolchain / "verifier.c"
    randomizer = toolchain / "randomizer.c"
    randomizer_h = toolchain / "randomizer.h"
    if only:
        keep = {x.strip() for x in only.split(",") if x.strip()}
        categories = [c for c in categories if c in keep] or sys.exit("[error] --only filtered all")
    for cat in categories:
        c_new     =    fix_root/ cat / "c_new"
        test_dir = test_root/cat
        bin_gcc= fix_root/cat/"gcc_new"/"bin"
        bin_clang= fix_root/cat/"clang_new"/"bin"
        log_gcc= fix_root/cat/"gcc_new"/"log"
        log_clang= fix_root/cat/"clang_new"/"log"
        out_dir = work_root/cat/ "static_report_new.csv"
        out_dir.parent.mkdir(parents=True, exist_ok=True)
        dynamic_log_gcc = fix_root/cat/"valgrind_new"/"gcc_log"
        dynamic_log_gcc.mkdir(parents=True, exist_ok=True)
        dynamic_log_clang = fix_root/cat/"valgrind_new"/"clang_log"
        dynamic_log_clang.mkdir(parents=True, exist_ok=True)
        bin_dir_val = fix_root/cat/"valgrind_new"/"bin"
        dynamic_report= work_root/cat/ "dynamic_report_new.csv"
        bin_dir_val = fix_root/cat/"valgrind_new"/"bin"
        bin_dir_val.mkdir(parents=True, exist_ok=True)
        compile_new(c_new,verifier,randomizer,randomizer_h,bin_gcc,bin_clang,log_gcc,log_clang)
        process_val_log_new(log_gcc, log_clang,test_dir, bin_gcc,bin_clang,dynamic_log_gcc,dynamic_log_clang,bin_dir_val,c_new,dynamic_report)
        print(f"[ok] After fix Valgrind run finished , see summarized output at{dynamic_report}")



def cmd_pipeline(cfg, only=None, from_step=None):
    fix_root  = Path(cfg["run_dir"]).expanduser().resolve()
    work_root = Path(cfg["work_dir"]).expanduser().resolve()
    toolchain = Path(cfg["toolchain_dir"]).expanduser().resolve()
    verifier  = toolchain / "verifier.c"
    rand_h    = toolchain / "randomizer.h"
    rand_c    = toolchain / "randomizer.c"
    for p in [verifier, rand_h, rand_c]:
        if not p.exists():
            print(f"[error] missing: {p}", file=sys.stderr); sys.exit(2)

    categories = list(cfg["categories"].keys())
    if only:
        keep = {x.strip() for x in only.split(",") if x.strip()}
        categories = [c for c in categories if c in keep] or sys.exit("[error] --only filtered all")

    order = PIPELINE_ORDER[:]
    if from_step:
        if from_step not in order: sys.exit(f"[error] --from-step ∈ {order}")
        order = order[order.index(from_step):]

    out_dir = work_root / f"run_{datetime.now().strftime('%Y-%m-%d_%H-%M-%S')}"
    out_dir.mkdir(parents=True, exist_ok=True)
    print(f"[log] {out_dir}")

    for cat in categories:
        stage_dir = fix_root / cat/"c"
        if not stage_dir.exists(): stage_dir.mkdir(parents=True, exist_ok=True)
    for step in order:
        print(f"→ {step}")
        if step == "categorization":
            cmd_categorize(cfg,cat)
        if step == "compilation":
            cmd_compilation(cfg,cat)
        elif step == "static_log_process":
            cmd_static(cfg,cat)
        elif step == "static_comparison":
            cmd_static_comp(cfg,cat)
        elif step == "dynamic_log_process":
            cmd_dynamic(cfg,cat)
        elif step == "dynamic_run":
            cmd_dynamic(cfg,cat)
        elif step == "TP_match":
            cmd_tp(cfg,cat)
        elif step == "copy_fix":
            cmd_fix(cfg,cat)
            ans = input("Press ENTER to run validation, or type 'skip' to skip this category: ")
            if ans.strip().lower() == "skip":
                print("[skip] Skipping fix_validation for this category.")
                continue
            # === run validation after manual edits ===
            print("[validate] Running dynamic validation on manually fixed code...")
            cmd_fixval(cfg,cat)
        elif step == "fix_validation":
            # direct validation (if skipping manual step control)
            cmd_fixval(cfg,cat)



def main():
    parser = argparse.ArgumentParser(
        prog="run.py",
        description="Single entry: python run.py step <stepname>. Use 'pipeline' to run all steps."
    )
    parser.add_argument("cmd", choices=["step"], help="Only supported command is 'step'")
    parser.add_argument("step", help=f"'all' or one of: {', '.join(PIPELINE_ORDER)}")
    parser.add_argument("--config", default="config.yaml")
    parser.add_argument("--only", default=None, help="Comma-separated categories to include")

    args = parser.parse_args()

    cfg = load_cfg(Path(args.config))

    if args.cmd != "step":
        sys.exit("[error] Only 'python run.py step <stepname>' is allowed.")

    if args.step == "all":
        # run ALL steps, in order
        cmd_pipeline(cfg, only=args.only,from_step=None)
    else:
        # run ONE specific step
        cmd_pipeline(cfg, only=args.only ,from_step=args.step)

if __name__ == "__main__":
    main()

