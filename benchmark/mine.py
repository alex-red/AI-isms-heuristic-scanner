"""Rank words and phrases by how much more often one group of texts uses them than another.

    python benchmark/mine.py                         # ai-typical vs human samples in manifest.json
    python benchmark/mine.py --ngram 2 --top 40      # two-word phrases
    python benchmark/mine.py --method lift           # load-bearing's smoothed ratio instead
    python benchmark/mine.py --lexicon               # rate of each L01/L07 term in each group

Default method: weighted log-odds with an informative Dirichlet prior (Monroe, Colaresi & Quinn
2008, "Fightin' Words"), the standard way to compare word use between two corpora. The prior is
the pooled frequency of each term, scaled to `--prior` pseudo-counts, which shrinks rare terms
toward zero instead of letting a word seen twice top the list:

    delta(w) = log((y_a + a_w) / (n_a + a_0 - y_a - a_w)) - log((y_b + a_w) / (n_b + a_0 - y_b - a_w))
    z(w)     = delta(w) / sqrt(1 / (y_a + a_w) + 1 / (y_b + a_w))

z combines effect size with how much evidence there is for it. |z| > 3 is a reasonable bar for
"worth reading"; with thousands of candidate terms some will pass by chance, so read concordances
before adding anything to lexicon.py.

`--method lift` is load-bearing's ratio (github.com/louisabraham/load-bearing, README §6):
lift(w) = (in_w / N_in) / ((out_w + floor / 2) / N_out).

Both methods require a term in at least `--floor` distinct *inside* sources (authors when
known, otherwise documents), so one long text repeating a term can't put it on top. Text is
tokenized the way the scanner sees it: code, URLs and markup are masked out, and n-grams never
cross a sentence or document boundary.

The benchmark is small and its AI samples share topics, so the top of the list is often topic
words ("technology", "digital") rather than style. Treat the output as candidates to read, not a
list to paste. `benchmark/prs.py --mine` runs the same ranking on thousands of PR descriptions.
Standard library only.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "src"))
sys.path.insert(0, str(HERE))

from run import LABELS, load  # noqa: E402

# Lowercased words with inner hyphens/apostrophes ("load-bearing", "don't"), plus the em dash.
WORD_RE = re.compile(r"[a-z]+(?:['’-][a-z]+)*|—")

Doc = tuple[str, list[str]]  # (source id, tokens)


def words(text: str) -> list[str]:
    """Tokens of raw text (no masking). Kept for callers that tokenize their own way (prs.py)."""
    return WORD_RE.findall(text.lower())


def prose_sentences(text: str) -> list[list[str]]:
    """Tokens of each prose sentence as the scanner sees it: code, URLs and markup masked."""
    from ai_isms.text import parse

    doc = parse(text)
    return [WORD_RE.findall(doc.masked[s.start:s.end].lower()) for s in doc.sentences
            if doc.paragraphs[s.para].kind in ("prose", "quote", "list_item")]


def grams(sentences: list[list[str]], n: int) -> list[str]:
    """n-grams within each sentence (never across one)."""
    out: list[str] = []
    for toks in sentences:
        out.extend(" ".join(toks[i:i + n]) for i in range(len(toks) - n + 1))
    return out


def _sources(docs: list[Doc]) -> dict[str, set[str]]:
    src: dict[str, set[str]] = {}
    for sid, toks in docs:
        for t in set(toks):
            src.setdefault(t, set()).add(sid)
    return src


def lift(inside: list[Doc], outside: list[Doc], floor: int = 3) -> list[tuple[str, float, int, int]]:
    """(word, lift, inside count, outside count), highest lift first."""
    x_in: Counter = Counter()
    x_out: Counter = Counter()
    for docs, x in ((inside, x_in), (outside, x_out)):
        for _, toks in docs:
            x.update(toks)
    src = _sources(inside)
    n_in, n_out = max(sum(x_in.values()), 1), max(sum(x_out.values()), 1)
    out = [(w, (x_in[w] / n_in) / ((x_out[w] + floor / 2) / n_out), x_in[w], x_out[w])
           for w in x_in if len(src.get(w, ())) >= floor]
    return sorted(out, key=lambda r: (-r[1], r[0]))


def log_odds(inside: list[Doc], outside: list[Doc], floor: int = 3,
             prior: float = 500.0) -> list[tuple[str, float, float, int, int]]:
    """(term, z, delta, inside count, outside count), highest z first (Monroe et al. 2008)."""
    y_a: Counter = Counter()
    y_b: Counter = Counter()
    for _, toks in inside:
        y_a.update(toks)
    for _, toks in outside:
        y_b.update(toks)
    n_a, n_b = sum(y_a.values()), sum(y_b.values())
    pooled = y_a + y_b
    n = max(n_a + n_b, 1)
    src = _sources(inside)
    out = []
    for w in y_a:
        if len(src.get(w, ())) < floor:
            continue
        a_w = prior * pooled[w] / n
        a_0 = prior
        d = (math.log((y_a[w] + a_w) / (n_a + a_0 - y_a[w] - a_w))
             - math.log((y_b[w] + a_w) / (n_b + a_0 - y_b[w] - a_w)))
        var = 1 / (y_a[w] + a_w) + 1 / (y_b[w] + a_w)
        out.append((w, d / math.sqrt(var), d, y_a[w], y_b[w]))
    return sorted(out, key=lambda r: (-r[1], r[0]))


def rates(groups: dict[str, list[Doc]], terms: list[str]) -> list[tuple[str, list[float]]]:
    """Appearances per 10,000 words of each term in each group, multi-word terms included.

    Counted document by document, so a phrase can't be formed across two documents."""
    size = {g: max(sum(len(t) for _, t in docs), 1) for g, docs in groups.items()}
    out = []
    for term in terms:
        pat = re.compile(r"(?<![\w'’-])" + re.escape(term.lower()) + r"(?![\w'’-])")
        out.append((term, [1e4 * sum(len(pat.findall(" ".join(t))) for _, t in groups[g]) / size[g] for g in groups]))
    return out


def print_lift(rows: list[tuple[str, float, int, int]], top: int, inside: str, outside: str) -> None:
    print(f"{'word':24}{'lift':>8}{inside:>14}{outside:>14}")
    for w, r, a, b in rows[:top]:
        print(f"{w:24}{r:>8.1f}{a:>14}{b:>14}")


def print_log_odds(rows: list[tuple[str, float, float, int, int]], top: int, inside: str, outside: str,
                   n_in: int, n_out: int) -> None:
    print(f"{'term':28}{'z':>7}{'log-odds':>10}{inside + '/10k':>16}{outside + '/10k':>16}")
    for w, z, d, a, b in rows[:top]:
        print(f"{w:28}{z:>7.1f}{d:>10.2f}{1e4 * a / max(n_in, 1):>16.1f}{1e4 * b / max(n_out, 1):>16.1f}")


def print_rates(groups: dict[str, list[Doc]], terms: list[str], title: str) -> None:
    print(f"\n{title} (appearances per 10,000 words)")
    print(f"  {'term':22}" + "".join(f"{g:>14}" for g in groups))
    for term, rs in rates(groups, terms):
        if any(rs):
            print(f"  {term:22}" + "".join(f"{r:>14.2f}" for r in rs))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--inside", nargs="+", default=["ai-typical"], choices=LABELS, help="labels to find characteristic terms of")
    ap.add_argument("--outside", nargs="+", default=["human"], choices=LABELS, help="labels to compare against")
    ap.add_argument("--method", choices=["logodds", "lift"], default="logodds")
    ap.add_argument("--ngram", type=int, default=1, choices=[1, 2, 3], help="term length in words (default 1)")
    ap.add_argument("--floor", type=int, default=3, help="distinct inside samples a term must appear in (default 3)")
    ap.add_argument("--prior", type=float, default=500.0, help="Dirichlet prior size for --method logodds")
    ap.add_argument("--top", type=int, default=50)
    ap.add_argument("--lexicon", action="store_true", help="print the rate of every L01 and L07 term per group instead")
    args = ap.parse_args()

    manifest = json.loads((HERE / "manifest.json").read_text(encoding="utf-8"))
    groups: dict[str, list[Doc]] = {"inside": [], "outside": []}
    for entry in manifest["samples"]:
        side = "inside" if entry["label"] in args.inside else "outside" if entry["label"] in args.outside else None
        text = load(entry) if side else None
        if text is not None:
            groups[side].append((entry["id"], grams(prose_sentences(text), args.ngram)))
    if not groups["inside"] or not groups["outside"]:
        print("no samples on one side (run benchmark/fetch.py for the human texts)", file=sys.stderr)
        return 1
    a, b = "+".join(args.inside), "+".join(args.outside)
    print(f"{len(groups['inside'])} {a} samples vs {len(groups['outside'])} {b} samples\n")

    if args.lexicon:
        from ai_isms.lexicon import AI_VOCAB, AI_VOCAB_2026
        words_only = {g: [(sid, [w for w in toks]) for sid, toks in docs] for g, docs in groups.items()}
        if args.ngram != 1:
            print("--lexicon counts single words; ignoring --ngram", file=sys.stderr)
        named = {a: words_only["inside"], b: words_only["outside"]}
        print_rates(named, list(AI_VOCAB_2026), "L07 terms")
        print_rates(named, list(AI_VOCAB), "L01 terms")
    elif args.method == "lift":
        print_lift(lift(groups["inside"], groups["outside"], args.floor), args.top, a, b)
    else:
        n_in = sum(len(t) for _, t in groups["inside"])
        n_out = sum(len(t) for _, t in groups["outside"])
        print_log_odds(log_odds(groups["inside"], groups["outside"], args.floor, args.prior), args.top, a, b, n_in, n_out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
