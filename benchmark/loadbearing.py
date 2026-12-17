"""Read the load-bearing corpus and classifier (github.com/louisabraham/load-bearing, MIT).

load-bearing collects GitHub pull request descriptions daily since 2025-01-06 and clusters them
by vocabulary into ten "ways of writing". Component 0 of its published model is the one that
arrived: under 1% of descriptions in early 2025, about a quarter by late 2026, and written in the
vocabulary of recent Claude models. This module ports the parts the PR benchmark needs, in the
standard library:

- `tokens`: the project's tokenizer (links collapse to a domain token, HTML tags go whole,
  the em dash counts as a word).
- `Model`: `model.js` decoded, and the multinomial naive Bayes posterior that `detector.html`
  computes. `posterior(text)[0]` is the probability the text belongs to the arrived component.
- `is_bot` and `MIN_WORDS`: the corpus filters.

A posterior is a statement about vocabulary, not authorship. It says a text is written like that
cluster, never who wrote it.
"""

from __future__ import annotations

import json
import math
import re

# Pinned so the labels are reproducible; bump deliberately.
COMMIT = "c36bef995249e603df9d1932c95822e1084eb590"
RAW = f"https://raw.githubusercontent.com/louisabraham/load-bearing/{COMMIT}"

URL_RE = re.compile(r"https?://[^\s<>\"'`)\]}]+")
TAG_RE = re.compile(r"<[a-z/!][^<>]*>")
WORD_RE = re.compile(r"[a-z0-9_/-]*[a-z][a-z0-9_/-]*")
SNYK_ID_RE = re.compile(r"^snyk-.+-\d{4,}$")
EM_DASH = "—"
MIN_WORDS = 5  # distinct words a body needs to count as prose
BOT_SUFFIX = ("[bot]", "-bot")
BOT_LOGIN = ("copilot",)


def is_bot(login: str) -> bool:
    login = (login or "").lower()
    return login.endswith(BOT_SUFFIX) or login in BOT_LOGIN


def domain_token(url: str) -> str:
    host = url.split("//", 1)[-1].split("/", 1)[0].split("@")[-1].split(":")[0]
    labels = [x for x in host.split(".") if x and x != "www"]
    name = labels[-2] if len(labels) >= 2 else (labels[0] if labels else "link")
    return f"[{name}-url]"


def tokens(body: str) -> list[str]:
    """Every word appearance in `body`, exactly as load-bearing's `analyze.tokens` counts them."""
    body = body.lower()
    out = [domain_token(m.group(0)) for m in URL_RE.finditer(body)]
    out += [EM_DASH] * body.count(EM_DASH)
    rest = TAG_RE.sub(" ", URL_RE.sub(" ", body))
    for w in WORD_RE.findall(rest):
        w = w.strip("_/").rstrip("-")
        if w:
            out.append("[snyk-id]" if w.startswith("snyk-") and SNYK_ID_RE.match(w) else w)
    return out


def _un_front_coded(text: str) -> list[str]:
    """The vocabulary: each word is a capital (characters shared with the previous word) plus the rest."""
    out, prev, i = [], "", 0
    while i < len(text):
        j = i + 1
        while j < len(text) and not ("A" <= text[j] <= "Z"):
            j += 1
        prev = prev[: ord(text[i]) - 65] + text[i + 1 : j]
        out.append(prev)
        i = j
    return out


class Model:
    """`model.js` decoded: log W_c[v] = floor_c + E[c][v] for each of k components."""

    def __init__(self, source: str):
        m = json.loads(source[source.index("{") : source.rindex("}") + 1])
        self.k: int = m["k"]
        self.floor: list[float] = m["floor"]
        vocab = _un_front_coded(m["vocab"])
        assert len(vocab) == m["words"], "vocabulary did not decode to the advertised size"
        lo, split, hi = m["grid"]
        esc, alphabet = m["escape"], m["alphabet"]
        n_esc = len(alphabet) - 1 - esc
        code = {ch: i for i, ch in enumerate(alphabet)}
        step_lo = (split - lo) / (esc - 1)
        step_hi = (hi - split) / (n_esc * len(alphabet) - 1)
        text, i = m["weights"], 0
        self.E: dict[str, tuple[float, ...]] = {}
        for w in vocab:  # word-major: the k numbers of a word are adjacent
            row = []
            for _ in range(self.k):
                a = code[text[i]]
                i += 1
                if a > esc:
                    row.append(split + ((a - 1 - esc) * len(alphabet) + code[text[i]]) * step_hi)
                    i += 1
                else:
                    row.append(lo + (a - 1) * step_lo if a else 0.0)
            self.E[w] = tuple(row)
        assert i == len(text), "weights did not end where the vocabulary ran out"
        self.generated: str = m.get("generated", "")

    def known(self, toks: list[str]) -> list[str]:
        return [t for t in toks if t in self.E]

    def posterior(self, text: str) -> list[float] | None:
        """P(component | text) with no prior, as detector.html computes it. None if no word is known."""
        known = self.known(tokens(text))
        if not known:
            return None
        ll = [self.floor[c] * len(known) for c in range(self.k)]
        for t in known:
            e = self.E[t]
            for c in range(self.k):
                ll[c] += e[c]
        top = max(ll)
        ex = [math.exp(x - top) for x in ll]
        z = sum(ex)
        return [x / z for x in ex]
