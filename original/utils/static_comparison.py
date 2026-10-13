
import os
from dataclasses import dataclass
import csv
from collections import Counter



from utils.static_log_process import log_process
def static_comparison(cat,src,gcc_log,clang_log,out_dir,work_dir,comp_out):
        gcc_uniques,clang_uniques = log_process(gcc_log,clang_log,out_dir,work_dir)
        gcc_programs = { t[1] for t  in gcc_uniques}
        clang_programs =  { t[1] for t  in clang_uniques}
        all_programs = gcc_programs |  clang_programs

        either_sets = gcc_uniques | clang_uniques
        both_sets  = gcc_uniques & clang_uniques    # ← “confirmed by either” (union)


        either_counts = Counter(t[1] for t in either_sets)
        both_counts     = Counter(t[1] for t in both_sets)
        gcc_counts = Counter(t[1] for t in gcc_uniques)
        clang_counts =Counter(t[1] for t in clang_uniques)
        print(either_counts)
        print("\n")
        print( both_counts)
        print("\n")
        print( gcc_counts)
        print("\n")
        print(clang_counts)
        print("\n")
        either_counts_sum = sum(either_counts.values())
        both_counts_sum   = sum(both_counts.values())

        # ---- 1) compute program count once ----
        programs_count = sum(1 for fn in os.listdir(src) if fn.endswith(".c"))

        # ---- 2) build out_dir rows in memory (no file write) ----
        out_dir_rows = []
        for p in sorted(all_programs):
            out_dir_rows.append({
                "Category":            cat,
                "Program":             p,
                "GCC_UniqueOrigins":   int(gcc_counts.get(p, 0)),
                "Clang_UniqueOrigins": int(clang_counts.get(p, 0)),
                "Both_Lenient":        int(both_counts.get(p, 0)),
                "Either_Lenient":      int(either_counts.get(p, 0)),
            })

        # totals you previously wrote as ",,gcc,clang,either,both"
        totals = {
            "Category":            "",
            "Program":             "",
            "GCC_UniqueOrigins":   len(gcc_uniques),
            "Clang_UniqueOrigins": len(clang_uniques),
            "Both_Lenient":        int(both_counts_sum),
            "Either_Lenient":      int(either_counts_sum),
        }

        # ---- 4) write the single combined CSV ----
        fieldnames = [
            "Category", "Program",
            "GCC_UniqueOrigins", "Clang_UniqueOrigins",
            "Both_Lenient", "Either_Lenient"
        ]



        os.makedirs(os.path.dirname(comp_out), exist_ok=True)
        with open(comp_out, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=fieldnames, restval="")
            w.writeheader()


            for row in out_dir_rows:
                prog = row["Program"]
                gcc_dyn_total   += row["GCC_Dynamic"]
                clang_dyn_total += row["Clang_Dynamic"]
                w.writerow(row)

            # totals row at the end (includes dynamic sums)
            totals_out = totals.copy()
            w.writerow(totals_out)

            # footer comments (keep for human-readability)
            f.write(f"# programs_in_category,{programs_count}\n")
            f.write(f"# programs reported by GCC,{len(gcc_programs)}\n")
            f.write(f"# programs reported by Clang,{len(clang_programs)}\n")
            f.write(f"# warnings reported by GCC,{len(gcc_uniques)}\n")
            f.write(f"# warnings reported by Clang,{len(clang_uniques)}\n")
            f.write(f"# S_rate_either,{either_counts_sum / max(1, programs_count):.6f}\n")
            f.write(f"# S_agree_both,{both_counts_sum / max(1, programs_count):.6f}\n")

        print(f"Wrote comparison CSV between two static reports→ {comp_out}")