"""Act 6: check the post, then export the published text.

    python check_post.py            the report; also writes numbers_audit.csv
    python check_post.py --export   the report, then post.md if no hard check fails

Reads   draft.md, and the .csv, .txt and .json files that the scripts of Acts 1 to 5 wrote (FILES below)
Writes  numbers_audit.csv   one line per number in the post: where it stands, and the file that holds it
        post.md             with --export: draft.md without its comments and without the draft banner

How the script is laid out. Everything below the line "plumbing" is the checking machinery. The five entries above
it (CLAIM, BUDGET, DERIVED, BY_HAND, SETTINGS) are the editing decisions of Act 6. Section numbers quoted beside each
part refer to working notes that are not part of this repository.

What the audit can see (lesson section 6.7). For each number in a section it looks in the files of that section's
act and of the acts before it for a number that prints the same way: the same sign, at the decimals the post shows.
A share stored as 0.427 is found by "42.7%" only where the post writes a percent sign, and a rate by a figure "per
1,000" only where the post writes those words. That is a screen and not a proof: a short number can sit in a file
by coincidence. The audit cannot see a number written as a word, or a whole number below 20. Read those by eye.
"""
import csv
import glob
import json
import math
import os
import re
import sys

# ---- editing decisions (lesson sections 6.11 and 6.15), set before the first --export -------------------------------
# The five entries below were fixed on 5 December 2026. Entries added later that day, for numbers that were in no
# output file, are under a line that says so.
CLAIM = ("On six later years it never saw, the model's accuracy ratio is 0.65 (0.61 to 0.70), wholly below the 0.745 it scored on left-out rows of the years it was built on.")

BUDGET = {          # Decision 2: words of main text for each section
    'The question': 170,
    'What counts as a default here': 160,
    'The sample': 205,
    'Three ways a ratio lies': 190,
    'The model': 215,
    'Does it work on years it never saw?': 410,
    'What this does not show': 455,
    'Method and code': 250,
}

DERIVED = [         # (the number as printed, a Python expression, the section)
    ('0.65', '0.6543', 'The question'),
    ('0.65', '0.6543', 'Does it work on years it never saw?'),
    ('0.61', '0.606', 'The question'),
    ('0.61', '0.606', 'Does it work on years it never saw?'),
    ('0.70', '0.701', 'The question'),
    ('0.70', '0.701', 'Does it work on years it never saw?'),
    ('0.10', '0.09652', 'Does it work on years it never saw?'),
    ('0.04', '0.037', 'Does it work on years it never saw?'),
    ('0.15', '0.153', 'Does it work on years it never saw?'),
    ('0.51', '0.5119', 'Does it work on years it never saw?'),
    ('0.51', '0.5119', 'What this does not show'),
    ('0.41', '0.4088', 'Does it work on years it never saw?'),
    ('0.60', '0.6027', 'Does it work on years it never saw?'),
    ('0.71', '0.713', 'Does it work on years it never saw?'),
    ('0.71', '0.713', 'What this does not show'),
    ('0.025', '0.02538', 'Does it work on years it never saw?'),
    ('2.01', '0.02538 / 0.01263', 'Does it work on years it never saw?'),
    ('−0.008', '0.02538 - 2.638 * 0.01263', 'Does it work on years it never saw?'),
    ('0.059', '0.02538 + 2.638 * 0.01263', 'Does it work on years it never saw?'),
    ('0.007', '0.8 - 0.793', 'Does it work on years it never saw?'),
    ('147', '0.717 * 205', 'Does it work on years it never saw?'),
    ('71.7', '147 / 205 * 100', 'Does it work on years it never saw?'),
    ('133', '219 - 86', 'Does it work on years it never saw?'),
    ('157', '219 - 62', 'Does it work on years it never saw?'),
    ('30', '235 / 787 * 100', 'The sample'),
    ('30', '235 / 787 * 100', 'What this does not show'),
    ('70.1', '552 / 787 * 100', 'What this does not show'),
    ('7.8', '218 / 28093 * 1000', 'The sample'),
    ('9.5', '219 / 23027 * 1000', 'The sample'),
    ('9.5', '219 / 23027 * 1000', 'Does it work on years it never saw?'),
    ('52.2', '7270 / 13929 * 100', 'The sample'),
    ('12.2', '6690 / 54810 * 100', 'Three ways a ratio lies'),
    ('51,738', '54810 - 3072', 'Three ways a ratio lies'),
    ('59.2', '13849 / 23385 * 100', 'Three ways a ratio lies'),
    ('70.6', '2488 / 3522 * 100', 'Three ways a ratio lies'),
    ('70.6', '2488 / 3522 * 100', 'What this does not show'),
    ('1.275', '1.18672 - (-0.08857)', 'The model'),
    ('2.35', 'exp(0.669 * 1.27529)', 'The model'),
    ('29', '6645 / 23027 * 100', 'What this does not show'),
    ('4.3', '1200 / 28093 * 100', 'What this does not show'),
    ('10.8', '13 / 1200 * 1000', 'What this does not show'),
    # ---- entries added on 5 December 2026 ----
    ('813', '797 + 14 + 5 - 1 - 2', 'What counts as a default here'),
    ('−26', '787 - 813', 'What counts as a default here'),
    ('192.7', '39.6 + 153.1', 'Does it work on years it never saw?'),
    ('8.4', '1000 * 192.7 / 23027', 'Does it work on years it never saw?'),
    ('1.14', '219 / 192.7', 'Does it work on years it never saw?'),
    # ---- added on 5 December 2026: each was in no file of its act ----
    ('99', '912 - 813', 'What counts as a default here'),
    ('2.9', '100 * (770 / 912 * 2 / 59 + 142 / 912 * 0 / 15)', 'What counts as a default here'),
    ('11.5', '100 * (770 / 912 * U(2, 59) + 142 / 912 * U(0, 15))', 'What counts as a default here'),
    ('2.9', '100 * (770 / 912 * 2 / 59 + 142 / 912 * 0 / 15)', 'What this does not show'),
    ('11.5', '100 * (770 / 912 * U(2, 59) + 142 / 912 * U(0, 15))', 'What this does not show'),
    ('2.498', 'z(1 - 0.05 / (2 * 4))', 'Does it work on years it never saw?'),
    ('2.638', 'z(1 - 0.05 / (2 * 6))', 'Does it work on years it never saw?'),
    ('0.023', '0.09652 - 2.498 * 0.02957', 'Does it work on years it never saw?'),
    ('0.170', '0.09652 + 2.498 * 0.02957', 'Does it work on years it never saw?'),
    ('−0.006', '0.02538 - 2.498 * 0.01263', 'Does it work on years it never saw?'),
    ('0.057', '0.02538 + 2.498 * 0.01263', 'Does it work on years it never saw?'),
    ('−0.013', '-0.00371 - 2.498 * 0.00385', 'Does it work on years it never saw?'),
    ('0.006', '-0.00371 + 2.498 * 0.00385', 'Does it work on years it never saw?'),
    ('−0.016', '-0.00331 - 2.498 * 0.00517', 'Does it work on years it never saw?'),
    ('0.010', '-0.00331 + 2.498 * 0.00517', 'Does it work on years it never saw?'),
]

BY_HAND = [         # (the number as printed, where the count is recorded, the section)
    ('74', 'events/audit_sample.csv: 59 + 15 labels drawn at random and read by me [file name to confirm]', 'What counts as a default here'),
    ('31', 'events/audit_sample.csv: the audited labels with no date, re-read by me [file name to confirm]', 'What counts as a default here'),
]

SETTINGS = [        # numbers that are rules chosen, each listed once as printed
    '365',    # outcome window, days after the filing date
    '730',    # days after a registrant's own default event in which its rows are removed
    '90',    # confidence of the bound on the label error rate, per cent
    '200',    # prior rows that pull each group's rate towards the average
    '2,000',    # resamples of registrants
    '95',    # interval confidence, per cent
    '0.5',    # lower end of the range in which the level holds
    '1.5',    # upper end of that range
    '0.8',    # slope threshold below which the model is re-estimated; also the low end of the narrower level range
    '1.25',    # slope threshold above which the model is re-estimated
    '1.2',    # high end of the narrower level range, a description with no verdict
    # ---- added on 5 December 2026: Altman's published coefficients of Z'' (note to Table 5) ----
    '2000',    # the year of a reference (Altman 2000), not a count
    '6.56',
    '3.26',
    '6.72',
    '1.05',
]


# ---- plumbing ---------------------------------------------------------------------------------------------------------
HERE = os.path.dirname(os.path.abspath(__file__))
FILES = [           # the files of each act, in order. A section is checked against its own act and the acts before it.
    ("What counts as a default here", ["../feasibility/count_clean.json", "../feasibility/count_clean_as_read.json",
                                       "../feasibility/count_result.json", "extra_numbers.csv"]),
    ("The sample", ["../panel/data/panel_summary.json", "../panel/data/check_summary.json", "../sample/*.csv"]),
    ("Three ways a ratio lies", ["../ratios/*.csv"]),
    ("The model", ["../model/*.csv", "../model/*.txt", "../test/*_rehearsal.csv", "../test/rehearsal_run.txt"]),
    ("Does it work on years it never saw?", ["../test/*.csv", "../test/*.txt"]),
]
NUM = re.compile(r"(?<![\w.,])(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?(?![\w]|[.,]\d)")
NOT_NUMBERS = [r"Item\s+\d\.\d\d", r"\b(?:Form\s+)?(?:8|10)-K\b", r"Chapter\s+\d+", r"\b6000\s*[–-]\s*6799\b", r"paras?\s+\d+\s*[–-]\s*\d+",
               r"paragraphs?\s+\d+\s*[–-]\s*\d+", r"\b(?:19|20)\d\d\b", r"https?://\S+", r"Figure\s+\d+", r"Table\s+\d+",
               r"\([a-h]\)", r"\b\d{1,2}\s+(?:January|February|March|April|May|June|July|August|September|October|November|December)\b",
               r"Beta\$?\([^)]*\)", r"\b95%|\b90%|0\.95\b", r"1st/99th|\b1st\b|\b99th\b", r"[Pp]er 1,000"]
# A name the text must not print, if any: pass it in the environment variable BANNED_NAME.
FIRM = re.compile(re.escape(os.environ["BANNED_NAME"]) if os.environ.get("BANNED_NAME") else r"(?!x)x", re.I)
PRIVATE = re.compile(r"\[run\]|⟦[^⟧]*⟧|\bTODO\b|\blessons?\b|\bcourse\b|\bworksheets?\b|\brehearsal\b|\bmilestone\b|\bDecision \d\b|\bAct [1-6]\b"
                     r"|\bPart [A-D]\b|\bP[1-8]\([a-h]\)", re.I)


def stop(msg):
    raise SystemExit(msg)


def strip_comments(text):
    return re.sub(r"<!--.*?-->", "", text, flags=re.S)


def split_sections(text):
    """[(heading, [lines])]. The text before the first '## ' heading (the title) comes first, as "(title)"."""
    parts = re.split(r"^## ", text, flags=re.M)
    title = [ln for ln in parts[0].splitlines() if not re.match(r"^\*Draft\..*\*\s*$", ln.strip())]
    out = [("(title)", title)]
    for part in parts[1:]:
        head, _, body = part.partition("\n")
        out.append((head.strip(), body.splitlines()))
    return out


def classify(lines):
    """Each non-empty line becomes one of: main, table, caption, notes, references, figure."""
    kinds, mode = [], "main"
    for ln in lines:
        s = ln.strip()
        if not s:
            continue
        if s.startswith("**References**"):
            mode = "references"
        elif s.startswith("*Notes.*"):
            mode = "notes"
        if s.startswith("|"):
            kind = "table"
        elif s.startswith("!["):
            kind = "figure"
        elif mode != "main":
            kind = mode
        elif (s.startswith("*") and not s.startswith("**") and s.endswith("*")) or re.fullmatch(r"\*\*[^*]+\*\*", s):
            kind = "caption"                                                 # a note in italics, or a title in bold on its own line
        else:
            kind = "main"
        kinds.append((kind, s))
    return kinds


def words(lines):
    return sum(len(re.sub(r"\$\$.*?\$\$|\$[^$]*\$", " formula ", s).split()) for s in lines)


def numbers_in(s):
    """The numbers a reader sees in one line: (as printed, negative?, a percent sign follows?)."""
    t = s
    for pat in NOT_NUMBERS:
        t = re.sub(pat, lambda m: " " * len(m.group(0)), t)
    t = re.sub(r"\\[A-Za-z]+", lambda m: " " * len(m.group(0)), t)
    out = []
    for m in NUM.finditer(t):
        before, before2 = t[m.start() - 1: m.start()], t[max(0, m.start() - 2): m.start() - 1]
        negative = before in ("−", "-") and before2 in ("", " ", "(", "|", "[", ",", ":", "=", "{", "$")   # a sign, not a subtraction or a range
        out.append((m.group(0), negative, t[m.end(): m.end() + 2].lstrip("\\")[:1] == "%"))
    return out


def decimals(printed):
    return len(printed.split(".")[1]) if "." in printed else 0


def file_numbers(path):
    """Every number in one output file. A .csv is read cell by cell, so that two neighbouring cells are never read as
    one number with a thousands separator; a .json by its values; a .txt by the numbers in its text."""
    vals = []
    if path.endswith(".csv"):
        with open(path, newline="", encoding="utf-8", errors="replace") as f:
            for row in csv.reader(f):
                for cell in row:
                    try:
                        vals.append(float(cell.strip()))
                    except ValueError:
                        pass
    elif path.endswith(".json"):
        def walk(o):
            if isinstance(o, bool):
                return
            if isinstance(o, (int, float)):
                vals.append(float(o))
            elif isinstance(o, dict):
                for v in o.values():
                    walk(v)
            elif isinstance(o, list):
                for v in o:
                    walk(v)
        walk(json.load(open(path, encoding="utf-8")))
    else:
        raw = re.compile(r"(?<![\w.])[-−]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?(?![\w])")
        for m in raw.finditer(open(path, encoding="utf-8", errors="replace").read()):
            vals.append(float(m.group(0).replace(",", "").replace("−", "-")))
    return [v for v in vals if math.isfinite(v)]


def pools():
    """{section: [(file name, numbers)]}: the files of the section's act and of the acts before it. A section that
    has no act of its own (the title, the question, the limits, the method) is checked against every file."""
    loaded, by_section, so_far = {}, {}, []
    for head, pats in FILES:
        for pat in pats:
            for f in sorted(glob.glob(os.path.join(HERE, pat))):
                if f not in loaded:
                    loaded[f] = file_numbers(f)
                if f not in so_far:
                    so_far.append(f)
        by_section[head] = list(so_far)
    name = lambda f: os.path.relpath(f, os.path.join(HERE, ".."))
    return {h: [(name(f), loaded[f]) for f in fs] for h, fs in by_section.items()}, [(name(f), loaded[f]) for f in so_far]


def find(v, d, scales, files):
    """The first file that holds a number printing as v at d decimals, with the sign kept."""
    for fname, vals in files:
        for x in vals:
            for k in scales:
                if abs(round(x * k, d) - v) < 10 ** -(d + 3):
                    return fname + ("" if k == 1 else f" (times {k})")
    return ""


def audit(sections):
    by_section, everything = pools()
    from scipy.stats import beta, norm
    safe = {k: getattr(math, k) for k in ("exp", "log", "sqrt")} | {"abs": abs, "round": round, "min": min, "max": max}
    safe["U"] = lambda k, n: float(beta.ppf(0.95, k + 1, n - k))            # the one-sided 95% upper limit of Clopper and Pearson
    safe["z"] = lambda q: float(norm.ppf(q))                                # the standard normal quantile, for a reach
    derived = {(n, sec): expr for n, expr, sec in DERIVED}
    by_hand = {(n, sec): why for n, why, sec in BY_HAND}
    used, rows = set(), []
    for head, lines in sections:
        files = by_section.get(head, everything)
        header = ""
        prev_table = False
        for kind, s in classify(lines):
            if kind == "table" and not prev_table:
                header = s
            prev_table = kind == "table"
            if kind in ("references", "figure"):
                continue
            hint = s + (" " + header if kind == "table" else "")
            per_1000 = "per 1,000" in hint
            pct_col = kind == "table" and ("%" in header or "per cent" in header.lower())
            for printed, negative, pct in numbers_in(s):
                d = decimals(printed)
                mag = float(printed.replace(",", ""))
                v = -mag if negative else mag
                shown = ("−" if negative else "") + printed
                at = s.find(printed)
                context = s[max(0, at - 45): at + len(printed) + 25]
                if d == 0 and mag < 20:
                    status, src = "small whole number, not audited", ""
                elif printed in SETTINGS and not negative:
                    used.add(("SETTINGS", printed))
                    status, src = "a setting", "listed in SETTINGS"
                elif (shown, head) in derived or (printed, head) in derived:
                    key = (shown, head) if (shown, head) in derived else (printed, head)
                    used.add(("DERIVED",) + key)
                    try:
                        got = float(eval(derived[key], {"__builtins__": {}}, safe))
                        ok = abs(round(got, d) - v) < 10 ** -(d + 3) or abs(round(abs(got), d) - mag) < 10 ** -(d + 3) and not negative
                    except Exception as e:                                   # a formula that does not run is a finding
                        got, ok = repr(e), False
                    status, src = ("derived" if ok else f"DERIVED BUT THE FORMULA GIVES {got}"), derived[key]
                elif (shown, head) in by_hand or (printed, head) in by_hand:
                    key = (shown, head) if (shown, head) in by_hand else (printed, head)
                    used.add(("BY_HAND",) + key)
                    status, src = "by hand", by_hand[key]
                else:
                    scales = [1] + ([100] if pct or pct_col else []) + ([1000] if per_1000 else [])
                    src = find(v, d, scales, files)
                    status = "found in a file" if src else "IN NO FILE"
                rows.append({"section": head, "where": kind, "number": shown, "status": status, "source": src, "context": context})
    unused = [f'{kind} entry ("{n}", ..., "{sec}") matches no number in that section.' for kind, entries in (("DERIVED", DERIVED), ("BY_HAND", BY_HAND))
              for n, _, sec in entries if (kind, n, sec) not in used]
    unused += [f'SETTINGS entry "{n}" matches no number in the post.' for n in SETTINGS if ("SETTINGS", n) not in used]
    return rows, len(everything), unused


def definitions(sections):
    """A term set in bold inside a sentence is read as its definition. Bold table cells, bold titles on a line of
    their own and bold run-in headings are not. Returns (terms defined, terms used earlier than their definition)."""
    flat = " ".join(s for _, lines in sections for kind, s in classify(lines) if kind in ("main", "notes"))
    flat = re.sub(r"\$\$.*?\$\$", " ", flat)
    defined, early = [], []
    for m in re.finditer(r"\*\*([^*|]{3,40})\*\*", flat):
        term = m.group(1).strip()
        if term.endswith((".", ":", "?")) or term.lower() in ("references",):
            continue                                                         # a run-in heading, not a definition
        low = term.lower()
        if low in defined:
            continue
        defined.append(low)
        first = flat.lower().find(low)
        if 0 <= first < m.start():
            early.append(low)
    return defined, early


def glossary_terms():
    """Terms of the two glossaries of the working notes (Acts 1 to 5). Those files are not in this repository, and
    without them the list is empty. Act 6's terms describe the editing, not the model, so the post need not define them."""
    terms = []
    for rel in (("..", "..", "reference", "glossary.md"), ("..", "journey", "glossary.md")):
        path = os.path.join(HERE, *rel)
        if os.path.exists(path):
            for ln in open(path, encoding="utf-8").read().splitlines():
                m = re.match(r"^\|\s*\*\*([^*]+)\*\*", ln)
                if m and not ln.rstrip().endswith("| Act 6 |"):
                    terms.append(re.sub(r"\s*\(.*?\)", "", m.group(1)).strip().lower())
    return list(dict.fromkeys(terms))


def main():
    export = "--export" in sys.argv
    src = "draft.md" if os.path.exists(os.path.join(HERE, "draft.md")) else "post.md"      # the public copy holds post.md only
    raw = open(os.path.join(HERE, src), encoding="utf-8").read()
    body = strip_comments(raw)
    sections = split_sections(body)
    heads = [h for h, _ in sections]
    hard, soft = [], []

    print("THE POST, CHECKED" + (" (export requested)" if export else ""))
    print("\n1. length. Main text only; a formula counts as one word. Your budget is beside each section.")
    total = 0
    print(f"   {'section':40s} {'main':>5s} {'budget':>7s} {'tables':>7s} {'notes':>6s} {'refs':>5s}")
    for head, lines in sections:
        if head == "(title)":
            continue
        k = classify(lines)
        w = {kind: words([s for kk, s in k if kk == kind]) for kind in ("main", "caption", "notes", "references")}
        tables = sum(1 for i, (kk, _) in enumerate(k) if kk == "table" and (i == 0 or k[i - 1][0] != "table"))
        b = BUDGET.get(head)
        over = b is not None and w["main"] > 1.1 * b
        print(f"   {head[:40]:40s} {w['main']:5d} {('unset' if b is None else str(b)):>7s} {tables:7d} {w['notes']:6d} {w['references']:5d}{'  OVER' if over else ''}")
        total += w["main"]
        if over:
            soft.append(f'"{head}" has {w["main"]} words of main text against your budget of {b}.')
        if w["main"] == 0:
            hard.append(f'"{head}" is empty.')
    print(f"   {'all sections':40s} {total:5d}   about {total / 238:.0f} minutes at 238 words a minute (lesson section 6.7)")
    unset = [h for h in BUDGET if BUDGET[h] is None]
    if unset:
        hard.append("BUDGET is not set for: " + "; ".join(unset))
    missing = [h for h in BUDGET if h not in heads]
    if missing:
        hard.append("These sections named in BUDGET are not in draft.md: " + "; ".join(missing))

    print("\n2. the claim")
    if CLAIM is None:
        hard.append("CLAIM is not set.")
        print("   CLAIM is not set.")
    else:
        q = " ".join(" ".join(s for _, s in classify(dict(sections).get("The question", []))).split())
        found = " ".join(CLAIM.split()) in q
        print(f"   {'found' if found else 'NOT FOUND'} word for word in \"The question\": {CLAIM}")
        if not found:
            hard.append('The CLAIM is not in "The question" word for word.')

    print("\n3. every number, against the files of its own act and of the acts before it")
    rows, n_files, unused = audit(sections)
    with open(os.path.join(HERE, "numbers_audit.csv"), "w", newline="", encoding="utf-8") as f:
        wri = csv.DictWriter(f, fieldnames=["section", "where", "number", "status", "source", "context"])
        wri.writeheader(); wri.writerows(rows)
    print(f"   {n_files} files read. {len(rows)} numbers in the post (references and figure lines are not read;")
    print("   numbers written as words and whole numbers below 20 are not audited).")
    order = ["found in a file", "derived", "by hand", "a setting", "small whole number, not audited", "IN NO FILE"]
    print(f"   {'section':40s} " + " ".join(f"{o.split(',')[0][:15]:>15s}" for o in order))
    for head in heads:
        mine = [r for r in rows if r["section"] == head]
        if mine:
            print(f"   {head[:40]:40s} " + " ".join(f"{sum(r['status'] == o for r in mine):15d}" for o in order))
    print(f"   {'all':40s} " + " ".join(f"{sum(r['status'] == o for r in rows):15d}" for o in order))
    bad = [r for r in rows if r["status"] == "IN NO FILE" or r["status"].startswith("DERIVED BUT")]
    seen = []
    for r in bad:
        if (r["section"], r["number"]) not in seen:
            seen.append((r["section"], r["number"]))
            if len(seen) <= 80:
                print(f"   {r['status'][:11]:11s} {r['number']:>9s}  [{r['section'][:24]}] ...{r['context']}...")
    if len(seen) > 80:
        print(f"   ... and {len(seen) - 80} more: see numbers_audit.csv")
    if bad:
        hard.append(f"{len({n for _, n in seen})} different numbers, in {len(bad)} places, are in no file of their act and are not listed in DERIVED, BY_HAND or SETTINGS, or disagree with their formula.")
    soft += unused

    print("\n4. words that must not reach a reader (the title and the headings are read too)")
    n_words = 0
    for head, lines in sections:
        for s in ([head] if head != "(title)" else []) + [s for _, s in classify(lines)]:
            if FIRM.search(s):
                n_words += 1
                hard.append(f'"{head}" names the firm: ...{s[max(0, FIRM.search(s).start() - 30): FIRM.search(s).end() + 30]}...')
            for m in PRIVATE.finditer(s):
                n_words += 1
                hard.append(f'"{head}" has "{m.group(0)}", which points at material a reader does not have: ...{s[max(0, m.start() - 40): m.end() + 30]}...')
    print("   " + ("none found" if not n_words else f"{n_words} found: see the hard checks below"))

    print("\n5. definitions. A term set in bold inside a sentence is read as its definition.")
    defined, early = definitions(sections)
    print(f"   {len(defined)} terms set in bold: " + (", ".join(defined) if defined else "none"))
    for t in early:
        soft.append(f'"{t}" is used before the place where it is set in bold.')
    flat = body.lower()
    listed = [t for t in glossary_terms() if re.search(r"\b" + re.escape(t) + r"\b", flat) and t not in defined
              and not any(t in d2 or d2 in t for d2 in defined)]
    if listed:
        print(f"   A list to read by eye, not a check: {len(listed)} terms of the course and journey glossaries that the post uses and does not\n"
              "   set in bold. Some are everyday words, and some you define in running text. Define the ones a statement depends on.\n   "
              + ", ".join(listed))

    print("\n6. tables and figures")
    text_lines = " ".join(s for _, lines in sections for kind, s in classify(lines) if kind in ("main", "notes"))
    for label in ("Table", "Figure"):
        n_obj = sum(1 for h, lines in sections for i, (kk, _) in enumerate(classify(lines))
                    if (kk == "table" and (i == 0 or classify(lines)[i - 1][0] != "table") and label == "Table") or (kk == "figure" and label == "Figure"))
        anywhere = sorted({int(n) for n in re.findall(label + r"\s+(\d+)", body)})
        in_text = sorted({int(n) for n in re.findall(label + r"\s+(\d+)", text_lines)})
        print(f"   {n_obj} {label.lower()}s; numbered {anywhere if anywhere else 'none'}; named in a sentence {in_text if in_text else 'none'}")
        if anywhere != list(range(1, n_obj + 1)):
            soft.append(f"{label}s: {n_obj} in the post, numbered {anywhere or 'none'}. Number them 1 to {n_obj}.")
        elif in_text != anywhere:
            soft.append(f"{label}s {sorted(set(anywhere) - set(in_text))} are numbered and never named in a sentence.")
    we, i_ = len(re.findall(r"\b[Ww]e\b", body)), len(re.findall(r"\bI\b", body))
    if we and i_:
        soft.append(f'The post says "we" {we} times and "I" {i_} times. Choose one.')

    print("\nHARD CHECKS (each must pass before an export)")
    print("   " + ("\n   ".join(hard) if hard else "all pass"))
    print("\nSOFT CHECKS (yours to decide)")
    print("   " + ("\n   ".join(soft) if soft else "none"))

    if export:
        if hard:
            stop("\nNot exported: a hard check fails.")
        out = re.sub(r"^\*Draft\..*?\*\s*$", "", body, flags=re.M)
        out = re.sub(r"\n{3,}", "\n\n", out).strip() + "\n"
        open(os.path.join(HERE, "post.md"), "w", encoding="utf-8").write(out)
        print(f"\nwrote post.md ({len(out.split()):,} words in all) and numbers_audit.csv")
    else:
        print("\nwrote numbers_audit.csv")


if __name__ == "__main__":
    main()
