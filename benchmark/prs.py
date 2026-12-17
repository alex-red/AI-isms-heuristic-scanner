"""Scan real GitHub pull request descriptions from before and after the Claude writing style spread.

    python benchmark/prs.py                       # download the pinned days once, then scan
    python benchmark/prs.py --corpus ~/src/load-bearing   # read days from a local checkout instead
    python benchmark/prs.py --mine                # also rank words: late-claude vs early
    python benchmark/prs.py --json benchmark/results-prs.json

The descriptions come from load-bearing (github.com/louisabraham/load-bearing, MIT), which samples
public PR descriptions every day. Three groups, each from one week:

- `early`: a week of January 2025, when the arrived style was under 1% of descriptions. Mostly
  human-written; the closest thing to a pre-LLM baseline this corpus has.
- `late-claude`: a week of October 2026, descriptions load-bearing's classifier puts in the
  arrived component with P > 0.99. Mostly written by or with recent Claude models.
- `late-other`: the same week, P < 0.01. Written in 2026 in any other way.
- `late-all`: the same week with no selection, about a quarter of it in the arrived style.

These are proxy labels. `late-claude` is chosen by vocabulary, so L07 (which is vocabulary) is
judged on `early` vs `late-all` as well, where the selection cannot help it. Every text
is scanned with the `technical` profile, after dropping bot accounts and tool-generated bodies
and cutting boilerplate lines that several authors share. Downloads go to benchmark/data/prs/ (gitignored): the
descriptions belong to their authors and are never committed. Standard library only.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import random
import re
import statistics
import sys
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "src"))
sys.path.insert(0, str(HERE))

from ai_isms import __version__, analyze  # noqa: E402
from ai_isms.text import parse  # noqa: E402
from fetch import http_get  # noqa: E402
from loadbearing import COMMIT, MIN_WORDS, RAW, Model, is_bot, tokens  # noqa: E402
from mine import lift, print_lift, words  # noqa: E402
from run import THRESHOLDS, auc  # noqa: E402

DATA = HERE / "data" / "prs"
GROUPS = ("early", "late-all", "late-claude", "late-other")
MAX_PER_AUTHOR = 3  # per group, as load-bearing caps an author per week
MIN_SCAN_WORDS = 80  # the scanner grades nothing shorter
TEMPLATE_LINE_CHARS = 20  # shorter lines ("## Summary", "Fixes #12") are left alone
TEMPLATE_AUTHORS = 3  # a line this many authors posted is boilerplate
# Tool-generated bodies posted from personal accounts, which the bot-login filter cannot see.
GENERATED_RE = re.compile(
    r"snyk has created this pr|this pr was (?:automatically|auto-)(?:created|generated)|"
    r"this pull request was (?:automatically|auto-)(?:created|generated)|renovate|dependabot|"
    r"<!-- (?:release notes|commits) generated|bumps? \[?[\w./@-]+\]?(?:\([^)]*\))? from \S+ to \S+", re.I)


def corpus_files(days: list[str], corpus: Path | None) -> tuple[str, list[Path]]:
    """model.js source and the day files, from a checkout or from the pinned commit."""
    if corpus:
        files = [corpus / "data" / "days" / f"{d}.jsonl" for d in days]
        missing = [f.name for f in files if not f.exists()]
        if missing:
            raise SystemExit(f"not in {corpus}: {', '.join(missing)}")
        return (corpus / "model.js").read_text(encoding="utf-8"), files
    (DATA / "days").mkdir(parents=True, exist_ok=True)
    model = DATA / f"model-{COMMIT[:8]}.js"
    todo = [(model, f"{RAW}/model.js")] + [(DATA / "days" / f"{d}.jsonl", f"{RAW}/data/days/{d}.jsonl") for d in days]
    for path, url in todo:
        if not path.exists():
            print(f"fetching {url}", file=sys.stderr)
            path.write_text(http_get(url), encoding="utf-8")
    return model.read_text(encoding="utf-8"), [p for p, _ in todo[1:]]


def _boilerplate(rows: list[dict]) -> set[str]:
    """Lines that several different authors posted: PR templates, tool banners, signatures.

    Nobody wrote those for this PR, and the early week is full of them, so they are cut from
    every description before it is scanned or classified. What the author typed into the
    template stays.
    """
    authors: dict[str, set[str]] = {}
    for r in rows:
        for line in {ln.strip() for ln in r["body"].splitlines()}:
            if len(line) >= TEMPLATE_LINE_CHARS:
                authors.setdefault(line, set()).add(r["author"])
    return {line for line, a in authors.items() if len(a) >= TEMPLATE_AUTHORS}


def descriptions(files: list[Path]) -> list[dict]:
    """Human-account descriptions, boilerplate removed, long enough to grade, deduplicated and author-capped."""
    raw = []
    for f in files:
        for line in f.read_text(encoding="utf-8").splitlines():
            row = json.loads(line)
            author = row.get("author") or ""
            if not is_bot(author) and not GENERATED_RE.search(row.get("body") or ""):
                raw.append({"author": author, "repo": row.get("repo", ""), "ts": row.get("ts", ""),
                            "body": (row.get("body") or "").replace("\r\n", "\n")})
    shared = _boilerplate(raw)
    seen: set[frozenset] = set()
    per_author: Counter = Counter()
    out = []
    for r in raw:
        body = "\n".join(ln for ln in r["body"].split("\n") if ln.strip() not in shared).strip()
        key = frozenset(tokens(body))
        if len(key) < MIN_WORDS or key in seen:
            continue
        seen.add(key)
        # Eligibility uses the scanner's own prose word count (code, URLs, comments and tables
        # masked), so every sampled description can be graded; counting raw whitespace words let
        # a third of early-2025 descriptions in only to be dropped later as ungradeable.
        # Short descriptions no longer use up an author's quota either.
        if per_author[r["author"]] >= MAX_PER_AUTHOR or parse(body).word_count < MIN_SCAN_WORDS:
            continue
        per_author[r["author"]] += 1
        out.append({**r, "body": body})
    return out


def week(start: str, n: int) -> list[str]:
    d = date.fromisoformat(start)
    return [(d + timedelta(days=i)).isoformat() for i in range(n)]


def sample(rows: list[dict], n: int, seed: int) -> list[dict]:
    rows = sorted(rows, key=lambda r: (r["ts"], r["author"]))
    return random.Random(seed).sample(rows, min(n, len(rows)))


def _prose_dashes(body: str) -> int:
    """Em dashes in prose only, to match the masked prose word count the rate is divided by."""
    doc = parse(body)
    return sum(doc.masked.count("—", s.start, s.end) for s in doc.sentences
               if doc.paragraphs[s.para].kind in ("prose", "quote", "list_item"))


def scan(rows: list[dict]) -> list[dict]:
    out = []
    for r in rows:
        report = analyze(r["body"], profile="technical", source=r["repo"])
        out.append({
            "group": r["group"], "p_claude": round(r["p"], 4), "words": report.metrics.get("words") or len(r["body"].split()),
            "score": report.scores["overall"], "findings": Counter(f.rule_id for f in report.findings),
            "dashes": _prose_dashes(r["body"]),
            "sha256": hashlib.sha256(r["body"].encode("utf-8")).hexdigest()[:16],
        })
    return out


def summarize(rows: list[dict]) -> None:
    by = {g: [r for r in rows if r["group"] == g and r["score"] is not None] for g in GROUPS}
    print(f"{'group':13}{'n':>5}{'median':>8}{'p90':>7}   share >= " + " / ".join(map(str, THRESHOLDS)) + f"{'em dash /10k':>15}")
    for g, rs in by.items():
        if not rs:
            continue
        s = sorted(r["score"] for r in rs)
        shares = " / ".join(f"{100 * sum(x >= t for x in s) / len(s):.0f}%" for t in THRESHOLDS)
        dash = 1e4 * sum(r["dashes"] for r in rs) / sum(r["words"] for r in rs)
        print(f"{g:13}{len(s):>5}{statistics.median(s):>8.1f}{s[int(0.9 * (len(s) - 1))]:>7.1f}   {shares:20}{dash:>12.1f}")

    sc = {g: [r["score"] for r in rs] for g, rs in by.items()}
    print("\nSeparation (AUC; 0.5 = no signal)")
    for a, b in (("late-claude", "early"), ("late-claude", "late-other"), ("late-other", "early"), ("late-all", "early")):
        v = auc(sc[a], sc[b])
        print(f"  {a} vs {b:12} " + ("n/a" if v is None else f"{v:.3f}"))

    rules = sorted({rid for r in rows for rid in r["findings"]})
    words_in = {g: max(sum(r["words"] for r in rs), 1) for g, rs in by.items()}
    print("\nFindings per 1,000 words, and share of texts with one")
    print(f"  {'rule':6}" + "".join(f"{g:>22}" for g in GROUPS))
    for rid in rules:
        cells = []
        for g, rs in by.items():
            n = sum(r["findings"].get(rid, 0) for r in rs)
            docs = sum(1 for r in rs if rid in r["findings"])
            cells.append(f"{1000 * n / words_in[g]:>12.2f} {100 * docs / max(len(rs), 1):>7.0f}%")
        print(f"  {rid:6}" + "".join(f"{c:>22}" for c in cells))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--corpus", type=Path, metavar="DIR", help="a load-bearing checkout to read days and model.js from")
    ap.add_argument("--early", default="2025-01-06", help="first day of the early week (default 2025-01-06)")
    ap.add_argument("--late", default="2026-10-05", help="first day of the late week (default 2026-10-05)")
    ap.add_argument("--days", type=int, default=7, help="days per week (default 7)")
    ap.add_argument("-n", type=int, default=300, help="descriptions scanned per group (default 300)")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--mine", action="store_true", help="also rank words by lift, late-claude vs early")
    ap.add_argument("--json", metavar="PATH", help="write per-description results (no text) to PATH")
    args = ap.parse_args()

    model_src, files = corpus_files(week(args.early, args.days) + week(args.late, args.days), args.corpus)
    model = Model(model_src)
    early_files, late_files = files[: args.days], files[args.days :]

    pool: dict[str, list[dict]] = {g: [] for g in GROUPS}
    for group, fs in (("early", early_files), ("late", late_files)):
        for r in descriptions(fs):
            p = model.posterior(r["body"])
            r["p"] = p[0] if p else 0.0
            if group == "early":
                pool["early"].append({**r, "group": "early"})
                continue
            pool["late-all"].append({**r, "group": "late-all"})
            if not p:
                continue  # no posterior (too few known words): belongs to neither late subgroup
            if r["p"] > 0.99:
                pool["late-claude"].append({**r, "group": "late-claude"})
            elif r["p"] < 0.01:
                pool["late-other"].append({**r, "group": "late-other"})
    picked = [r for g in GROUPS for r in sample(pool[g], args.n, args.seed)]
    print(f"ai-isms {__version__} · load-bearing {COMMIT[:8]} (model {model.generated}) · profile technical · "
          f"descriptions of {MIN_SCAN_WORDS}+ words\n" + "  ".join(f"{g}: {sum(r['group'] == g for r in picked)} of {len(pool[g])}" for g in GROUPS) + "\n")

    rows = scan(picked)
    summarize(rows)

    if args.mine:
        docs = {g: [(r["author"], words(r["body"])) for r in picked if r["group"] == g] for g in GROUPS}
        print("\nWords by lift, late-claude vs early (floor: 5 distinct authors)")
        print_lift(lift(docs["late-claude"], docs["early"], floor=5), 60, "late-claude", "early")

    if args.json:
        payload = {"version": __version__, "load_bearing": COMMIT, "early": args.early, "late": args.late,
                   "samples": [{**r, "findings": dict(r["findings"])} for r in rows]}
        Path(args.json).write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        print(f"\nresults → {args.json}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
