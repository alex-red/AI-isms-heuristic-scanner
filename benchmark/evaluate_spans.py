"""Score the scanner against human span annotations: the evaluation a style linter needs.

    python benchmark/evaluate_spans.py benchmark/annotations/*.jsonl
    python benchmark/evaluate_spans.py ann.jsonl --iou 0.3 --json eval.json

Document-level human-vs-AI AUC (benchmark/run.py) says whether scores separate two piles of
text. It cannot say whether a warning is *right*. This script answers the questions that matter
for a linter, following the evaluation used for span-level slop annotation (Shaib et al. 2025,
"Measuring AI 'Slop' in Text", arXiv 2509.19163):

* per-rule precision: of the warnings a rule raises, how many match a human-marked problem;
* per-category recall: of the problems people marked, how many some warning found;
* false alerts per 1,000 words, and the share of human-approved ("clean") documents that get
  any substantive warning, overall and by genre and writer group (e.g. non-native writers);
* agreement between annotators (pairwise span F1; Cohen's kappa and Gwet's AC1 on the
  document-level "needs revision" label; AC1 is reported because kappa is unstable when most
  documents are clean).

Annotation format: JSON Lines, one object per (document, annotator):

    {"id": "doc-17", "annotator": "a1", "text": "...",          # or "file": "path relative to this file"
     "profile": "general", "genre": "blog", "group": "L2",          # genre/group: optional, for slices
     "needs_revision": true,                                         # optional document judgement
     "spans": [{"start": 120, "end": 168, "category": "R01"}]}       # category: a rule id or a dimension

Annotate without seeing the scanner's output, and use your own categories where no rule fits
(they then count as misses for recall, which is the point). Matching is one-to-one: each human
span can be claimed by one warning, chosen by highest overlap (intersection over union of the
character sets) above `--iou`. Standard library only.
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "src"))

from ai_isms import analyze  # noqa: E402
from ai_isms.models import DIMENSIONS  # noqa: E402
from ai_isms.rules import RULES  # noqa: E402


def _chars(spans: list[tuple[int, int]]) -> set[int]:
    out: set[int] = set()
    for a, b in spans:
        out.update(range(a, b))
    return out


def iou(a: set[int], b: set[int]) -> float:
    return len(a & b) / len(a | b) if a or b else 0.0


def _matches(pred_cat: tuple[str, str], gold_cat: str) -> bool:
    rule_id, dimension = pred_cat
    return gold_cat in ("*", rule_id, dimension)


def match(pred: list[dict], gold: list[dict], threshold: float) -> list[tuple[int, int]]:
    """One-to-one (pred index, gold index) pairs, greedy by overlap, categories compatible."""
    cands = []
    for i, p in enumerate(pred):
        for j, g in enumerate(gold):
            if _matches((p["rule_id"], p["category"]), g["category"]):
                o = iou(p["chars"], g["chars"])
                if o >= threshold:
                    cands.append((o, i, j))
    used_p: set[int] = set()
    used_g: set[int] = set()
    out = []
    for o, i, j in sorted(cands, reverse=True):
        if i not in used_p and j not in used_g:
            used_p.add(i)
            used_g.add(j)
            out.append((i, j))
    return out


def load(paths: list[Path]) -> list[dict]:
    rows = []
    for path in paths:
        for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if not line.strip():
                continue
            row = json.loads(line)
            if "text" not in row:
                row["text"] = (path.parent / row["file"]).read_text(encoding="utf-8")
            row.setdefault("annotator", "a1")
            row.setdefault("spans", [])
            row["_where"] = f"{path.name}:{n}"
            rows.append(row)
    return rows


def kappa_ac1(pairs: list[tuple[bool, bool]]) -> tuple[float | None, float | None]:
    """Cohen's kappa and Gwet's AC1 for two raters on a binary label."""
    if not pairs:
        return None, None
    n = len(pairs)
    po = sum(a == b for a, b in pairs) / n
    p1 = sum(a for a, _ in pairs) / n
    p2 = sum(b for _, b in pairs) / n
    pe_k = p1 * p2 + (1 - p1) * (1 - p2)
    pi = (p1 + p2) / 2
    pe_g = 2 * pi * (1 - pi)
    kappa = (po - pe_k) / (1 - pe_k) if pe_k < 1 else None
    ac1 = (po - pe_g) / (1 - pe_g) if pe_g < 1 else None
    return kappa, ac1


def agreement(rows: list[dict], threshold: float) -> dict:
    by_doc: dict[str, list[dict]] = defaultdict(list)
    for r in rows:
        by_doc[r["id"]].append(r)
    f1s, labels = [], []
    for docs in by_doc.values():
        for x, y in combinations(docs, 2):
            gx = [{"rule_id": s["category"], "category": s["category"], "chars": _chars([(s["start"], s["end"])])}
                  for s in x["spans"]]
            gy = [{"category": s["category"], "chars": _chars([(s["start"], s["end"])])} for s in y["spans"]]
            m = len(match(gx, gy, threshold))
            if gx or gy:
                p = m / len(gx) if gx else 0.0
                r = m / len(gy) if gy else 0.0
                f1s.append(2 * p * r / (p + r) if p + r else 0.0)
            if "needs_revision" in x and "needs_revision" in y:
                labels.append((bool(x["needs_revision"]), bool(y["needs_revision"])))
    kappa, ac1 = kappa_ac1(labels)
    return {"doc_pairs": len(f1s), "span_f1_mean": round(statistics.fmean(f1s), 3) if f1s else None,
            "needs_revision_pairs": len(labels), "cohen_kappa": None if kappa is None else round(kappa, 3),
            "gwet_ac1": None if ac1 is None else round(ac1, 3)}


def evaluate(rows: list[dict], threshold: float = 0.5, min_severity: int = 2) -> dict:
    tp: Counter = Counter()
    fp: Counter = Counter()
    gold_n: Counter = Counter()
    gold_hit: Counter = Counter()
    words = 0
    false_alerts = 0
    slices: dict[str, dict[str, int]] = defaultdict(lambda: {"clean_docs": 0, "clean_flagged": 0, "docs": 0})
    for r in rows:
        report = analyze(r["text"], profile=r.get("profile", "general"))
        words += report.metrics["words"]
        pred = [{"rule_id": f.rule_id, "category": f.category, "severity": f.severity,
                 "chars": _chars([(s.start, s.end) for s in f.spans])}
                for f in report.findings if f.weight > 0]
        gold = [{"category": s["category"], "chars": _chars([(s["start"], s["end"])])} for s in r["spans"]]
        pairs = match(pred, gold, threshold)
        hit_p = {i for i, _ in pairs}
        hit_g = {j for _, j in pairs}
        for i, p in enumerate(pred):
            (tp if i in hit_p else fp)[p["rule_id"]] += 1
            if i not in hit_p:
                false_alerts += 1
        for j, g in enumerate(gold):
            gold_n[g["category"]] += 1
            if j in hit_g:
                gold_hit[g["category"]] += 1
        clean = not r["spans"] and not r.get("needs_revision", False)
        flagged = any(p["severity"] >= min_severity for p in pred)
        for key in ("all", f"genre:{r.get('genre', '?')}", f"group:{r.get('group', '?')}"):
            sl = slices[key]
            sl["docs"] += 1
            if clean:
                sl["clean_docs"] += 1
                sl["clean_flagged"] += flagged

    rules = sorted(set(tp) | set(fp))
    return {
        "documents": len(rows), "words": words, "iou": threshold,
        "per_rule": {r: {"warnings": tp[r] + fp[r], "matched": tp[r],
                         "precision": round(tp[r] / (tp[r] + fp[r]), 3)} for r in rules},
        "per_category": {c: {"annotated": gold_n[c], "found": gold_hit[c], "recall": round(gold_hit[c] / gold_n[c], 3)}
                         for c in sorted(gold_n)},
        "false_alerts_per_1000_words": round(1000 * false_alerts / max(words, 1), 2),
        "clean_document_fpr": {k: {**v, "rate": round(v["clean_flagged"] / v["clean_docs"], 3) if v["clean_docs"] else None}
                               for k, v in sorted(slices.items())},
        "agreement": agreement(rows, threshold),
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("files", nargs="+", type=Path)
    ap.add_argument("--iou", type=float, default=0.5, help="minimum overlap for a warning to match a span (default 0.5)")
    ap.add_argument("--min-severity", type=int, default=2, help="severity that counts as a substantive warning (default 2)")
    ap.add_argument("--annotator", help="score against one annotator only (default: every row)")
    ap.add_argument("--json", type=Path, help="also write the result as JSON")
    args = ap.parse_args()

    rows = load(args.files)
    scored = [r for r in rows if not args.annotator or r["annotator"] == args.annotator]
    res = evaluate(scored, args.iou, args.min_severity)
    res["agreement"] = agreement(rows, args.iou)
    unknown = sorted({s["category"] for r in rows for s in r["spans"]} - set(DIMENSIONS) - set(RULES) - {"*"})
    print(f"{res['documents']} annotated documents, {res['words']} words, IoU ≥ {res['iou']}")
    print(f"\n{'rule':6}{'warnings':>10}{'matched':>9}{'precision':>11}")
    for rid, v in res["per_rule"].items():
        print(f"{rid:6}{v['warnings']:>10}{v['matched']:>9}{v['precision']:>11.2f}")
    print(f"\n{'annotated category':22}{'n':>5}{'found':>7}{'recall':>8}")
    for c, v in res["per_category"].items():
        print(f"{c:22}{v['annotated']:>5}{v['found']:>7}{v['recall']:>8.2f}")
    print(f"\nFalse alerts per 1,000 words: {res['false_alerts_per_1000_words']}")
    print("Clean documents with a substantive warning (severity ≥ %d):" % args.min_severity)
    for k, v in res["clean_document_fpr"].items():
        if v["clean_docs"]:
            print(f"  {k:24}{v['clean_flagged']}/{v['clean_docs']}  ({v['rate']:.0%})")
    a = res["agreement"]
    if a["doc_pairs"] or a["needs_revision_pairs"]:
        print(f"\nAgreement: span F1 {a['span_f1_mean']} over {a['doc_pairs']} document pairs; "
              f"needs-revision kappa {a['cohen_kappa']}, AC1 {a['gwet_ac1']} ({a['needs_revision_pairs']} pairs)")
    if unknown:
        print(f"\nCategories with no matching rule (count toward recall only): {', '.join(unknown)}")
    if args.json:
        args.json.write_text(json.dumps(res, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
