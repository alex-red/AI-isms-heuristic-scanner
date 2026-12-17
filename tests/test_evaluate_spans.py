"""The span-level evaluation harness (benchmark/evaluate_spans.py)."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "benchmark"))

from evaluate_spans import evaluate, kappa_ac1, load  # noqa: E402

SLOP = "Great question! In today's fast-paced world, we need to embrace change. It's not a tool, it's a mindset."
CLEAN = "We moved the cache to Redis in March. p95 latency fell from 180 ms to 40 ms on the checkout path."


def _rows(tmp_path):
    t01 = SLOP.index("Great question")
    l03 = SLOP.index("In today")
    f = tmp_path / "ann.jsonl"
    f.write_text("\n".join(json.dumps(r) for r in [
        {"id": "slop", "annotator": "a1", "text": SLOP, "needs_revision": True,
         "spans": [{"start": t01, "end": t01 + 14, "category": "T01"},
                   {"start": l03, "end": l03 + 31, "category": "L03"},
                   {"start": 0, "end": 5, "category": "made-up-category"}]},
        {"id": "slop", "annotator": "a2", "text": SLOP, "needs_revision": True,
         "spans": [{"start": t01, "end": t01 + 14, "category": "T01"}]},
        {"id": "clean", "annotator": "a1", "text": CLEAN, "needs_revision": False, "genre": "technical", "spans": []},
        {"id": "clean", "annotator": "a2", "text": CLEAN, "needs_revision": False, "genre": "technical", "spans": []},
    ]))
    return load([f])


def test_precision_recall_and_clean_fpr(tmp_path):
    rows = [r for r in _rows(tmp_path) if r["annotator"] == "a1"]
    res = evaluate(rows, threshold=0.5)
    assert res["per_rule"]["T01"]["precision"] == 1.0
    assert res["per_category"]["T01"]["recall"] == 1.0
    assert res["per_category"]["made-up-category"]["recall"] == 0.0  # no rule for it: a miss, as intended
    assert res["clean_document_fpr"]["all"]["clean_docs"] == 1
    assert res["clean_document_fpr"]["all"]["clean_flagged"] == 0


def test_agreement(tmp_path):
    res = evaluate(_rows(tmp_path))
    a = res["agreement"]
    assert a["needs_revision_pairs"] == 2 and a["cohen_kappa"] == 1.0
    assert 0 < a["span_f1_mean"] <= 1


def test_kappa_and_ac1_diverge_when_prevalence_is_low():
    # 9 of 10 documents clean for both raters, one disagreement: kappa collapses, AC1 doesn't.
    pairs = [(False, False)] * 9 + [(True, False)]
    kappa, ac1 = kappa_ac1(pairs)
    assert kappa == 0.0 and ac1 > 0.85
