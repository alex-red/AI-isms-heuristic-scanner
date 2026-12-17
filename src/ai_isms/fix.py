"""Conservative, verified de-slop edits.

The scanner points at problems; this module proposes the edits that are safe to make without
understanding the text: shorter forms of wordy phrases, deleting throat-clearing lead-ins,
unsolicited praise, sign-off pleasantries, and empty intensifiers when they are habitual.

Each candidate edit is verified on its own before it is offered:

* it must not touch code, URLs or other masked regions;
* it must keep every number, URL, code span and negation ("not", "never", "n't") it covers,
  so an edit can never change a figure or flip a claim;
* re-scanning must not raise the count of the rule it targets, and no new finding may sit on the
  words the edit wrote. A deletion writes nothing, so it can't introduce wording; if removing
  filler exposes a problem it was hiding (three empty sentences now adjacent), the edit is kept
  and the exposure is reported.

Everything that needs judgement (contrasts, vague claims, missing specifics) is left to the
writer. Rewriting those automatically means inventing facts or changing meaning, which is what
whole-text "humanizer" rewrites are measured to do. The scanner's findings already say what to fix.
"""

from __future__ import annotations

import difflib
import re
from collections import Counter
from dataclasses import asdict, dataclass
from typing import Any

from .engine import analyze
from .lexicon import _phrase_to_regex
from .models import Report

# Wordy phrase -> replacement that keeps the meaning in any context we match.
# Not included: "whether or not" ("whether or not it rains" means "regardless"), "with regard to",
# "in terms of" and other entries in lexicon.WORDY whose fix is "(rephrase)".
SAFE_REWRITES = {
    "in order to": "to",
    "due to the fact that": "because",
    "owing to the fact that": "because",
    "in light of the fact that": "because",
    "despite the fact that": "although",
    "in spite of the fact that": "although",
    "at this point in time": "now",
    "at the present time": "now",
    "in the event that": "if",
    "a large number of": "many",
    "a significant number of": "many",
    "the vast majority of": "most",
    "has the ability to": "can",
    "have the ability to": "can",
    "each and every": "every",
    "first and foremost": "first",
    "absolutely essential": "essential",
    "end result": "result",
    "past history": "history",
    "future plans": "plans",
    "on a daily basis": "daily",
    "on a regular basis": "regularly",
    "in today's day and age": "today",
    "take into consideration": "consider",
    "come to the conclusion": "conclude",
    "a wide variety of": "many",
    "in close proximity to": "near",
    "prior to": "before",
    "subsequent to": "after",
    "the reason why is because": "because",
}

# Sentence-initial lead-ins that can be deleted outright (the rest of the sentence stands alone).
# Phrase syntax as in lexicon.py: ' matches both apostrophes, (a|b) alternates, ? makes optional.
LEAD_INS = (
    "it's worth noting", "it is worth noting", "it's worth mentioning", "it is worth mentioning",
    "it's important to note", "it is important to note", "it's important to remember",
    "it is important to remember", "it should be noted", "it goes without saying", "needless to say",
    "it bears mentioning",
)
# Whole sentences that carry no content: praise for the question, sign-off pleasantries.
EMPTY_SENTENCES = (
    "(what a |what an |that's a |that's an |that is a |that is an )?(great|excellent|fantastic|good|brilliant) (question|point)",
    "you're absolutely right", "you are absolutely right", "absolutely", "certainly", "of course",
    "i hope this helps", "hope this helps", "happy coding", "happy learning",
    "let's (dive|jump) (right )?in(to it)?", "let's get started",
    "let me know if you have any (other |more |further )?questions",
    "feel free to (ask|reach out)( if you have any (other |more )?questions)?",
)
# Intensifiers deleted when a text uses them habitually (L04). "Really", "very" and "simply" can
# change meaning, so they are not on the list.
DELETABLE_INTENSIFIERS = ("truly", "incredibly", "undeniably", "unquestionably")

_LEAD_INS = re.compile(
    "(?:" + "|".join(_phrase_to_regex(p) for p in LEAD_INS) + r")(?:\s+that)?\s*,?\s+", re.I)
_EMPTY_SENTENCE = re.compile(
    "^(?:" + "|".join(_phrase_to_regex(p) for p in EMPTY_SENTENCES) + r")[.!]*$", re.I)
_DELETABLE_INTENSIFIERS = re.compile(r"\b(" + "|".join(DELETABLE_INTENSIFIERS) + r")\s+", re.I)

_NEGATION = re.compile(r"\b(?:not|no|never|none|nor|cannot|without)\b|n['’]t\b", re.I)
_NUMBER = re.compile(r"\d+(?:[.,:/]\d+)*%?")
_URL = re.compile(r"https?://\S+|www\.\S+")
_CODE = re.compile(r"`[^`\n]+`")


@dataclass(frozen=True)
class Edit:
    start: int
    end: int
    original: str
    replacement: str
    rule_id: str
    rationale: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class FixResult:
    text: str  # the edited text
    applied: list[Edit]
    rejected: list[tuple[Edit, str]]  # (edit, reason)
    exposed: list[tuple[Edit, str]]  # (edit, rule ids that now fire because the edit removed filler)
    before: Report
    after: Report

    def diff(self, name: str = "text") -> str:
        return "".join(difflib.unified_diff(
            self.before.text.splitlines(keepends=True), self.text.splitlines(keepends=True),
            fromfile=f"a/{name}", tofile=f"b/{name}",
        ))


def _match_case(original: str, replacement: str) -> str:
    if original[:1].isupper() and replacement:
        return replacement[0].upper() + replacement[1:]
    return replacement


def _facts(s: str) -> Counter[str]:
    """What an edit must not add or remove."""
    c: Counter[str] = Counter()
    c.update("num:" + m for m in _NUMBER.findall(s))
    c.update("url:" + m for m in _URL.findall(s))
    c.update("code:" + m for m in _CODE.findall(s))
    c.update("neg:" + m.lower().replace("’", "'") for m in _NEGATION.findall(s))
    return c


def candidate_edits(report: Report) -> list[Edit]:
    """Propose edits for the findings that have a mechanical fix. Not yet verified."""
    text = report.text
    out: list[Edit] = []
    habitual_intensifiers = False
    for f in report.findings:
        if f.weight <= 0:
            continue
        if f.rule_id == "D04":
            sp = f.spans[0]
            phrase = re.sub(r"\s+", " ", text[sp.start:sp.end].lower().replace("’", "'"))
            rep = SAFE_REWRITES.get(phrase)
            if rep:
                out.append(Edit(sp.start, sp.end, text[sp.start:sp.end], _match_case(text[sp.start:sp.end], rep),
                                "D04", f"Shorter form of “{phrase}”."))
        elif f.rule_id == "L04":
            habitual_intensifiers = True

    for n in report.sentences:
        sent = text[n.start:n.end]
        bare = sent.strip().strip("*_ ")
        if _EMPTY_SENTENCE.match(bare):
            # Take the following whitespace too, so no gap is left behind; at the end of a line
            # take the preceding whitespace instead, so no trailing space is left.
            start, end = n.start, n.end
            while end < len(text) and text[end] in " \t":
                end += 1
            if end == len(text) or text[end] in "\r\n":
                end = n.end
                while start > 0 and text[start - 1] in " \t":
                    start -= 1
            out.append(Edit(start, end, text[start:end], "", "T01" if re.search(r"question|point|right", bare, re.I)
                            else "T06", "Sentence carries no content."))
            continue
        m = _LEAD_INS.match(sent)
        if m:
            rest = sent[m.end():m.end() + 1]
            out.append(Edit(n.start, n.start + m.end() + (1 if rest else 0), sent[:m.end() + (1 if rest else 0)],
                            rest.upper(), "L05", "Lead-in announces a point instead of making it."))
        if habitual_intensifiers:
            for im in _DELETABLE_INTENSIFIERS.finditer(sent):
                a, b = n.start + im.start(), n.start + im.end()
                if im.start() == 0:  # sentence-initial: keep the capital on the next word
                    nxt = text[b:b + 1]
                    out.append(Edit(a, b + 1, text[a:b + 1], nxt.upper(), "L04", "Empty intensifier."))
                else:
                    out.append(Edit(a, b, text[a:b], "", "L04", "Empty intensifier."))

    # One edit per region: keep the first (longest) edit at each position, drop overlaps.
    out.sort(key=lambda e: (e.start, -(e.end - e.start)))
    kept: list[Edit] = []
    for e in out:
        if kept and e.start < kept[-1].end:
            continue
        kept.append(e)
    return kept


def apply_edits(text: str, edits: list[Edit]) -> str:
    """Apply non-overlapping edits right to left. Each edit's `original` must still match."""
    for e in sorted(edits, key=lambda e: e.start, reverse=True):
        if text[e.start:e.end] != e.original:
            raise ValueError(f"edit at {e.start} no longer matches the text")
        text = text[:e.start] + e.replacement + text[e.end:]
    return text


def _rule_counts(report: Report) -> Counter[str]:
    return Counter(f.rule_id for f in report.findings if f.weight > 0)


def _verify(edit: Edit, current: str, masked: str, counts: Counter[str],
            **kw: Any) -> tuple[str | None, list[str], Any]:
    """Check one edit against the current text. Returns (reason or None, exposed rules, report after)."""
    if masked[edit.start:edit.end] != current[edit.start:edit.end]:
        return "touches code, a URL or markup", [], None
    if _facts(edit.original) != _facts(edit.replacement):
        return "would change a number, URL, code span or negation", [], None
    after = analyze(apply_edits(current, [edit]), **kw)
    new = _rule_counts(after)
    if new[edit.rule_id] > counts[edit.rule_id]:
        return f"would not reduce {edit.rule_id}", [], None
    added = sorted(r for r in new if new[r] > counts[r] and r != edit.rule_id)
    a, b = edit.start, edit.start + len(edit.replacement)  # the edit's own words in the new text
    caused = sorted({f.rule_id for f in after.findings if f.rule_id in added and f.weight > 0
                     and b > a and any(sp.start < b and a < sp.end for sp in f.spans)})
    if caused:
        return "would introduce " + ", ".join(caused), [], None
    return None, added, after


def deslop(text: str, *, profile: str = "general", **kw: Any) -> FixResult:
    """Scan `text`, propose mechanical edits, keep only the ones that verify, and apply them.

    Edits are verified one at a time from the end of the text backwards, each against the text
    with the later edits already made. Offsets before an edit don't move, so every check sees
    exactly the text the edit will land in.
    """
    from .text import parse

    before = analyze(text, profile=profile, **kw)
    current = before.text
    # Offsets are in `before.text`; with \r\n line endings the parser's masked text is shorter, so
    # fall back to the fact check alone for code and URLs.
    masked = parse(current).masked if "\r" not in current else current
    counts = _rule_counts(before)
    applied: list[Edit] = []
    rejected: list[tuple[Edit, str]] = []
    exposed: list[tuple[Edit, str]] = []
    for e in sorted(candidate_edits(before), key=lambda e: e.start, reverse=True):
        reason, uncovered, after = _verify(e, current, masked, counts, profile=profile, **kw)
        if reason:
            rejected.append((e, reason))
            continue
        if uncovered:
            exposed.append((e, ", ".join(uncovered)))
        applied.append(e)
        current = apply_edits(current, [e])
        masked = masked[:e.start] + e.replacement + masked[e.end:]
        counts = _rule_counts(after)
    applied.reverse()
    rejected.reverse()
    exposed.reverse()
    after = analyze(current, profile=profile, **kw)
    return FixResult(current, applied, rejected, exposed, before, after)
