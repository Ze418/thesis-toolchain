#!/usr/bin/env python3
import csv, re
from collections import defaultdict


def tp_match(STATIC_CSV,DYNAMIC_CSV ,OUT_CSV,  SRC_ROOT):
    # ====== MATCHING TUNING ======
    CASE_SENSITIVE    = False
    MIN_TOKEN_LEN     = 1
    CONTEXT_N         = 3           # dynamic context window ±N lines
    RELAXED_SUBSTRING = True        # if no token hit, try substring in window
    UNKNOWN_MARKERS   = {"", "<unknown>", "<unk>", "unknown"}
    CODELINE_CANDS    = ("CodeLine", "Variable", "LineText", "ErrLine")  # where dynamic code text might be

    # Small stopword list to drop noise tokens
    C_STOPWORDS = {
        "auto","break","case","char","const","continue","default","do","double",
        "else","enum","extern","float","for","goto","if","inline","int","long",
        "register","restrict","return","short","signed","sizeof","static","struct",
        "switch","typedef","union","unsigned","void","volatile","while",
        "null","true","false","size_t","uint32_t","uint64_t","int32_t","int64_t",
    }

    # ---------- helpers ----------
    def _hdrmap(fields):
        return {(h or "").strip().lstrip("\ufeff").lower(): (h or "") for h in (fields or [])}

    def _col(fields, *candidates):
        m = _hdrmap(fields)
        for c in candidates:
            k = (c or "").strip().lower()
            if k in m:
                return m[k]
        raise KeyError(f"Missing column; tried {candidates}; have {list(m.values())}")

    _WORD_SPLIT_RX = re.compile(
        r"""
        [^A-Za-z0-9_]+             # non-word separators
        | (?<=[a-z])(?=[A-Z])      # camelCase boundary
        """,
        re.VERBOSE,
    )

    def split_identifiers(text: str):
        """Split into identifier-ish tokens, breaking camelCase and underscores; lowercased."""
        toks = []
        for raw in _WORD_SPLIT_RX.split(text or ""):
            if not raw:
                continue
            for t in raw.split("_"):
                if not t: continue
                if len(t) < MIN_TOKEN_LEN: continue
                tl = t.lower()
                if tl in C_STOPWORDS: continue
                toks.append(tl)
        return toks

    def ident_rx(tok: str):
        pat = r"(?<![A-Za-z0-9_])" + re.escape(tok) + r"(?![A-Za-z0-9_])"
        return re.compile(pat, 0 if CASE_SENSITIVE else re.IGNORECASE)

    # ---------- source indexing for context & static exact-line ----------
    src_index = {}
    file_cache = {}
    if SRC_ROOT is not None:
        for p in SRC_ROOT.rglob("*.c"):
            src_index.setdefault(p.name, []).append(p)

    def get_exact_line(prog_name: str, ln_str: str) -> str:
        if SRC_ROOT is None or not ln_str:
            return ""
        try:
            ln = int(ln_str)
        except ValueError:
            return ""
        matches = src_index.get(prog_name, [])
        if not matches:
            return ""
        src = matches[0]
        if src not in file_cache:
            try:
                with src.open(encoding="utf-8", errors="replace") as f:
                    file_cache[src] = f.readlines()
            except OSError:
                return ""
        lines = file_cache[src]
        if 1 <= ln <= len(lines):
            return lines[ln-1].rstrip("\r\n")
        return ""

    def get_dyn_context(prog_name: str, ln_str: str, N: int) -> str:
        if SRC_ROOT is None or not ln_str:
            return ""
        try:
            ln = int(ln_str)
        except ValueError:
            return ""
        matches = src_index.get(prog_name, [])
        if not matches:
            return ""
        src = matches[0]
        if src not in file_cache:
            try:
                with src.open(encoding="utf-8", errors="replace") as f:
                    file_cache[src] = f.readlines()
            except OSError:
                return ""
        lines = file_cache[src]
        a = max(1, ln - N); b = min(len(lines), ln + N)
        return "".join(l.rstrip("\r\n") + "\n" for l in lines[a-1:b])

    # ---------- load STATIC (keep duplicates; include compiler) ----------
    static_rows = []
    with STATIC_CSV.open(newline="", encoding="utf-8") as f:
        r = csv.DictReader(line for line in f if line.strip() and not line.lstrip().startswith("#"))
        if not r.fieldnames:
            raise SystemExit(f"ERROR: {STATIC_CSV} has no header")

        S_PROG = _col(r.fieldnames, "Program")
        S_COMP = _col(r.fieldnames, "Compiler")
        S_VAR  = _col(r.fieldnames, "Variable")
        try:
            S_LINE = _col(r.fieldnames, "Line")
        except KeyError:
            S_LINE = None

        for row in r:
            prog = (row.get(S_PROG) or "").strip()
            if not prog:
                continue
            comp = (row.get(S_COMP) or "").strip()
            var  = (row.get(S_VAR)  or "").strip()
            ln   = (row.get(S_LINE) or "").strip() if S_LINE else ""

            # tokens: prefer Variable; if unknown, use tokens from exact static line
            toks = []
            if var.strip().lower() not in UNKNOWN_MARKERS:
                toks = split_identifiers(var if CASE_SENSITIVE else var.lower())
            elif ln:
                exact = get_exact_line(prog, ln)
                toks  = split_identifiers(exact if CASE_SENSITIVE else exact.lower())

            row["_Prog"]   = prog
            row["_Comp"]   = comp
            row["_Line"]   = ln
            row["_Tokens"] = toks
            static_rows.append(row)

    # ---------- load DYNAMIC (group by Program ONLY; ignore its compiler) ----------
    dynamic_by_prog = defaultdict(list)
    with DYNAMIC_CSV.open(newline="", encoding="utf-8") as f:
        r = csv.DictReader(line for line in f if line.strip() and not line.lstrip().startswith("#"))
        if not r.fieldnames:
            raise SystemExit(f"ERROR: {DYNAMIC_CSV} has no header")

        D_PROG = _col(r.fieldnames, "Program")
        try:
            D_CODE = _col(r.fieldnames, *CODELINE_CANDS)
        except KeyError:
            D_CODE = None
        try:
            D_LINE = _col(r.fieldnames, "Line")
        except KeyError:
            D_LINE = None

        # Optional columns we’ll carry if present
        D_KEYTYPE   = "KeyType"    if "KeyType"    in r.fieldnames else None
        D_ERRKIND   = "ErrorKind"  if "ErrorKind"  in r.fieldnames else None
        D_MANVAL    = "ManualValidation" if "ManualValidation" in r.fieldnames else None

        for row in r:
            prog  = (row.get(D_PROG) or "").strip()
            if not prog:
                continue
            code  = (row.get(D_CODE) or "").rstrip("\r\n") if D_CODE else ""
            ln    = (row.get(D_LINE) or "").strip() if D_LINE else ""

            row["_CodeLine"] = code
            row["_LineNo"]   = ln
            row["_OnLineTokens"] = set(split_identifiers(code))
            ctx = get_dyn_context(prog, ln, CONTEXT_N)
            row["_WinTokens"]    = set(split_identifiers(ctx)) if ctx else set()

            # stash a small view of dynamic error fields for output convenience
            row["_DynView"] = {
                "DynLine": ln,
                "DynCodeLine": code,
                "DynKeyType": row.get(D_KEYTYPE, "") if D_KEYTYPE else "",
                "DynErrorKind": row.get(D_ERRKIND, "") if D_ERRKIND else "",
                "DynManualValidation": row.get(D_MANVAL, "") if D_MANVAL else "",
            }

            dynamic_by_prog[prog].append(row)

    # ---------- match: for each static row, try to find ANY dynamic row for same program ----------
    OUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    with OUT_CSV.open("w", newline="", encoding="utf-8") as fo:
        fields = [
            # from static
            "Program", "Compiler", "StaticLine", "StaticVariable", "StaticTokens",
            # where it matched
            "MatchScope",    # OnLine | InWindow
            # dynamic details (compiler ignored)
            "DynLine", "DynKeyType", "DynErrorKind", "DynManualValidation",
            "DynCodeLine",
        ]
        w = csv.DictWriter(fo, fieldnames=fields)
        w.writeheader()

        kept = 0
        for srow in static_rows:
            prog   = srow["_Prog"]
            comp   = srow["_Comp"]
            ln_s   = srow.get("_Line","")
            var_s  = (srow.get("Variable") or "").strip()
            toks   = [t if CASE_SENSITIVE else t.lower() for t in srow.get("_Tokens", [])]

            if not toks:
                continue  # nothing to match with for this static row

            dyn_rows = dynamic_by_prog.get(prog, [])
            if not dyn_rows:
                continue

            hit = None
            # 1) exact dynamic line token membership
            for drow in dyn_rows:
                if any((t if CASE_SENSITIVE else t.lower()) in drow["_OnLineTokens"] for t in toks):
                    hit = ("OnLine", drow)
                    break

            # 2) dynamic ±N window membership
            if not hit:
                for drow in dyn_rows:
                    if any((t if CASE_SENSITIVE else t.lower()) in drow["_WinTokens"] for t in toks):
                        hit = ("InWindow", drow)
                        break

            # 3) relaxed substring in window (optional)
            if not hit and RELAXED_SUBSTRING:
                for drow in dyn_rows:
                    ctx = get_dyn_context(prog, drow.get("_LineNo",""), CONTEXT_N)
                    hay = ctx if CASE_SENSITIVE else ctx.lower()
                    if any((t if CASE_SENSITIVE else t.lower()) in hay for t in toks):
                        hit = ("InWindow", drow)
                        break

            if hit:
                scope, drow = hit
                dv = drow["_DynView"]
                w.writerow({
                    "Program": prog,
                    "Compiler": comp,                 # FROM STATIC SIDE (your request)
                    "StaticLine": ln_s,
                    "StaticVariable": var_s,
                    "StaticTokens": ",".join(toks[:8]),
                    "MatchScope": scope,
                    "DynLine": dv.get("DynLine",""),
                    "DynKeyType": dv.get("DynKeyType",""),
                    "DynErrorKind": dv.get("DynErrorKind",""),
                    "DynManualValidation": dv.get("DynManualValidation",""),
                    "DynCodeLine": dv.get("DynCodeLine",""),
                })
                kept += 1

    print(f"Matched {kept} static rows → {OUT_CSV}")
