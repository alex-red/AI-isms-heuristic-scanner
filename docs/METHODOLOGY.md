# Methodology

How the scanner decides what to flag, what the research says about doing that well, and what is still unmeasured. Written December 2026 after an external review by two models (Gemini 4 Neon and GPT-6.3 Astra, full text in [`reviews/`](reviews/)) and a literature survey ([`reviews/literature-survey.md`](reviews/literature-survey.md)). Preprints are marked; several 2026 results have small samples and no peer review yet.

## What the tool measures

The scanner is a style linter, not an authorship detector. It points at spans that readers associate with unedited model output and at plain writing problems, and says why each one costs the reader something. Three findings from the research shape that stance:

- **"Slop" is several things, and people disagree about the overall label.** Shaib, Chakrabarty, Garcia-Olano and Wallace (["Measuring AI 'Slop' in Text"](https://arxiv.org/abs/2509.19163), 2025) derived a taxonomy from expert interviews: information utility (density, relevance), information quality (factuality, bias) and style quality (repetition, templatedness, coherence, fluency, verbosity, word complexity, tone). Trained annotators agreed on spans fairly well (pairwise span precision 0.65–0.80) but barely on a binary "is this slop" label (Cohen's κ −0.15 to 0.29). Hence: report dimensions and spans, treat the total as a summary.
- **Composite scores are fragile.** SlopBench ([arXiv 2609.33905](https://arxiv.org/abs/2609.33905), preprint, 18 models × 112 tasks) found no weighting of its four behaviours that kept the full model ranking stable across 500 reweightings, and reports the behaviours separately.
- **Probability-based signals are the wrong tool.** Perplexity detectors flagged 61% of TOEFL essays by non-native writers as AI-written (Liang et al. 2023, [arXiv 2304.02819](https://arxiv.org/abs/2304.02819)), break under paraphrase and sampling changes (RAID, Dugan et al., ACL 2024), and give the writer nothing to fix. The scanner uses no model probabilities. The same bias can come back through other routes, such as penalising simple vocabulary or uniform rhythm, which is why the evaluation plan below slices false positives by writer group.

## How markers are characterised

| Layer | Evidence | Rules |
|---|---|---|
| Over-used words, measured against human baselines | Kobak et al. ([Science Advances 2025](https://arxiv.org/abs/2406.07016)): ~380 "excess" style words in 15M PubMed abstracts against an extrapolated pre-LLM baseline. Juzek & Ward ([COLING 2025](https://arxiv.org/abs/2412.11385)) trace words like "delve" to preference tuning. | L01 (2023–24 register), L07 (2025–26 register) |
| Multi-word phrases and constructions | Antislop (Paech et al., [ICLR 2026](https://arxiv.org/abs/2510.15061)) mines phrases by frequency ratio against human text, requiring each to appear in at least 3 independent prompts; some patterns occur over 1,000× as often as in human writing. Phrases are far more precise than single words. | L03, L05, L06, R04, R05, T01–T06, C05, C07 |
| Contrast templates ("not X, but Y") | The EQ-Bench slop score gives them 25% of its weight. Zamaraeva et al. ([arXiv 2610.10092](https://arxiv.org/abs/2610.10092), preprint) measured regex precision for "X, not Y" at only 35–75% by human check, and found raters *prefer* contrast forms. Peng et al. ([arXiv 2610.22249](https://arxiv.org/abs/2610.22249), preprint): most uses are optional rather than defective. | R01 (low severity when isolated, escalates on repetition), R06 |
| Grammatical style | Reinhart et al. ([PNAS 2025](https://arxiv.org/abs/2410.16107)): instruction-tuned GPT-4o uses present participial clauses 5.3× and nominalisations 2.1× as often as humans; base models don't. | R07 |
| Syntactic templates | Shaib et al. ([EMNLP 2024](https://arxiv.org/abs/2407.00211)): repeated POS n-grams (n = 4–8) appear in ~95% of model summaries vs ~46% of human ones, and survive preference tuning. | Not yet (needs an optional POS tagger) |
| Practitioner catalogue | [Wikipedia: Signs of AI writing](https://en.wikipedia.org/wiki/Wikipedia:Signs_of_AI_writing): puffery, trailing "-ing" analysis, vague attribution, negative parallelism, rule of three. It dates vocabulary by model era and now lists the em dash as a historical sign. Its guidance: one sign is weak evidence; many together are stronger. | C08, R07, R03, S01 |

### Drift

Lexical tells change. "Delve" fell sharply soon after it was publicised in 2024 (Geng & Trotta, [arXiv 2502.09606](https://arxiv.org/abs/2502.09606)), and em-dash rates range from 0 to over 10 per 1,000 words depending on vendor. That is why L01 and L07 are separate registers, and why lexicon entries should carry their source, corpus and date (as `AI_VOCAB_2026` does) and be re-mined rather than only appended to.

### Mining a lexicon

`benchmark/mine.py` ranks terms by weighted log-odds with an informative Dirichlet prior (Monroe, Colaresi & Quinn 2008). Unlike a raw ratio, this shrinks rare terms toward zero and reports a z-score combining effect size with evidence. The method only works with **matched** corpora, meaning the same task, facts, audience and length on both sides: on the current benchmark the top terms are "your" and "technology", which reflect register and topic rather than style. Candidates are read in context before they go into `lexicon.py`.

## Scoring

Points per finding are `severity × confidence × overlap weight × profile scale`, normalised by length for span findings. Each dimension saturates and the total is a weighted sum. The design rules are:

1. **Every point traces to a visible finding.** The local "non-contributing sentence" estimate used to add up to 6–12 points to semantic emptiness without any finding behind it, so `--only S01` on a repetitive text scored 15.3 with zero findings. It is now reported, not scored. On the development set, removing it left separation unchanged (AUC 0.902 → 0.901, measured by the GPT-6.3 review) and halved the human median.
2. **The same evidence counts once.** Findings mostly covered by stronger findings from other rules count at 35%. Document-level summaries are the ones discounted: R06 restates R01's contrasts, and S01 restates the dashes inside them.
3. **Profiles change cost, not certainty.** A genre multiplier scales points continuously. It used to round severities, so some settings were no-ops (round(2 × 0.8) = 2) and others jumped a level.
4. **Uncalibrated means labelled as such.** Weights, thresholds and bands are starting points. Confidence is a heuristic strength until per-rule precision is measured.

## The LLM pass

The optional semantic pass rates sentences, adds semantic findings and reviews local ones. Its evidence rules:

- A model finding is scored only if its quote is found inside the sentences it cites, with each run of consecutive cited sentences searched separately. Unlocatable quotes are kept visible with weight 0 and labelled unverified.
- The model sees and may report only the rules the user enabled.
- `ok` means every chunk succeeded. A partial run keeps what it returned, and the report stays marked as locally estimated.
- Reviews only apply to findings that were sent in that chunk.

## De-slopping

What the research says about removing slop:

- **During generation:** the Antislop sampler backtracks and suppresses banned patterns (100% suppression, but 69–96% throughput cost). FTPO fine-tuning suppressed 92% of patterns while keeping writing quality and lexical diversity, where DPO lost both (Paech et al., ICLR 2026). Neither applies to a linter that receives finished text through a closed API.
- **Whole-text rewrites drift.** Even grammar-only rewrite instructions significantly change meaning (Abdulhai et al., [arXiv 2603.18161](https://arxiv.org/abs/2603.18161), preprint). Eleven commercial "humanizers" changed or dropped numbers, dates, names or quotes in 35–65% of documents containing them (Wang, Zhu & Chen, [arXiv 2611.00359](https://arxiv.org/abs/2611.00359), preprint). LLM judges approve meaning-altering rewrites far more often unless given an explicit commitment checklist (Kaliutau, [arXiv 2611.37726](https://arxiv.org/abs/2611.37726), preprint).

So `--suggest` and `--apply` make only mechanical edits that need no understanding of the text:
- wordy phrases with a context-free shorter form;
- sentence-initial lead-ins;
- sentences that are only praise or a sign-off;
- habitual empty intensifiers.

Each edit is verified against the text it lands in:
- it may not touch code, URLs or markup;
- it may not add or remove any number, URL, code span or negation;
- the target rule's count may not rise;
- no new finding may sit on the words it wrote.

A deletion that exposes a problem the filler was hiding is kept and reported. Findings that need judgement stay with the writer.

The next step is a targeted LLM rewrite (see the roadmap). It would receive one finding's paragraph plus neighbouring context, the protected spans and the facts to keep, and could answer `no_change` or `needs_author_input`. Its output would face the same checks, plus a commitment checklist covering claims, modality, quantities, negation and actors.

## Evaluation

The headline benchmark (`benchmark/run.py`) is **development data**. The rules were tuned on it, its AI samples come from one model imitating a style, and document-level AUC measures separation between two piles of text, not whether a warning is right. It stays as a regression check.

The evaluation a linter needs is per warning. `benchmark/evaluate_spans.py` implements it against human span annotations:

- per-rule precision and per-category recall, with one-to-one matching by character IoU;
- false alerts per 1,000 words;
- the share of human-approved documents that get a substantive warning, by genre and writer group;
- inter-annotator agreement: span F1, plus Cohen's κ and Gwet's AC1 on "needs revision". AC1 is included because κ collapses when most documents are clean.

The PR benchmark (`benchmark/prs.py`) uses real 2025–26 text, but its labels are proxies: one group was selected by vocabulary, the other by date. It shows a distribution shift, with a lower overall score in 2026 and the em dash and L07 separating the years. It can't establish precision.

## Roadmap

Ordered by what unblocks the most, with how each step is validated.

| Priority | Step | Validation |
|---|---|---|
| High | **Annotated set**: 150–300 documents across genres (including non-native writers and translated text), 2–3 editors each, blind to the scanner, using their own categories where no rule fits. | Report agreement first. Then per-rule precision and recall and clean-document FPR from `evaluate_spans.py`. Target: FPR under 5% on clean human prose and under 10% for non-native writers. |
| High | **Calibrate from the annotations**: replace hand-set confidences with measured per-rule precision (partial pooling across related rules); disable or tighten rules editors reject more than about 40% of the time; derive bands from editor-rated revision burden. | Held-out reliability diagram and Brier score; score stability when unrelated clean text is appended. |
| High | **Matched multi-model corpus**: 4+ model families × 6+ genres on prompts matched to human references, plus "make it sound human" rewrites and human-edited drafts, split by task into dev and test. | Report on test only; keep the current samples as regression data. |
| Medium | **Re-mine lexicons** from the matched corpus with `mine.py` (log-odds, n-grams, a cross-genre requirement, a filter against human and non-native baselines). Store counts, corpus, model family and date per entry; retire faded terms. | Lexical-rule precision on the test split goes up and human FPR goes down. |
| Medium | **Targeted LLM rewrite** behind `--suggest --llm`, with the verification above and a `needs_author_input` answer. | Blind paired preference against the original, deterministic-only and whole-text rewrites; planted meaning-change tests; count of new findings introduced. |
| Medium | **PR profile** from annotated PR descriptions (checklists, templates, changelogs). | Precision and warning burden against `technical` on held-out PRs. |
| Low | Optional POS-template repetition (Shaib et al. 2024) and embedding-based paraphrase detection, as extras outside the stdlib core. | Gain in held-out precision and recall over the existing structure and redundancy rules. |

## What changed in this revision

The reviews found these and they were reproduced before fixing; each has a regression test.

| Area | Change |
|---|---|
| Masking | Code is masked before markup, so `` `<!--` `` no longer hides the rest of the document. Unclosed comments hide the rest only when they open a line. HTML masking is limited to real tag names, so `Box<T>` and `a < b > c` stay prose. Invisible markup (comments, entities, checkboxes, alerts) no longer counts as "concrete detail". Rules read masked text throughout. |
| Parsing | A sentence starting with inline code is split correctly. Offsets point into the caller's text even with Windows line endings. |
| Rules | D01 skips pairs that differ in negation, modality or numbers ("must" vs "must not"). D02 compares against recent paragraphs, not the whole document. D03 ignores a "## Summary" that opens the text. C02 no longer treats "key" as an importance word. L01 counts inflections once. L07 is a local cluster rather than a document density, survives Unicode case-folding, and no longer carries an authorship-sounding name. R01 catches "more than just X" and skips plain passive facts across a sentence break. |
| New rules | R07 participial significance tack-on; C08 vague attribution. |
| Scoring | Removed the hidden contribution penalty. Profile scaling is continuous. Dedup covers all scopes and measures overlap against the union of stronger findings. The band is computed from the displayed score. Dismissed findings don't count in dimension totals. The report records threshold overrides. |
| LLM | Rule selection applies to the model; quote verification; honest partial coverage; chunk-scoped reviews. |
| CLI | `--set` validates rule ids and values; new `--suggest` and `--apply`. |
| Benchmark | `--truncate` really matches lengths; `--llm` rows describe one run; `prs.py` eligibility uses the scanner's prose count (every group now fully graded) and counts em dashes in prose only; `mine.py` uses log-odds and n-grams with a dispersion floor on the inside group only and no cross-document phrases; new `evaluate_spans.py`. |

Checked and already handled: emoji offsets in the HTML report (the template converts Python code-point offsets to UTF-16).

Still open from the reviews:
- pinning Wikipedia samples to pre-2022 revisions;
- validating benchmark caches by content hash;
- scaling `consolidate` past a few thousand findings.
