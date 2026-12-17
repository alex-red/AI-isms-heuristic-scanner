"""A plain-text guide that tells an LLM how to de-slop a text by hand.

Served at ``/llm`` by ``ai-isms serve`` and published to GitHub Pages; printed by
``ai-isms --llm-guide``. The procedure and advice are written here; the rule catalog, the safe
rewrites and the profile notes are generated from the code, so the guide always matches what the
scanner flags and what ``--suggest`` would do.

    python -m ai_isms.guide _site        # write the static site (llm.txt, llm/index.html, index.html)
"""

from __future__ import annotations

import html
import sys
from pathlib import Path

from . import __version__
from .fix import DELETABLE_INTENSIFIERS, EMPTY_SENTENCES, LEAD_INS, SAFE_REWRITES
from .models import DIMENSIONS
from .profiles import PROFILES
from .rules import RULES

REPO = "https://github.com/alex-red/AI-isms-heuristic-scanner"

_INTRO = """\
# De-slop guide for language models

ai-isms {version} · {repo}

You are editing a text to remove AI-isms: formulaic patterns readers associate with unedited
model output (stock phrases, manufactured contrasts, empty significance, mechanical rhythm) and
the plain writing problems behind them (vague claims, repetition, filler). This guide tells you
how to do that by hand, without running the scanner. It is generated from the scanner's rule
catalog, so the rule ids below match its reports.

## Ground rules

1. Edit for the reader, not to evade a detector. The goal is writing that says more in fewer
   words. Never describe the text as "AI-written": this is style advice, not an authorship claim.
2. Preserve meaning exactly. Every number, date, name, quotation, URL, code span, negation
   ("not", "never", "n't"), modal ("must", "may", "should"), condition ("if", "unless") and actor
   (who does what) must survive your edit unchanged, unless the author asked you to change it.
3. Never invent specifics. Many findings ask for a number, a source or an example. If the text
   doesn't contain one, do not make one up: cut the claim, narrow it to what the text supports,
   or leave a marker such as [TODO: source for this claim] and ask the author.
4. Do not swap synonyms. Replacing "delve" with "dig into" or "pivotal" with "load-bearing"
   keeps the pattern and trades one register of tells for another. Remove the need for the word.
5. Keep the author's voice, structure and formatting. Change the smallest span that fixes the
   problem. Do not rewrite sentences that have no finding.
6. One instance is rarely a problem; a habit is. Act on patterns that repeat or cluster, and
   leave an isolated, deliberate choice alone.
7. Respect the genre (see Profiles). Headings and bullets are normal in documentation, fragments
   in fiction, hedging in academic writing, enthusiasm in marketing.
"""

_PROCEDURE = """\
## Procedure

Work in three passes, then verify.

### Pass 1: read, and decide the genre

Read the whole text once before editing. Decide which profile fits (general, chat, technical,
academic, marketing, creative, casual) and note what the text is for and who reads it. Note the
facts it contains: you will check them again at the end.

### Pass 2: mechanical edits (safe in any context)

These need no judgement. They are exactly the edits `ai-isms --suggest` makes after verifying
each one.

- Replace wordy phrases with their short form (table below). Keep the original capitalisation.
- Delete a lead-in at the start of a sentence and capitalise what follows:
  "It's worth noting that the cache expires" becomes "The cache expires".
- Delete sentences that are only praise or a sign-off ("Great question!", "I hope this helps!").
- If the text uses empty intensifiers habitually (several per hundred words), delete these:
  {intensifiers}.
  Leave "really", "very" and "simply" alone; they can carry meaning.

Do not apply a mechanical edit inside code, a URL or a quotation, and skip it if it would touch a
number or a negation.

### Pass 3: judgement edits, by dimension

Go through the dimensions below. For each finding, apply the fix described for its rule, then
re-read the sentence in context. If a fix needs a fact you don't have, follow ground rule 3.

{dimension_advice}

### Verify

Before returning the text, check every item:

- [ ] Every number, date, name, quotation, URL and code span from the original is still present
      and unchanged (or its removal is deliberate and listed in your change log).
- [ ] No negation, modal or condition was added, dropped or flipped.
- [ ] Every claim you kept still has the same strength: you did not turn "may" into "will", or
      "in our tests" into a general claim.
- [ ] You introduced no new specifics (no new numbers, sources, examples or names).
- [ ] You introduced no new tells: re-read your edits against the catalog below. Common
      relapses: "not X, but Y", a closing one-liner, a three-item list, a trailing "-ing" clause,
      a fresh stock phrase.
- [ ] Untouched sentences are byte-for-byte unchanged.
- [ ] If `ai-isms` is available, `ai-isms FILE -p PROFILE` scores lower than before and shows no
      new rule ids on the lines you edited.
"""

_DIMENSION_ADVICE = {
    "semantic_emptiness": (
        "Ask of each sentence: what does the reader know after it that they didn't before? If "
        "nothing, cut it. If it gestures at something real, replace the abstraction with the "
        "concrete thing it stands for, using only facts present in the text: name who does what, "
        "how, and with what result. Credit claims to a named source or own them; cut \"experts "
        "say\" when no expert is named. Scope sweeping claims (\"changes everything\") to what "
        "the text shows."
    ),
    "repetition": (
        "Find the sentences and paragraphs that restate an earlier point. Keep the strongest "
        "statement, in the place where it does the most work, and delete the rest. Cut a closing "
        "recap in a short text; in a long one, end on a consequence or next step instead. Before "
        "merging two similar sentences, check they really say the same thing: \"must\" and \"must "
        "not\", or 3 and 5, are different claims."
    ),
    "formulaic_rhetoric": (
        "State the point directly. \"It's not X, it's Y\" becomes a plain statement of Y, unless "
        "someone actually believes X. A question answered in the next sentence becomes the answer. "
        "A teaser (\"Here's the thing:\") is deleted and the insight leads. A closing one-liner "
        "(\"And that changes everything.\") is cut or replaced by the concrete consequence. A "
        "trailing \"-ing\" clause that tells the reader what something means (\", highlighting "
        "the importance of…\") is cut at the comma. Keep a three-item list only when there are "
        "three real items."
    ),
    "structure_rhythm": (
        "Merge runs of very short sentences or one-line paragraphs where the ideas belong "
        "together; keep a short sentence for real emphasis. Vary sentence openings and lengths "
        "where they march in lockstep, by combining or splitting sentences, not by inserting "
        "filler. Replace most em dashes with commas, colons, parentheses or full stops. Remove "
        "bold that isn't the one thing a skimmer must see, headings over two-line sections, and "
        "emoji bullets. Turn short bullets that form an argument back into a paragraph."
    ),
    "generic_vocabulary": (
        "Delete throat-clearing openers (\"In today's fast-paced world\") and start at the first "
        "real claim. Replace clusters of ornate or fashionable words (delve, tapestry, pivotal, "
        "seamless; load-bearing, quietly, verdict) with the plain word or with nothing. Replace a "
        "stack of buzz adjectives with the property they gesture at, if the text states it; "
        "otherwise cut them. Say the literal thing instead of a stock metaphor. Cut stock "
        "transitions and let the logic carry the connection."
    ),
    "performative_tone": (
        "Delete praise of the question or reader, announcements of honesty (\"To be honest\"), "
        "chatty asides (\"Let's dive in\", \"Don't worry\") and hype words. End on the concrete "
        "takeaway, not a maxim. Remove stacked hedges and non-answers (\"there's no "
        "one-size-fits-all\"): commit to the conclusion the text supports and name the condition "
        "under which it changes."
    ),
}

_EXAMPLE = """\
## Worked example

Before (general profile):

```
Great question! In today's fast-paced world, caching isn't just a nice-to-have — it's a
game-changer. It's worth noting that our Redis layer cut p95 latency from 180 ms to 40 ms,
highlighting the importance of a robust architecture. Experts say caching is essential.
I hope this helps!
```

After:

```
Our Redis layer cut p95 latency from 180 ms to 40 ms. [TODO: name the source for "caching is
essential", or cut the sentence.]
```

Change log:

- T01, T06: deleted "Great question!" and "I hope this helps!" (no content).
- L03, R01, C05, L06: deleted the opener and the "isn't just X, it's Y" contrast; the latency
  figure makes the point better than "game-changer".
- D04, L05: deleted the lead-in "It's worth noting that".
- R07: cut the trailing "highlighting the importance of…" clause.
- C08: "Experts say" names no expert; flagged for the author instead of inventing a source.
- Kept: "Redis", "p95", "180 ms", "40 ms", unchanged.
"""

_OUTPUT = """\
## What to return

1. The edited text, with formatting preserved.
2. A short change log: one line per edit or group of edits, with the rule id(s) and what you did.
3. Questions for the author: every [TODO] marker, and every claim you cut because it needed
   support the text didn't have.

If the text has few or no findings, say so and return it unchanged. Clean writing should not be
edited for the sake of it.

## If you can run the scanner

    pip install ai-isms                       # or: pip install -e . in a checkout
    ai-isms FILE -p PROFILE --json -q         # findings with exact character spans
    ai-isms FILE -p PROFILE --suggest         # the verified mechanical edits (pass 2) as a diff

In JSON output, act on findings with weight > 0 (weight 0 means dismissed or unverified), highest
severity × confidence first. Each finding has a rule id, spans, an excerpt and a suggestion.
"""


def _catalog() -> str:
    out = ["## Rule catalog", "",
           "Each rule: what to look for, then how to fix it. Severity is 1 (minor) to 5 (serious).", ""]
    for dim, meta in DIMENSIONS.items():
        out.append(f"### {meta['label']}")
        out.append("")
        out.append(meta["blurb"] + ".")
        out.append("")
        for r in sorted((r for r in RULES.values() if r.category == dim), key=lambda r: r.id):
            judged = " (needs judgement; no reliable pattern)" if r.llm_only else ""
            out.append(f"- {r.id} {r.name}, severity {r.severity}{judged}")
            out.append(f"  Look for: {r.description}")
            if r.suggestion:
                out.append(f"  Fix: {r.suggestion}")
        out.append("")
    return "\n".join(out)


def _mechanical() -> str:
    width = max(len(k) for k in SAFE_REWRITES)
    rows = [f"    {k.ljust(width)}  ->  {v}" for k, v in sorted(SAFE_REWRITES.items())]
    lead = ", ".join(f'"{p}"' for p in LEAD_INS)
    empty = "\n".join(f"    {p}" for p in EMPTY_SENTENCES)
    return "\n".join([
        "## Mechanical edits in full", "",
        "Wordy phrase -> short form (safe in any context):", "", *rows, "",
        "Not on the list, because the short form can change meaning: \"whether or not\" (can mean "
        "\"regardless\"), \"with regard to\", \"in terms of\". Rephrase those by hand if at all.", "",
        f"Sentence-initial lead-ins to delete (with a following \"that\" or comma): {lead}.", "",
        "Sentences to delete when they are the whole sentence (parentheses are alternatives, "
        "? marks an optional part):", "", empty, "",
    ])


def _profiles(profile: str | None) -> str:
    out = ["## Profiles", "",
           _wrap("A profile says how much each rule matters in a genre. \"Counts less\" means treat it "
                 "as a lighter suggestion there; \"off\" means it is normal for the genre."), ""]
    names = [profile] if profile else list(PROFILES)
    for name in names:
        p = PROFILES[name]
        out.append(f"- {name}: {p['description']}")
        scale = p.get("scale", {})
        less = sorted(r for r, v in scale.items() if 0 < v < 1)
        off = sorted(r for r, v in scale.items() if v == 0)
        more = sorted(r for r, v in scale.items() if v > 1)
        parts = []
        if off:
            parts.append("off: " + ", ".join(off))
        if less:
            parts.append("counts less: " + ", ".join(less))
        if more:
            parts.append("counts more: " + ", ".join(more))
        if parts:
            out.append("  " + "; ".join(parts))
    out.append("")
    return "\n".join(out)


def llm_guide(profile: str | None = None) -> str:
    """The full guide as Markdown-formatted plain text. `profile` narrows the profile notes."""
    if profile is not None and profile not in PROFILES:
        raise ValueError(f"unknown profile {profile!r}; choose from {', '.join(PROFILES)}")
    advice = "\n\n".join(
        f"#### {DIMENSIONS[d]['label']} ({', '.join(sorted(r.id for r in RULES.values() if r.category == d))})\n\n"
        + _wrap(text)
        for d, text in _DIMENSION_ADVICE.items()
    )
    parts = [
        _INTRO.format(version=__version__, repo=REPO),
        _PROCEDURE.format(intensifiers=", ".join(f'"{w}"' for w in DELETABLE_INTENSIFIERS),
                          dimension_advice=advice),
        _profiles(profile),
        _catalog(),
        _mechanical(),
        _EXAMPLE,
        _OUTPUT,
    ]
    return "\n".join(p.rstrip() + "\n" for p in parts)


def _wrap(text: str, width: int = 96) -> str:
    import textwrap

    return textwrap.fill(text, width=width, break_on_hyphens=False)


def build_site(outdir: str | Path) -> list[Path]:
    """Write a static site for GitHub Pages: /llm.txt (text/plain), /llm/ (the same text in a
    <pre>, since Pages can't serve an extensionless path as plain text) and an index."""
    out = Path(outdir)
    (out / "llm").mkdir(parents=True, exist_ok=True)
    text = llm_guide()
    page = (
        "<!doctype html><meta charset=utf-8><title>ai-isms de-slop guide</title>"
        '<meta name=viewport content="width=device-width,initial-scale=1">'
        '<link rel=alternate type=text/plain href="../llm.txt">'
        "<style>body{margin:2rem auto;max-width:52rem;padding:0 1rem}"
        "pre{white-space:pre-wrap;font:14px/1.5 ui-monospace,Menlo,monospace}</style>"
        f"<pre>{html.escape(text)}</pre>"
    )
    index = (
        "<!doctype html><meta charset=utf-8><title>ai-isms</title>"
        "<style>body{font:16px/1.5 system-ui,sans-serif;margin:2rem auto;max-width:40rem;padding:0 1rem}</style>"
        f"<h1>ai-isms {html.escape(__version__)}</h1>"
        "<p>A linter for formulaic LLM writing patterns.</p><ul>"
        '<li><a href="llm.txt">llm.txt</a>: how an LLM should de-slop a text by hand (plain text)</li>'
        '<li><a href="llm/">llm/</a>: the same guide as a web page</li>'
        f'<li><a href="{REPO}">Source and documentation</a></li></ul>'
    )
    files = {out / "llm.txt": text, out / "llm" / "index.html": page, out / "index.html": index,
             out / ".nojekyll": ""}
    for path, body in files.items():
        path.write_text(body, encoding="utf-8")
    return list(files)


if __name__ == "__main__":  # pragma: no cover
    if len(sys.argv) != 2:
        sys.exit("usage: python -m ai_isms.guide OUTDIR")
    for p in build_site(sys.argv[1]):
        print(p)
