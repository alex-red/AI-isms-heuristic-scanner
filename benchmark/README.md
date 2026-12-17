# Benchmark

A small, reproducible check of how the scanner scores human writing against AI-style writing. It is meant to catch regressions and to show which rules need tuning. It is not a calibration of the scoring weights: 45 samples is too few for that.

```bash
python benchmark/fetch.py                     # once: download the human baseline into benchmark/data/
python benchmark/run.py                       # table and summary
python benchmark/run.py --truncate 250        # cut every sample to ~250 words, so lengths match
python benchmark/run.py --json out.json       # save per-sample results
python benchmark/run.py --markdown benchmark/RESULTS.md   # readable table of every text, score and result
python benchmark/run.py --compare benchmark/baseline.json   # show score changes after a rule edit
python benchmark/run.py --ids ai-story-opening ai-cover-letter --llm   # add the semantic pass (see below)
```

Both scripts use only the standard library. `run.py` runs the local rules by default, so it needs no network or API key. Only `fetch.py` touches the network.

## Samples

| Label | Count | Source | License |
|---|---|---|---|
| `human` | 27 | Project Gutenberg (10 passages), Wikipedia (4), the Rust book (2), Stack Exchange answers (6), Reddit comments (5) | Public domain / CC BY-SA / MIT or Apache-2.0 / see below |
| `ai-typical` | 14 | Written by Claude to imitate unedited default output | CC0 |
| `ai-polished` | 4 | Written by Claude to avoid the usual tells | CC0 |

The AI-style set covers blog posts, essays, Reddit comments (advice, tech help, ELI5), a LinkedIn post, a product description, a chat answer, a cover letter, a docs intro and a story opening. Everything is listed in [`manifest.json`](manifest.json) with its genre, scan profile and license.

The Stack Exchange answers (cooking, workplace, travel, money, English) were posted before 2021 and are fetched from the Stack Exchange API. The Reddit comments (2006 to 2016) come from the [Webis-TLDR-17](https://huggingface.co/datasets/webis/tldr-17) corpus through the Hugging Face datasets server, because Reddit itself blocks scripted access. The corpus is CC BY 4.0, but the comments belong to their authors, so these are fetched for local evaluation only and never committed.

Downloaded text goes to `benchmark/data/`, which is gitignored, so nothing third-party is redistributed. Gutenberg and Rust book entries carry a pinned `sha256`; `fetch.py` warns if the source changes. Wikipedia entries are not pinned because articles drift.

## What this set is for

This is a **development and regression set**. The rules were written and tuned while looking at it, the AI-style samples come from one model told to imitate a style, and document-level separation is not the same as warnings being right. Use it to catch regressions (`--compare`), not to claim accuracy. Accuracy needs human span annotations, scored with [`evaluate_spans.py`](#scoring-against-human-annotations-evaluate_spanspy), on texts the rules were never tuned on.

## Baseline results (v0.1.0, local rules)

| Label | n | Median | Max | Scoring 12 or more |
|---|---|---|---|---|
| human | 27 | 1.4 | 11.5 | 0% |
| ai-typical | 14 | 19.5 | 36.9 | 79% |
| ai-polished | 4 | 0.0 | 2.9 | 0% |

AUC for human vs ai-typical is 0.91, and 0.92 when every sample is cut to about 250 words. `--truncate` now cuts inside a paragraph at a sentence boundary, so truncated human samples run 166–301 words; before, whole paragraphs were kept and one stayed at 903. Every text with its excerpt, score and result is in [`RESULTS.md`](RESULTS.md); the raw numbers are in [`baseline.json`](baseline.json). Regenerate `RESULTS.md` after intentional rule changes.

What stands out:

- **No human sample reaches Light.** The highest is a Stack Exchange workplace answer at 11.5: a real pre-2021 answer made of short reassuring paragraphs ("This is not something you should be scolded over... This is an amazing achievement"), which is the chatbot-validation shape the rules look for. It scored 15.1 before the hidden non-contribution penalty was removed from the score.
- **Human texts still get warnings.** 26 of 27 have at least one finding, about 4 per 1,000 words, while scoring Clean. Whether an editor would agree with them is the question this set can't answer.
- **Misses worth looking at.** `ai-story-opening` scores 0.0 even though it is stuffed with fiction clichés ("Little did she know", "ancient wisdom", "a promise of new beginnings"). `ai-product-description` (9.2) and `ai-cover-letter` (8.5) also stay Clean. The local rules have no fiction-cliché or cover-letter vocabulary. R01 now catches "more than just".
- **Polished AI text passes.** All four polished samples score under 3. That is by design: the scanner finds writing problems, not authorship, so specific, varied prose is not flagged. Treat this as a feature, and don't read a low score as evidence a human wrote the text.
- **Quiet human-side rules.** Most rules never fire on the human set. The ones that fire most (S07 repeated sentence starters, D04, R01, L05) fire under one match per 1,000 words.

## With the LLM pass

These numbers are from an earlier version of the scorer (before the non-contribution penalty was removed and unverified LLM quotes stopped counting), so the "+ LLM" column runs a little high against today's local column. Rerun with `--ids … --llm` to refresh them.

`--llm` runs the semantic pass through `claude -p` (Claude Code's headless mode, so no API key is needed), using Claude Haiku 5.5 at medium effort. It is slow and costs money, so it is off by default and takes `--ids` to pick samples. Results for eight samples are in [`baseline-llm.json`](baseline-llm.json):

| Sample | Label | Local | + LLM |
|---|---|---|---|
| ai-story-opening | ai-typical | 0.0 | 19.6 |
| ai-product-description | ai-typical | 6.9 | 27.9 |
| ai-cover-letter | ai-typical | 8.5 | 26.8 |
| ai-blog-remote-work | ai-typical | 38.9 | 45.8 |
| polished-blog-sourdough | ai-polished | 0.0 | 3.3 |
| pg-pride-and-prejudice | human | 3.1 | 1.5 |
| reddit-explainlikeimfive | human | 7.3 | 8.4 |
| se-workplace-124717 | human | 15.1 | 22.2 |

All eight calls cost $0.02 in total, about $0.0025 each.

- **It rescues the three local misses.** The story opening moves from Clean to Light, and the product description and cover letter to Noticeable. The model flags "nothing would ever be the same again", "a proven track record", "Crafted with premium, high-quality materials" and similar, and its summaries name the missing specifics.
- **It dismisses false positives on good prose.** Five of the local findings on Pride and Prejudice were dismissed as dialogue conventions, which lowers its score.
- **It does not clear the human Stack Exchange answer.** It raises it from 15.1 to 22.2, because it agrees the reassurance is repeated. That is a real risk for genre-specific human writing, so judge it against more human samples before trusting the LLM score.
- **It is a small sample.** Eight texts, one run each, and LLM output varies between runs.

## Caveats

- The rules were tuned on this set, and `mine.py` mines it, so it has no held-out part. Treat every number here as development data.
- The `ai-*` samples are one author's imitation of AI writing, not a random draw from deployed models. They are written to be recognizable, so the AUC is optimistic. The [pull request benchmark](#real-pull-requests-prspy) uses real model output for one genre.
- Half the human texts are pre-1930 prose. The Stack Exchange and Reddit samples add modern informal writing, but there are only 11 of them, from a handful of topics. Wikipedia and the Rust book are still edited today and may contain some LLM-assisted changes.
- The AI Reddit samples use `**Comment N**` headings and the human ones do not, which may nudge the formatting rules.
- AI samples are 145 to 275 words and human samples about 850, so use `--truncate` for any length-sensitive comparison.
- The LLM numbers cover eight samples only.

## Real pull requests (`prs.py`)

```bash
python benchmark/prs.py                       # downloads the pinned files on first use (about 20 MB)
python benchmark/prs.py --corpus ~/src/load-bearing   # or read a local checkout
python benchmark/prs.py --mine                # also rank words, Claude style vs 2025
python benchmark/prs.py --late 2026-09-07 -n 500 --json benchmark/results-prs.json
```

[load-bearing](https://github.com/louisabraham/load-bearing) (MIT) samples public GitHub pull request descriptions every day since January 2025 and clusters them by vocabulary. One cluster went from 0.6% of descriptions to over a quarter of them by late 2026, and its vocabulary is that of recent Claude models. `prs.py` reads a pinned commit of that corpus and its classifier, which `loadbearing.py` ports to the standard library. It then scans four groups with the `technical` profile:

| Group | Source | What it stands for |
|---|---|---|
| `early` | week of 2025-01-06 | Mostly human-written (the Claude cluster was 0.5% of it) |
| `late-all` | week of 2026-10-05, no selection | 2026 writing as a whole |
| `late-claude` | same week, classifier P > 0.99 | Recent Claude style |
| `late-other` | same week, P < 0.01 | Any other 2026 style |

Before scanning, the script drops bot accounts and tool-generated bodies (Snyk, Dependabot, Renovate), cuts lines that three or more authors posted (PR templates, banners), keeps descriptions with 80 or more words of prose as the scanner counts them (code, URLs, comments and tables masked), and caps each author at three such descriptions per group. Late descriptions with no classifier posterior join neither late subgroup. The descriptions are never committed: `benchmark/data/` is gitignored.

The labels are proxies. `late-claude` is chosen by vocabulary, so a vocabulary rule like L07 should also be judged on `early` vs `late-all`. `early` is not pure human text either: some January 2025 descriptions were already written by AI tools.

Results at load-bearing commit `c36bef99`, 300 descriptions per group:

| Group | Graded | Median | Score 12 or more | Em dashes per 10k words | L07 | S01 |
|---|---|---|---|---|---|---|
| early | 300 | 1.6 | 4% | 0.6 | 0% | 0% |
| late-all | 300 | 0.2 | 1% | 18.4 | 3% | 6% |
| late-claude | 300 | 0.0 | 0% | 27.9 | 7% | 9% |
| late-other | 300 | 1.1 | 0% | 23.3 | 0% | 8% |

Earlier runs graded only 199 of the 300 early descriptions (against 295 late-Claude), because eligibility counted raw words and grading counted prose words. Every group is now fully graded; em dashes are counted in prose only, to match the word count they are divided by.

- The overall score runs backwards here (AUC 0.34 for late-claude vs early). Checklists, changelogs and template headings in 2025 descriptions trip S07, D01, S05 and S02, and recent Claude descriptions have fewer of them. A PR-description profile would need to relax those rules before this benchmark can tune the score.
- L07 fires on 7% of `late-claude` descriptions, none of `late-other` and none of `early`. It now looks for a local cluster (3 distinct terms within ~200 words) instead of whole-document density, so long texts can't dilute it. Its words were taken from the same classifier that picks `late-claude`, so that figure is partly circular; `late-all` vs `early` (3% vs 0%) is the fairer test, and neither says how often an editor would agree with it.
- Em dashes separate the years, not the styles: every 2026 group uses them about equally. Lowering S01's threshold to 1–2 per 250 words raised its 2026 catch rate from 8% to 9.5%, and flagged two human samples in the main benchmark, so the threshold stays at 3.

The first runs also exposed masking bugs that affect any Markdown input, now fixed. HTML comments, image syntax and `[!NOTE]` markers counted as prose and exclamation marks, tables without outer pipes counted as paragraphs, and checklist boxes and version numbers counted as repeated sentence starters.

## Mining words (`mine.py`)

```bash
python benchmark/mine.py                              # words ai-typical samples use more than human ones
python benchmark/mine.py --ngram 2 --top 40           # two-word phrases
python benchmark/mine.py --method lift                # load-bearing's smoothed ratio instead
python benchmark/mine.py --lexicon                    # rate of every L01 and L07 term in each group
```

The default ranking is weighted log-odds with an informative Dirichlet prior (Monroe, Colaresi & Quinn 2008, "Fightin' Words"), the standard method for comparing word use between corpora. It reports a z-score that combines effect size with the amount of evidence, so a word seen twice can't top the list on noise; the formula is in the script. A term must appear in at least `--floor` distinct *inside* samples. Text is tokenized as the scanner sees it (code, URLs and markup masked), and phrases never cross a sentence or document boundary.

On this set the top terms are register and topic ("your", "it's", "technology"): the AI samples are second-person and about work and tech. That is the classic confound in this kind of mining, and the reason lexicon candidates should come from **matched** corpora (same task, facts and length on both sides) and be read in context before they go into `lexicon.py`. `--lexicon` is the false-positive check for existing lists: a term common in human text needs a reason to stay. `prs.py --mine` runs the lift ranking on PR descriptions.

## Scoring against human annotations (`evaluate_spans.py`)

```bash
python benchmark/evaluate_spans.py benchmark/annotations/*.jsonl
python benchmark/evaluate_spans.py ann.jsonl --annotator a1 --iou 0.3 --json eval.json
```

The evaluation a linter needs: per-rule precision (how many warnings match a span a person marked), per-category recall, false alerts per 1,000 words, the share of human-approved documents that get a substantive warning (overall, by genre and by writer group), and agreement between annotators (span F1, Cohen's κ and Gwet's AC1). Matching is one-to-one by character overlap (IoU ≥ 0.5 by default). The annotation format is documented at the top of the script; annotate without seeing the scanner's output, and use your own category names where no rule fits so that misses show up. No annotated set exists yet.

## Adding a sample

Add an entry to [`manifest.json`](manifest.json).

- **Human text:** give it a `source` (`gutenberg` with an `id`, `wikipedia` with a `title`, or `url`), a `start_at` phrase, and a word target. Then run `python benchmark/fetch.py --pin`.
- **AI-style text:** put a file under `benchmark/ai/`, point `file` at it, and set the label. Only add text you wrote or generated yourself and are willing to release under CC0.

Use only text published before about 2022 as human baseline, so it can't be unlabeled LLM output. Refresh the saved baseline with `python benchmark/run.py --json benchmark/baseline.json` when rule changes are intentional, and include the new file in the PR.
