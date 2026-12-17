# AI-isms Scanner

AI-isms Scanner is a linter for prose. It finds formulaic LLM writing patterns and plain low-quality writing (vague claims, repetition, filler, mechanical rhythm), points at the exact characters responsible, explains each finding, and writes an interactive HTML report.

```
$ ai-isms examples/formulaic.md --html
AI-isms · formulaic.md
53/100  Heavy  Pervasive formulaic writing
206 words · 27 sentences · profile general · local · 7 ms

  Semantic emptiness             █████████████████████░░░  88.8  16 findings est.
  Repetition & redundancy        █████░░░░░░░░░░░░░░░░░░░  20.3  4 findings est.
  Formulaic rhetoric             ████████████████░░░░░░░░  68.3  8 findings
  ...
  R01 ●●●○○ Artificial negation/contrast
      “AI isn't just changing how we work—it's”
      → State the substantive claim directly instead of contrasting it with a strawman.
```

Open [`examples/formulaic.ai-isms.html`](examples/formulaic.ai-isms.html) to see a report.

## What it is and isn't

The scanner is **not an AI detector**. It doesn't guess who wrote a text. It flags writing problems that readers associate with unedited LLM output, and it measures three things separately:

- **AI-style markers**: recognizable templates ("It's not X, it's Y", "The result?", "In today's rapidly evolving landscape").
- **Writing quality**: repetition, vagueness, inflation, sentences that add nothing.
- **Context**: genre profiles relax or tighten rules, because headings and bullets are normal in docs and fragments are normal in fiction.

Every warning has a rule id, a span, a severity (1–5), a confidence (0–1), an explanation and a suggested action. Confidence is a heuristic strength for *the match*, not a probability and not a statement about authorship; it will become an estimate of how often editors agree with the rule once there is annotated data to [calibrate it](#evaluating-it-properly). The overall score is there for comparing drafts; the findings are what you act on. See [How well it works](#how-well-it-works) for measured strengths and limits, and [docs/METHODOLOGY.md](docs/METHODOLOGY.md) for the research the design follows.

## Install

```bash
pip install ai-isms            # core: pure standard library, no dependencies
pip install 'ai-isms[llm]'     # adds the optional Claude semantic pass
```

From a checkout: `pip install -e '.[llm,dev]'`. The command is `ai-isms`; the Python package is `ai_isms`.

## Usage

```bash
ai-isms draft.md                      # terminal summary
ai-isms draft.md --html --open        # write draft.ai-isms.html and open it
cat reply.txt | ai-isms -p chat       # stdin, AI-assistant profile
ai-isms docs/*.md -p technical -q --html
ai-isms post.md --json report.json    # machine-readable output
ai-isms post.md --fail-above 45       # exit 2 in CI if the overall score exceeds 45
ai-isms draft.md --suggest            # print a diff of safe, verified edits (see De-slop edits)
ai-isms --list-rules
ai-isms --llm-guide -p chat           # the manual de-slop guide for an LLM (see below)
ai-isms serve --port 8000             # serve that guide at http://127.0.0.1:8000/llm
```

Options worth knowing:

| Flag | Purpose |
|---|---|
| `-p, --profile` | `general` (default), `chat`, `technical`, `academic`, `marketing`, `creative`, `casual` |
| `--disable S01,L04` / `--only R01,R02` | Turn rules off, or run a subset |
| `--set S01.per250=5` | Override a rule threshold (repeatable; checked against the rule catalog) |
| `--suggest` / `--apply` | Print / write safe mechanical edits ([De-slop edits](#de-slop-edits)) |
| `--llm-guide` | Print the [de-slop guide for LLMs](#a-de-slop-guide-for-llms-llm) |
| `--llm` | Add the semantic pass (see below) |
| `--model`, `--effort` | Model id (default `claude-haiku-5-5`) and effort (default `low`) |

### Python API

```python
from ai_isms import analyze
from ai_isms.report import to_html

report = analyze(text, profile="technical")
print(report.scores["overall"], report.scores["band"])
for f in report.findings:
    print(f.rule_id, f.severity, f.confidence, text[f.spans[0].start:f.spans[0].end])
open("report.html", "w").write(to_html(report))
```

## How it works

```
text ─► preprocess ─► deterministic rules ─► (optional) LLM pass ─► merge & dedupe ─► score ─► HTML / JSON / terminal
        sentences,     regex, phrase          contribution ratings,  overlapping
        paragraphs,    dictionaries,          semantic findings,     findings count
        Markdown,      statistics             review of local        once
        code masking                          findings
```

**Local first.** All 39 local rules run with the Python standard library in a few milliseconds per page: no model downloads, no network, reproducible output. Code blocks, inline code, URLs and Markdown that doesn't render as prose (HTML comments, images, link definitions, checklist boxes, real HTML tags but not `Box<T>`) are masked so they never trigger rules. Code and URLs count as concrete detail; invisible markup doesn't. Every offset maps back to the text you passed in, including Windows line endings.

**Semantic rules have local proxies.** "Says little despite its length" (C01) and "abstract filler" (C06) are approximated by comparing specificity signals (numbers, names, quotes, code, "for example") against abstract nouns (solutions, opportunities, growth). Redundancy (D01/D02) uses TF-IDF cosine and vocabulary novelty. These dimensions are marked `est.` in reports until the LLM pass confirms them.

**Semantic contribution.** Every sentence is rated 2 (substantive), 1 (supporting) or 0 (non-contributing). Locally this is estimated from vocabulary novelty, concrete detail and rhetorical-template coverage; with `--llm` the model rates each sentence. The report shows this as a strip across the top and as a "contribution lens" over the text. It is a reading aid, not part of the score: new vocabulary is weak evidence of new information ("must accept" and "must not accept" share every content word).

### Optional LLM pass

```bash
export ANTHROPIC_API_KEY=...        # or `ant auth login`
ai-isms essay.md --llm --html
```

With `--llm`, one structured-output request per ~120 sentences goes to Claude Haiku 5.5 (configurable). The model:

1. rates every sentence's contribution,
2. reports semantic findings (tautology, circular reasoning, generic advice, paraphrased repetition…), each with an exact quote. The quote must be found inside the sentences the model cites; if it isn't, the finding is shown as unverified and not scored,
3. reviews the local findings and confirms or dismisses each one. Dismissed findings stay visible (struck through) but stop counting toward the score.

The model only sees the rules you enabled (`--only`, `--disable` and the profile apply to it too). If any chunk of a long document fails, the report says how much was covered and keeps the semantic dimensions marked `est.`.

A 1,000-word document costs about $0.001 on Haiku 5.5 at low effort; the report shows token usage and cost. To use your Claude Code login instead of an API key, add `--llm-backend claude`, which runs `claude -p` (about $0.0025 per call with the extra Claude Code overhead). If the call fails, the local results are still produced and the error appears in the report.

## Rules

40 rules in six dimensions. Severity is the default; repetition raises it, and profiles scale how many points a finding costs in that genre.

**Semantic emptiness** (weight 30%)

| ID | Rule | Detector | Sev |
|---|---|---|---|
| C01 | Says little despite its length | semantic-local | 4 |
| C02 | Tautology | semantic-local | 4 |
| C03 | Unsupported sweeping claim | semantic-local | 4 |
| C04 | Vague referents and actors | lexical | 2 |
| C05 | Manufactured significance | pattern | 3 |
| C06 | Abstract filler instead of specifics | semantic-local | 4 |
| C07 | Generic recommendation | semantic-local | 3 |
| C08 | Vague attribution ("experts say", "studies show") | pattern | 3 |

**Repetition & redundancy** (weight 20%)

| ID | Rule | Detector | Sev |
|---|---|---|---|
| D01 | Near-duplicate sentence | lexical | 4 |
| D02 | Paragraph adds little new information | lexical | 4 |
| D03 | Unnecessary recap | lexical | 3 |
| D04 | Verbose restatement | lexical | 1 |
| D05 | Circular reasoning | LLM only | 4 |

**Formulaic rhetoric** (weight 15%)

| ID | Rule | Detector | Sev |
|---|---|---|---|
| R01 | Artificial negation/contrast | pattern | 3 |
| R02 | Rhetorical question immediately answered | pattern | 3 |
| R03 | Forced triplets / rule-of-three | pattern | 2 |
| R04 | Manufactured revelation | pattern | 3 |
| R05 | Dramatic one-line conclusion | pattern | 3 |
| R06 | Repeated binary framing | pattern | 3 |
| R07 | Participial significance tack-on (", highlighting the importance of…") | pattern | 3 |

**Mechanical structure & rhythm** (weight 15%)

| ID | Rule | Detector | Sev |
|---|---|---|---|
| S01 | Excessive em-dash usage | statistical | 1 |
| S02 | Staccato rhythm | statistical | 3 |
| S03 | Uniform sentence length | statistical | 3 |
| S04 | Identical paragraph architecture | statistical | 4 |
| S05 | Unnecessary bolding, headings or emoji | statistical | 2 |
| S06 | Excessive listification | statistical | 2 |
| S07 | Repeated sentence starters | statistical | 1 |

**Generic vocabulary & clichés** (weight 10%)

| ID | Rule | Detector | Sev |
|---|---|---|---|
| L01 | AI-associated vocabulary cluster | lexical | 2 |
| L02 | Corporate buzzword stacking | lexical | 3 |
| L03 | Generic scene-setting introduction | pattern | 3 |
| L04 | Empty intensifiers | lexical | 1 |
| L05 | Stock transitional phrase | pattern | 1 |
| L06 | Decorative / cliché metaphor | pattern | 2 |
| L07 | Terse-judgement vocabulary cluster | lexical | 2 |

**Performative tone** (weight 10%)

| ID | Rule | Detector | Sev |
|---|---|---|---|
| T01 | Unsolicited validation | pattern | 3 |
| T02 | False profundity | pattern | 3 |
| T03 | Artificial emotional intensity | lexical | 3 |
| T04 | Performative honesty | pattern | 2 |
| T05 | Excessive hedging or false balance | pattern | 3 |
| T06 | Inappropriate conversational familiarity | pattern | 2 |

The vocabulary rules never flag a single word: "robust" or "delve" only count as part of a cluster (L01) or a stack (L02), and inflections count once ("delve, delves, delving" is one term). L01 covers the ornate register of 2023–24 chatbots. L07 covers the terser register that spread in 2025–26 ("load-bearing", "quietly", "refuses", "verdict"), with words and weights taken from [load-bearing](https://github.com/louisabraham/load-bearing), a vocabulary analysis of about 500,000 GitHub pull request descriptions; it looks for a local cluster (3 distinct terms within ~200 words), so a long document can't dilute it away, and it counts for less in academic and creative writing, where several of its words are ordinary. Other rules do match single phrases ("groundbreaking", "experts say") where the phrase itself is the problem. Most pattern rules escalate when a construction repeats, because repetition is what makes it conspicuous.

R07 and C08 come from patterns Wikipedia editors list in [Signs of AI writing](https://en.wikipedia.org/wiki/Wikipedia:Signs_of_AI_writing); R07 is also backed by corpus evidence that instruction-tuned models use present participial clauses several times as often as people (Reinhart et al., PNAS 2025). Neither fires on any text in the current benchmark, so their precision is not measured yet.

## Scoring

For each finding, `points = severity_points × confidence × dedup_weight × profile_scale`, divided by document length in hundreds of words. Document-scope findings already describe a rate (dashes per 250 words, hedges per sentence), so they are not divided again. Each dimension saturates as `100 × (1 − e^(−points/8))`; the overall score is the weighted sum of dimensions. A finding whose spans are mostly covered by stronger findings from other rules counts at 35%, so one phrase doesn't collect three full penalties; document-level summaries (R06 over the R01 contrasts it counts) are the ones discounted.

Every point traces to a finding you can see. The share of non-contributing sentences is reported but not scored, and `--only` / `--disable` remove a rule's points entirely.

| Score | Band |
|---|---|
| < 12 | Clean |
| 12–25 | Light |
| 25–45 | Noticeable |
| 45–65 | Heavy |
| ≥ 65 | Saturated |

Texts under 80 words get findings but no grade. **The weights, thresholds and bands are starting points, not calibrated values.** A recent multi-model study found that composite slop scores change rank order under small reweightings (SlopBench, 2026), so read the dimensions, not just the total. Calibrating against human ratings is the main open task ([Evaluating it properly](#evaluating-it-properly)).

## How well it works

Measured on the [benchmark](benchmark/README.md): 27 human texts, 14 typical AI-style samples and 4 polished ones. [`benchmark/RESULTS.md`](benchmark/RESULTS.md) lists every text with its score and result. **This is development data, not a test set**: the AI-style samples were written for the benchmark by one model, the rules were tuned while looking at it, and it measures whether scores separate two piles of text, not whether individual warnings are right. Treat it as a regression check.

| Text | Local rules | With `--llm` (8 samples, earlier version) |
|---|---|---|
| Human (27) | median 1.4; all 27 score Clean | Mostly unchanged; one padded answer rose from 15.1 to 22.2 |
| Typical AI-style (14) | median 19.5; 79% score 12 or more | Three local misses rose from under 9 to 20 to 28 |
| Polished AI-style (4) | all under 3 | 3.3 on the one tested |

Human-vs-typical AUC is 0.91, and 0.92 with every sample cut to about 250 words (`--truncate 250`, which now really matches lengths). 26 of 27 human texts still get at least one warning, about 4 per 1,000 words; whether editors would agree with them is exactly what the benchmark can't tell.

What this means in practice:

- **Few false alarms on ordinary writing.** Fiction, essays, academic prose, documentation, forum posts and Q&A answers rarely trigger the local rules.
- **Recall depends on vocabulary.** The local rules know blog, essay and chatbot habits well. They have no phrases for fiction clichés ("Little did she know") or cover-letter filler ("proven track record"). Those samples scored under 10 locally.
- **The LLM pass fixes most of those gaps** for about $0.0025 a call, and dismisses false positives on classic prose. It also judges padding and repeated reassurance, so it can raise the score of a human answer that has them.
- **Polished AI text passes, by design.** The tool flags writing problems, not authorship. Specific, varied prose scores low whoever wrote it, and a low score is not evidence that a human did.
- **Scores run low.** The highest local-only score in the benchmark is 36.9, because the overall score is a weighted sum of six dimensions. The Heavy band (45 and up) was only reached with the LLM pass, so the top bands are unvalidated.

### Real pull requests

A second benchmark, `benchmark/prs.py`, scans real GitHub pull request descriptions: 300 from a week of January 2025, when under 1% were written in the recent Claude style, and 300 from a week of October 2026 that [load-bearing](https://github.com/louisabraham/load-bearing)'s classifier puts in that style. The labels are proxies (vocabulary in one case, date in the other): most of the late group is probably model-written, but nothing verifies it. All 300 in each group are long enough to grade; eligibility is now decided by the scanner's own prose word count, which earlier let a third of the 2025 group through only to drop it as ungradeable.

| Group | Median | Score 12 or more | Em dashes per 10,000 words | L07 fires |
|---|---|---|---|---|
| January 2025 | 1.6 | 4% | 0.6 | 0% |
| October 2026, Claude style | 0.0 | 0% | 28 | 7% |
| October 2026, other styles | 1.1 | 0% | 23 | 0% |

- **The overall score does not separate them, and runs the wrong way.** The 2025 descriptions score higher, mostly through repeated sentence starters (S07), near-duplicate sentences (D01), headings (S05) and one-line paragraphs (S02). Those come from checklists, changelogs and PR templates, which recent Claude descriptions use less. The rules were written for chat and blog prose, and on PR descriptions they don't separate the two.
- **What does separate them is vocabulary and the em dash.** L07 fires on 7% of Claude-style descriptions and on none from 2025. It is partly circular here, because the Claude-style group was selected by the same vocabulary; the 2025-vs-all-2026 comparison (3% vs 0%) is the fairer one. Em dashes went from almost none to 23–28 per 10,000 words in every 2026 group, but most descriptions are too short to reach S01's threshold. Lowering the threshold added false positives on the human benchmark without catching many more PRs. Wikipedia's editors now treat the em dash as a historical sign only, and rates vary more than tenfold between model vendors, so S01 stays at severity 1.

Not yet measured: "humanized" rewrites, non-English text, writing by non-native English speakers, and any human-rated ground truth.

### Evaluating it properly

A style linter should be judged warning by warning. [`benchmark/evaluate_spans.py`](benchmark/evaluate_spans.py) scores the scanner against human span annotations (JSON Lines; the format is in the script) and reports per-rule precision, per-category recall, false alerts per 1,000 words, the share of human-approved documents that get a substantive warning (sliced by genre and writer group, e.g. non-native writers), and inter-annotator agreement (span F1, Cohen's κ and Gwet's AC1, which stays stable when most documents are clean). There is no annotated set yet; building one is the top item on the [roadmap](#roadmap). Published slop annotation reaches pairwise span precision of about 0.65–0.80 between trained annotators (Shaib et al. 2025), which is a realistic ceiling.

## De-slop edits

`--suggest` prints a unified diff of the edits that are safe to make mechanically; `--apply` writes them back to the file:

```
$ ai-isms examples/chatbot-reply.md -p chat --suggest
chatbot-reply.md: 4 edit(s); score 41.3 → 38.3
--- a/chatbot-reply.md
+++ b/chatbot-reply.md
@@ -1,4 +1,4 @@
-Great question! Choosing the right database is a crucial decision that can significantly impact your project's success. Let's dive in!
+Choosing the right database is a crucial decision that can significantly impact your project's success.
@@ -18,4 +18,4 @@
-I hope this helps! Let me know if you have any other questions. 😊
+😊
```

The score barely moves, and that is expected: the remaining problems ("crucial decision", "no one-size-fits-all answer", the contrast at the end) need a writer.

It covers wordy phrases with a context-free shorter form ("in order to" → "to", but not "whether or not"), throat-clearing lead-ins at the start of a sentence, sentences that are only praise or a sign-off, and empty intensifiers (truly, incredibly…) when the text uses them habitually. Every edit is verified before it is offered: it may not touch code, URLs or markup, may not add or remove a number, URL, code span or negation, and re-scanning must not show a new finding on the words it wrote. A deletion that exposes a problem the filler was hiding is kept and reported.

Everything else (contrasts, vague claims, missing specifics) is left to you, on purpose. Asking a model to rewrite a whole text "without AI-isms" changes meaning even under grammar-only instructions, and commercial humanizers altered numbers, names or quotes in 35–65% of documents that had them (see [METHODOLOGY](docs/METHODOLOGY.md#de-slopping)). A targeted LLM rewrite with the same checks is on the roadmap.

### A de-slop guide for LLMs (`/llm`)

When the editing is done by a model rather than by this tool, give it the guide at `/llm`: plain text that tells an LLM how to de-slop a text by hand. It covers ground rules (preserve every number, name, negation and modal; never invent specifics; don't swap synonyms), a three-pass procedure (mechanical edits, then judgement edits by dimension), the full rule catalog with fixes, profile notes, a worked example and a verification checklist. The catalog, the safe rewrites and the profile notes are generated from the code, so the guide matches what the scanner flags.

```bash
ai-isms --llm-guide                    # print it (add -p PROFILE to keep one profile's notes)
ai-isms serve                          # GET http://127.0.0.1:8000/llm, text/plain; ?profile=chat also works
curl -s https://alex-red.github.io/AI-isms-heuristic-scanner/llm.txt   # published copy
```

`ai-isms serve` is a read-only standard-library server (`--host`, `--port`; routes `/llm`, `/llm.txt`, `/healthz`). The published copy is built by `.github/workflows/pages.yml` on every push to `main` that touches the package. GitHub Pages can't serve an extensionless path as plain text, so it serves `/llm.txt` as text and `/llm/` as the same guide in a web page.

## The HTML report

One self-contained file (data inlined; fonts load from Google Fonts when online and fall back to system serif offline):

- the text with each finding underlined in its dimension's colour; underline weight tracks severity, and stacked findings show a second line
- hover for the rule, click to open the note; click again to cycle through stacked findings
- a notes column with filters by dimension, severity, detector (local / LLM) and free text, sorted by position, impact or rule
- a sentence-by-sentence contribution strip, and a lens that tints the text by contribution
- metrics: sentence-rhythm chart, length variation, specificity, AI-vocabulary density, lexical diversity, reading ease
- the full rule catalog with match counts
- light/dark themes, JSON export, print stylesheet, keyboard navigation (`j`/`k`, `/`, `L`, `Esc`)

## Development

### Run it locally

You need Python 3.10 or newer. The core has no dependencies, so a virtual environment is the only setup.

```bash
git clone https://github.com/alex-red/AI-isms-heuristic-scanner.git
cd AI-isms-heuristic-scanner
python -m venv .venv
source .venv/bin/activate          # fish: source .venv/bin/activate.fish
pip install -e '.[llm,dev]'        # editable install: source changes apply immediately
```

Drop `llm` from the extras if you only need the local rules. Then try it on the bundled samples:

```bash
ai-isms examples/formulaic.md                  # terminal summary
ai-isms examples/formulaic.md --html --open    # write and open the HTML report
ai-isms examples/specific.md -p technical      # a well-grounded sample, should score low
ai-isms --list-rules
```

To run without installing anything, point Python at `src/`:

```bash
PYTHONPATH=src python -m ai_isms examples/formulaic.md
```

To try your own text, pipe it in or pass a file:

```bash
pbpaste | ai-isms -p chat                      # macOS clipboard
ai-isms ~/notes/draft.md --json -              # JSON to stdout
```

To try the LLM pass, set `ANTHROPIC_API_KEY` and add `--llm`. It calls the real API and costs a fraction of a cent per page. The tests never touch the network.

Pointing an LLM agent at a checkout? Give it [LLM-README.md](LLM-README.md), which covers setup, scanning, reading the JSON and reporting results.

### Tests

```bash
pytest                      # whole suite
pytest tests/test_rules.py  # one file
pytest -k R01 -x            # filter by name, stop at first failure
```

`tests/test_llm.py` uses a fake client and is skipped if `anthropic` isn't installed; `tests/test_llm_cli.py` covers the LLM pass through a fake `claude -p` and always runs.

CI runs the suite on Python 3.10, 3.12 and 3.14, then scans this README with the linter itself:

```bash
ai-isms README.md -p technical --fail-above 25
```

Run that command after editing the README. If the score goes over 25, CI fails.

### Benchmark

[`benchmark/`](benchmark/README.md) scans 27 human texts (Gutenberg, Wikipedia, the Rust book, pre-2021 Stack Exchange answers and Reddit comments) and 18 AI-style samples (blog posts, essays, Reddit comments and more), then reports score separation and which rules fire on human writing:

```bash
python benchmark/fetch.py     # once: download the human texts
python benchmark/run.py       # table and summary
```

On the current set, human texts have a median score of 1.4 and AI-style texts 19.5, and no human sample reaches the Light band. Run it before and after a rule change with `--compare benchmark/baseline.json`. Add `--ids ... --llm` to include the semantic pass through `claude -p`, or `--markdown benchmark/RESULTS.md` to regenerate the per-text [results table](benchmark/RESULTS.md).

`python benchmark/prs.py` runs the [pull request benchmark](#real-pull-requests), downloading its pinned files on first use, `python benchmark/mine.py` ranks words and phrases that one group of samples uses more than another (weighted log-odds with an informative Dirichlet prior, the standard corpus-comparison method), and `python benchmark/evaluate_spans.py` scores the scanner against human span annotations.

### Project layout

| Path | Contents |
|---|---|
| `src/ai_isms/cli.py` | Argument parsing and the `ai-isms` entry point |
| `src/ai_isms/engine.py` | `analyze()`: runs rules, merges findings, scores |
| `src/ai_isms/text.py` | Sentence, paragraph and Markdown parsing; code masking |
| `src/ai_isms/rules/` | One module per dimension, rules registered with `@rule` |
| `src/ai_isms/lexicon.py` | Phrase and vocabulary lists |
| `src/ai_isms/profiles.py` | Genre profiles and their threshold overrides |
| `src/ai_isms/scoring.py` | Points, dimension saturation, bands |
| `src/ai_isms/llm.py` | Optional Claude semantic pass |
| `src/ai_isms/fix.py` | Verified mechanical de-slop edits (`--suggest`, `--apply`) |
| `src/ai_isms/guide.py`, `server.py` | The `/llm` de-slop guide, `ai-isms serve`, and the Pages build |
| `src/ai_isms/report/` | HTML (`template.html`), JSON and terminal output |
| `tests/` | pytest suite |
| `benchmark/` | Human vs AI-style sample set, PR benchmark, lexicon mining, span evaluation |
| `docs/` | [Methodology and research basis](docs/METHODOLOGY.md); external reviews |
| `examples/` | Sample inputs and their generated reports |

### Common tasks

- **Add or tune a rule:** see [CONTRIBUTING.md](CONTRIBUTING.md). Write the positive and negative test first, then check the effect on all three examples.
- **Tune a threshold without editing code:** `ai-isms draft.md --set S01.per250=5`.
- **Change the report UI:** edit `src/ai_isms/report/template.html`. Report data is inlined in the output, so regenerate with `--html` and reload the file.
- **Refresh the example reports:** rerun the CLI on each file in `examples/` with `--html`. The reports are committed, so include them in the diff.

## Roadmap

In priority order; [docs/METHODOLOGY.md](docs/METHODOLOGY.md#roadmap) has the reasoning and how each step is validated.

- **Annotated evaluation set**: 150–300 documents across genres, including non-native writers, marked by two or three editors who don't see the scanner's output. Score it with `benchmark/evaluate_spans.py`, then replace hand-set confidences with measured per-rule precision and drop or tighten rules that editors reject.
- **Real model output**: generations from several model families on matched prompts (same facts, audience and length as a human reference), including "make it sound human" rewrites, split by task into development and test sets. The current samples stay as a regression suite.
- **Empirical lexicons**: re-mine L01/L07 with `mine.py` against genre-matched pre-2022 human text, store each term's counts, corpus and date, and retire terms that have faded (as "delve" has since 2024).
- **Targeted LLM rewrites** for findings that need judgement, with the same verification as `--suggest` plus a meaning check, and the option to answer "needs author input" instead of inventing specifics.
- A PR profile, derived from annotated PR descriptions, so the structure rules stop penalising checklists and templates.
- Optional POS-template repetition (Shaib et al. 2024) and embedding-based paraphrase detection as local extras.
- Cross-document structure checks (every section built the same way).
- SARIF output and an editor/LSP integration.
- Languages other than English (the phrase lists are English-only today).

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Phrase lists live in [`src/ai_isms/lexicon.py`](src/ai_isms/lexicon.py), and false-positive reports with example text are especially welcome.

## License

MIT
