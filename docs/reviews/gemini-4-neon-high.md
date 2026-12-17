> External review by Gemini 4 Neon (high) via `agy -p --mode plan`, 2026-12-17, of the working tree at `deb32b9` plus uncommitted changes. Read-only; model output, kept for the record. Claims were reproduced before acting on them; see [METHODOLOGY.md](../METHODOLOGY.md#what-changed-in-this-revision). Line links point at the code as it was then.

# Codebase Review & Research-Grounded Refactor Plan: AI-isms Scanner

*(Read-only review of the repository including all uncommitted working-tree changes as of `deb32b9` + dirty diff.)*

---

## PART 1 — Review of the Current Approach

### 1. Methodological Weaknesses in Detection

#### 1.1 Rule design & proxy validity
- **Semantic-emptiness proxies are brittle surface heuristics.** [emptiness.py:40-55](../../src/ai_isms/rules/emptiness.py#L40-L55) (`C01`) and [emptiness.py:153-177](../../src/ai_isms/rules/emptiness.py#L153-L177) (`C06`) operationalize "emptiness" as `specifics(doc, s) == 0` plus counts of `ABSTRACT_NOUNS`. In [_util.py:32-50](../../src/ai_isms/rules/_util.py#L32-L50), `specifics()` treats *any* digit, mid-sentence capitalized word, `e.g.`/`such as`, quoted string, or `doc.protected` span as concrete substance. That creates two-sided error:
  - *False negatives:* dropping a single year (`2026`), brand name, or `"for example"` into pure fluff sets `specifics >= 1` and immunizes the sentence against `C01` and `C06`.
  - *False positives:* legitimate conceptual prose (philosophy, systems design, architecture principles, legal/policy analysis) frequently writes 3+ consecutive sentences without numbers or proper nouns while using ordinary words from `ABSTRACT_NOUNS` (`process`, `quality`, `performance`, `change`, `world`, `society`, `environment`, `culture`, `approach`, `results`, `level`, `area`, `factor`, `element` — [lexicon.py:233-244](../../src/ai_isms/lexicon.py#L233-L244)).
- **Severe rule overlap and conceptual double-counting.** Several rules detect overlapping manifestations of the exact same span:
  - `R01` ([rhetoric.py:60-73](../../src/ai_isms/rules/rhetoric.py#L60-L73)) and `R06` ([rhetoric.py:219-228](../../src/ai_isms/rules/rhetoric.py#L219-L228)) literally call the same `_contrast_spans(doc)` helper. Because `R06` uses `scope="document"`, `consolidate()` skips it ([engine.py:24,43](../../src/ai_isms/engine.py#L24))—so repeated contrasts are penalized at 100% by `R01` *and* 100% (×1.2 un-normalized!) by `R06`.
  - Phrase sets overlap across dimensions: `"game-changer"`, `"game-changing"`, `"groundbreaking"`, `"revolutionary"`, `"paradigm shift"` appear across `L01`, `L02`, `L06`, `C05`, and `T03`; `"at the end of the day"`, `"first and foremost"`, `"when it comes to"`, `"it's worth noting"`, `"it's important to note"` appear in both `L05` ([lexicon.py:142-152](../../src/ai_isms/lexicon.py#L142-L152)) and `D04` ([lexicon.py:263-313](../../src/ai_isms/lexicon.py#L263-L313)); `"let's dive in"`, `"buckle up"`, `"spoiler alert"` overlap across `L05`, `R04`, `T03`, and `T06`. While `consolidate()` downweights overlapping span findings to `0.35`, every duplicate still inflates the score by +35% and clutters the UI.
- **Over-broad regexes in `R01`, `R03`, `C02`, `S04`.**
  - `R01` pattern 1 ([rhetoric.py:24-28](../../src/ai_isms/rules/rhetoric.py#L24-L28)) matches *any* negated verb followed within 80 chars by punctuation and a pronoun + copula (`"The file wasn't found. It is created on first run."`, `"John isn't coming, he is sick."`). That's why `R01` fires on Austen and William James in [baseline.json](../../benchmark/baseline.json).
  - `R03` ([rhetoric.py:125-128](../../src/ai_isms/rules/rhetoric.py#L125-L128)) matches any three 1–2-word comma-separated items (`"apples, pears, and plums"`, `"HTML, CSS, and JS"`) with no distinction between factual enumerations and rhetorical filler triplets.
  - `S04` ([structure.py:139-157](../../src/ai_isms/rules/structure.py#L139-L157)) flags 3 paragraphs with the same sentence count and same `first_word` at severity 4—so three 3-sentence paragraphs starting with `"The"` fire as `"Identical paragraph architecture"`.
- **Inconsistent locality between `L01` and the uncommitted `L07`.** `L01` uses a 150-word sliding window ([lexical.py:29-53](../../src/ai_isms/rules/lexical.py#L29-L53)), whereas `L07` uses whole-document density (`per1k >= 4.0`, `scope="document"`, [lexical.py:183-198](../../src/ai_isms/rules/lexical.py#L183-L198)). A 2,000-word article with 7 Claude-2026 markers concentrated in its opening section (`3.5/1k` overall) silently passes `L07`, while a 120-word note with 3 ordinary words (`plainly`, `decides`, `survives`) fires at `25/1k`.

#### 1.2 Lexicon construction
- **Hand-curated, unversioned, and register-confounded.** `AI_VOCAB`, `BUZZ_ADJECTIVES`, `VAGUE_REFERENTS`, `ABSTRACT_NOUNS`, `HEDGES`, and `INTENSIFIERS` ([lexicon.py:46-380](../../src/ai_isms/lexicon.py#L46-L380)) have no empirical baseline rates, no per-genre false-positive rates, and no corpus provenance (except `AI_VOCAB_2026`).
- **False-positive traps for plain English and ESL writers.** `VAGUE_REFERENTS` ([lexicon.py:225-230](../../src/ai_isms/lexicon.py#L225-L230)) includes `"people"`, `"things"`, `"something"`, `"everyone"`, `"everything"`, `"someone"`, `"various"`, `"certain"`. `HEDGES` ([lexicon.py:355-360](../../src/ai_isms/lexicon.py#L355-L360)) includes basic modals and adverbs (`"may"`, `"might"`, `"could"`, `"often"`, `"usually"`, `"likely"`, `"probably"`, `"generally"`). `INTENSIFIERS` ([lexicon.py:133-139](../../src/ai_isms/lexicon.py#L133-L139)) includes `"very"`, `"really"`, `"simply"`, `"significantly"`. Non-native English speakers and careful academic/explanatory writers rely heavily on these exact high-frequency words.
- **`AI_VOCAB_2026` (`L07`) conflates domain jargon with general-prose slop.** [lexicon.py:70-94](../../src/ai_isms/lexicon.py#L70-L94) lifts 99 single words from GitHub PR descriptions (`load-bearing`). Several entries are standard engineering/scientific/legal vocabulary outside PRs (`premise`, `empirically`, `asymmetry`, `caveat`, `orthogonal`, `latent`, `benign`, `residue`, `substrate`, `hazard`, `remedy`, `ruling`, `verdict`, `refusal`, `decides`, `declares`, `contradicts`, `survives`, `verbatim`, `precisely`, `deliberately`, `routinely`, `silently`, `moot`, `bit-identical`, `byte-identical`, `byte-for-byte`, `footgun`, `blast-radius`). A security postmortem, compiler RFC, or legal opinion written by a human can easily hit 3 distinct terms at 4/1k. Moreover, because `L07` is explicitly tied to `"Recent-Claude vocabulary"` ([lexical.py:176](../../src/ai_isms/rules/lexical.py#L176)), it drifts toward **model fingerprinting** rather than **writing quality linting** (contradicting [README.md:24](../../README.md#L24)).

#### 1.3 Thresholds & length normalization
- **Hard step-function cliffs everywhere.** `S01` (`len >= 3 and rate > 3.0`, [structure.py:28](../../src/ai_isms/rules/structure.py#L28)), `S03` (`cv < 0.35`, [structure.py:97](../../src/ai_isms/rules/structure.py#L97)), `L07` (`distinct >= 3 and per1k >= 4.0`, [lexical.py:188](../../src/ai_isms/rules/lexical.py#L188)), `D02` (`novelty < 0.35`, [redundancy.py:93](../../src/ai_isms/rules/redundancy.py#L93)), `D03` (`word_count < 300`, [redundancy.py:143](../../src/ai_isms/rules/redundancy.py#L143)), and `MIN_WORDS_FOR_SCORE = 80` ([scoring.py:15](../../src/ai_isms/scoring.py#L15)) create discontinuities where adding one word toggles a full document-level penalty on or off.
- **Severe length-normalization asymmetry between `document` and non-`document` scopes.** Look at [scoring.py:35-39](../../src/ai_isms/scoring.py#L35-L39):
  ```python
  def finding_points(f: Finding, words: int) -> float:
      base = SEV_POINTS.get(f.severity, 1.0) * f.confidence * f.weight
      if f.scope == "document":
          return base * 1.2
      return base / max(words / 100.0, 1.0)
  ```
  - On a 2,000-word document, a single `scope="document"` finding (`C04`, `L04`, `L07`, `R03`, `R06`, `S01`, `S02` broetry, `S03`, `S04` punchy, `S05`, `S06`, `T03`) earns **`base * 1.2`**, whereas an identical-severity `span`/`sentence`/`paragraph`/`section` finding earns **`base / 20.0`** — a **24× weight distortion**.
  - `scope="section"` (`D03` at [redundancy.py:146](../../src/ai_isms/rules/redundancy.py#L146), `S04` at [structure.py:150](../../src/ai_isms/rules/structure.py#L150)) falls into the `else` branch (length-normalized by total doc words) *and* is excluded from `_DEDUP_SCOPES` ([engine.py:24](../../src/ai_isms/engine.py#L24)).
  - Worse, `D02` (paragraph vocabulary novelty, [redundancy.py:82-101](../../src/ai_isms/rules/redundancy.py#L82-L101)) accumulates `seen` across the *entire* document (`seen |= st`), so in long focused technical or academic documents, later paragraphs inevitably reuse domain vocabulary and get increasingly penalized just for being near the end of a long document.

#### 1.4 Genre profiles
- **Coarse and incomplete.** [profiles.py:9-46](../../src/ai_isms/profiles.py#L9-L46) only multiplies `severity` (clamped to integer `1..5`, which quantizes away small scaling differences: `round(2 * 0.8) == 2`, so `C04: 0.8` in `technical` and `S01: 0.8` in `casual` are **no-ops** on default severity 1–2!) and applies an arbitrary `confidence *= 0.8` cliff only when `scale < 0.6` ([engine.py:190-193](../../src/ai_isms/engine.py#L190-L193)).
- **Profile blind spots:** `academic` does not relax `C01`/`C06` despite academic prose's high abstract-noun share; `technical` failed completely on GitHub PR descriptions (`AUC = 0.33`, [benchmark/README.md:109](../../benchmark/README.md#L109)) because checklists, short 1-sentence captions between code blocks, and headings still tripped `S02`/`S05`/`S07`/`D01`; and **profiles are never applied to LLM findings** ([engine.py:209](../../src/ai_isms/engine.py#L209)).

#### 1.5 Scoring, aggregation, and confidence model
- **Dimension-weighted linear average compresses real slop.** In [scoring.py:56-65](../../src/ai_isms/scoring.py#L56-L65), `overall = sum(dim_score * weight)`. Because `repetition` carries 20% weight and locally triggers `0.0` on nearly all AI prose (all 5 AI samples in [baseline-llm.json](../../benchmark/baseline-llm.json) have `repetition: 0.0`), even blatant slop saturating rhetoric + vocabulary (`15 + 10 = 25`) barely leaves `Light`. To reach `Saturated` (≥65), a text must simultaneously fail almost all 6 dimensions.
- **Hidden double-counting via `zero_share`.** In [engine.py:23,68-94](../../src/ai_isms/engine.py#L23), sentences covered by `R02`, `R04`, `R05`, `T01`, `T02`, `T04`, `T06`, or `L03` get `contribution = 0`. Then [scoring.py:52](../../src/ai_isms/scoring.py#L52) injects `12.0 * zero_share * (1.0 if llm else 0.5)` directly into `semantic_emptiness` (30% weight). That means:
  1. A rhetoric/tone finding scores once in its own dimension *and* a second time in `semantic_emptiness`.
  2. Flipping `--llm` doubles the `zero_share` weight from `6.0` to `12.0`, creating large score jumps even with **zero new findings** (e.g., `polished-blog-sourdough` jumps from `0.0` to `3.3` with `llm_findings: []` in [baseline-llm.json:310-334](../../benchmark/baseline-llm.json#L310-L334)).
- **Uncalibrated, overloaded `confidence`.** Each rule invents its own formula (`0.45 + density / 10`, `0.35 + 0.08 * weight`, `0.55 + (limit - cv) * 2`). These numbers are not calibrated probabilities (`P(true defect | rule fired)`), yet [scoring.py:36](../../src/ai_isms/scoring.py#L36) multiplies `SEV_POINTS * confidence * weight` as if they were calibrated. Worse, LLM `"confirm"` floors `confidence` at `0.85` ([engine.py:221](../../src/ai_isms/engine.py#L221)), boosting the numeric score of already-detected local findings solely because `--llm` was passed.

---

### 2. Benchmark Validity

1. **Tiny, unrepresentative, partially contaminated human corpus (`n = 27`).**
   - 10 of 27 human samples ([manifest.json:5-144](../../benchmark/manifest.json#L5-L144)) are pre-1930 Project Gutenberg literature/essays (Austen, Twain, Darwin, Franklin, Federalist 10). Classic literary prose is an easy negative control—it does not use modern corporate/blog/marketing English, where real false positives happen.
   - 4 Wikipedia articles + 2 Rust Book chapters are fetched from **live/current revisions** ([fetch.py:56-72](../../benchmark/fetch.py#L56-L72)) and can already contain post-2022 LLM-edited prose.
   - Only 11 samples are modern informal human prose (6 Stack Exchange, 5 Reddit). Zero samples from modern journalism, business/product blogs, marketing copy, technical RFCs, academic papers (post-2000 pre-2022), or **non-native English (ESL/L2) writers**.
2. **Synthetic caricature AI samples invalidate the headline 0.90 AUC.**
   - All 14 `ai-typical` and 4 `ai-polished` texts ([manifest.json:3](../../benchmark/manifest.json#L3)) were written by one model (Claude) explicitly asked to imitate stereotypical unedited default output vs. avoid tells. Reading [blog-remote-work.md](../../benchmark/ai/blog-remote-work.md) confirms it is packed with textbook clichés (`"In today's fast-paced digital landscape"`, `"isn't just a trend—it's a transformative shift"`, `"Let's dive in"`, `"harness the potential"`, `"embrace a holistic approach"`, `"the future of work is here"`).
   - That does not measure performance on *actual* unedited outputs from deployed models (GPT-4o/4.5/5, Claude 3.5–4.x/5.x, Gemini, Llama, DeepSeek) under normal user prompts, nor on lightly edited/humanized AI text.
   - Length and formatting confounders: AI samples are 145–275 words while Gutenberg/Wiki/Rust human samples are 715–1,192 words (and `--truncate 250` cuts human texts mid-essay where closing recaps `D03` and late-doc `D02` can't occur). AI Reddit samples have `**Comment N**` headings while human Reddit samples don't ([benchmark/README.md:74](../../benchmark/README.md#L74)).
3. **Circularity and train/test leakage across both benchmarks.**
   - *Main benchmark:* rules and thresholds are tuned directly while inspecting the 45-sample set (e.g., [benchmark/README.md:111](../../benchmark/README.md#L111) explicitly keeps `S01` at `3` because lowering it flagged two samples in the main benchmark; [mine.py](../../benchmark/mine.py) mines terms on the exact same `manifest.json` set). There is no held-out test split.
   - *PR benchmark (`prs.py`):* `late-claude` is selected via `model.posterior(body)[0] > 0.99` ([prs.py:198](../../benchmark/prs.py#L198)) using `load-bearing`'s Naive Bayes model (`model.js`), while `L07` (`AI_VOCAB_2026`, [lexicon.py:64-94](../../src/ai_isms/lexicon.py#L64-L94)) was extracted directly from that same model's top-lift words! Evaluating `L07` on `late-claude` is directly circular. Checking `early` vs `late-all` partially mitigates selection circularity, but `late-all` has no ground-truth labels and `early` (Jan 2025) already contains AI-written PRs.
   - *Severe differential attrition in `prs.py`:* [benchmark/README.md:104-106](../../benchmark/README.md#L104-L106) shows only **199 of 300** `early` PRs were graded vs **295 of 300** `late-claude` PRs (34% vs 2% dropped as `<80` prose words after masking because `prs.py:115` checks raw `len(body.split()) >= 80` before masking code/URLs/comments). Comparing score medians across groups with 34% vs 2% length truncation is not apples-to-apples, and [README.md:215-221](../../README.md#L215-L221) omits that a third of `early` was dropped.
4. **Missing evaluation metrics for a style linter.**
   - **No span-level precision/recall/F1 per rule** — document-level human-vs-AI AUC tests authorship separation, the one thing the tool claims *not* to be. A rule could fire on the wrong spans for the wrong reasons and still boost document AUC.
   - **No human quality ratings or inter-annotator agreement (IAA)** — no check that a score of 35 actually corresponds to worse human-perceived prose than a score of 10, nor that human editors agree with the flagged spans.
   - **No FPR stratified by genre or L1/L2 (ESL) writer status** — only one aggregate human clean rate (`26/27`) dominated by 19th-century books.
   - **No calibration check** (score monotonicity, confidence reliability diagrams / ECE).
   - **LLM pass evaluated on 8 texts, 1 run each** ([benchmark/README.md:68](../../benchmark/README.md#L68)) — zero variance measurement and zero precision/recall check on LLM dismissals/additions.

---

### 3. Concrete Correctness Bugs & Fragile Code

| Severity | Location | Bug / Fragility |
|---|---|---|
| **High** | [_util.py:41](../../src/ai_isms/rules/_util.py#L41) + [text.py:208-215](../../src/ai_isms/text.py#L208-L215) | **Uncommitted regression:** `_mask()` now adds HTML entities (`&amp;`, `&mdash;`), task checkboxes (`- [x]`), HTML comments (`<!-- ... -->`), images, and `[!NOTE]` alerts to `doc.protected`. `specifics()` counts *every* `doc.protected` entry inside a sentence as concrete detail—so `&mdash;` or `- [x]` suppresses `C01`/`C06` and upgrades sentences to `contribution = 2`! |
| **High** | [redundancy.py:122-145](../../src/ai_isms/rules/redundancy.py#L122-L145) | **`D03` flags entire short documents starting with `## Summary` / `## TL;DR`.** If a `<300`-word doc opens with `## Summary` (`k=0`), `block` is the entire body (`paras[1:]`), `earlier` is `{"summary"}` (non-empty), `short` is `True`, and `if novelty < 0.5 or short:` fires severity-3 `D03` across the entire document. |
| **High** | [benchmark/run.py:90-100](../../benchmark/run.py#L90-L100) | **Stale `dimensions` and `findings` in `--llm` JSON output.** `row.update(...)` updates `score` and `band` from `full`, but leaves local-only `dimensions` and `findings` untouched. Visible in [baseline-llm.json:271-289](../../benchmark/baseline-llm.json#L271-L289) (`ai-story-opening`: `score: 19.6`, all 6 dimensions `0.0`, `findings: {}`). Also runs `analyze()` twice per document. |
| **High** | [engine.py:182-194,209](../../src/ai_isms/engine.py#L182-L194) & [llm.py:33,317-333](../../src/ai_isms/llm.py#L33) | **LLM pass ignores `--disable`, `--only`, and profile `severity_scale`.** `SEMANTIC_RULES` is hardcoded and LLM findings bypass `disabled`, `only_set`, and `ctx.severity_scale` completely. |
| **High** | [text.py:22](../../src/ai_isms/text.py#L22) | **`HTML_TAG_RE` corrupts technical prose.** `</?[a-zA-Z][^>\n]{0,200}>` masks generic types (`Box<T>`, `Vec<String>`, `Map<K, V>`) and math/code comparisons (`a < b and c > d`) as HTML tags—removing words from `doc.masked` and erroneously crediting them to `specifics()`. |
| **Medium** | [scoring.py:61](../../src/ai_isms/scoring.py#L61) | **Dismissed findings still counted in `dims[key]["count"]`.** `sum(1 for f in findings if f.category == key)` ignores `f.weight == 0.0` / `dismiss`. |
| **Medium** | [emptiness.py:59,71-88](../../src/ai_isms/rules/emptiness.py#L59) | **`C02` false-positive + masking bypass.** Splits raw unmasked `s.text` on `so`, never skips quotes, and includes `"key"` in `_IMPORTANCE`—so `"The API key expired so we rotated the key"` fires as a tautology (`both_importance = True`). (`"matters"` in `_IMPORTANCE` is also dead code since `stem("matters") == "matter"`.) |
| **Medium** | [emptiness.py:48](../../src/ai_isms/rules/emptiness.py#L48), [lexical.py:73,105](../../src/ai_isms/rules/lexical.py#L73), [rhetoric.py:99,201](../../src/ai_isms/rules/rhetoric.py#L99), [structure.py:170,184,213](../../src/ai_isms/rules/structure.py#L170), [tone.py:26,120](../../src/ai_isms/rules/tone.py#L26), [engine.py:133](../../src/ai_isms/engine.py#L133) | **Widespread masking / `prose_only` / quote bypasses.** Multiple rules read raw `s.text`/`doc.text` instead of `doc.masked` (`C01` `_VAGUE_VERBS`, `C02`, `L02` `has_number`, `R02`, `R05`, `S05` emoji, `S06` bold-lead). `L03` and `T01` omit `prose_only=True` (firing inside tables/headings). `S05` bold (`BOLD_RE.finditer(doc.masked)`) and `engine.py:133` `em_dashes` count matches inside tables, headings (including `BOLD_LABEL_RE` headings), and quotes. `T05` hedge counting bypasses `_in_quotes`. |
| **Medium** | [text.py:242-244](../../src/ai_isms/text.py#L242-L244) | **Sentence splitting merges sentences starting with inline code.** Because inline code is blanked to spaces in `doc.masked`, `"Run `a`. `b` fails."` looks like `"Run    .     fails."`; the next non-space char is lowercase `'f'`, so the two sentences merge into one. |
| **Medium** | [text.py:19,41,172,289,349](../../src/ai_isms/text.py#L19) | **Parser edge cases:** (1) `FENCE_RE` misses indented code fences (inside list items) and 4+ backtick fences; (2) an unmatched straight quote (`5"`) in `QUOTED_RE` inverts quoted/unquoted spans on the line, and skipping all `QUOTED_RE` makes fiction dialogue invisible; (3) `parse()` normalizes `\r\n` → `\n` ([text.py:289](../../src/ai_isms/text.py#L289)), silently breaking caller offsets when slicing raw input `text[s.start:s.end]` as shown in [README.md:72](../../README.md#L72) and [LLM-README.md:145](../../LLM-README.md#L145); (4) trailing spaces on a list item break indented continuation detection ([text.py:349](../../src/ai_isms/text.py#L349)). |
| **Medium** | [redundancy.py:55-72](../../src/ai_isms/rules/redundancy.py#L55-L72) | **`D01` sentence numbering & triple-duplicate drop.** Message prints `i + 1` / `j + 1` in the *filtered* list (wrong whenever headings exist; should be `sents[i].index + 1`). Also, `used.add(j); break` means 3 identical sentences only flag `(1, 2)` and completely miss sentence `3`. |
| **Medium** | [llm.py:303,343](../../src/ai_isms/llm.py#L303) | **LLM chunk boundary & partial-failure bugs.** (1) Findings starting before the first non-heading sentence (`f.spans[0].start < lo`, e.g., `S05` on headings) are never sent for review; (2) if chunk 1 succeeds and chunk 2 fails, `ok` is still `True` ([llm.py:343](../../src/ai_isms/llm.py#L343)), falsely clearing `estimated` and doubling the `zero_share` score weight. |
| **Medium** | [benchmark/prs.py:111-116,137](../../benchmark/prs.py#L111-L116) & [benchmark/mine.py:37,51-58,64-69](../../benchmark/mine.py#L37) | **Benchmark script bugs:** (1) `prs.py:114` increments `per_author` *before* checking `MIN_SCAN_WORDS`, capping authors out via short PRs; (2) `prs.py:137` counts raw unmasked `"—"` divided by masked prose words; (3) `mine.py:37` tokenizes raw unmasked text (code/URLs pollute lifts); (4) `mine.py:51-58` counts `floor` sources across *both* groups combined (letting one noisy inside doc pass if 2 outside docs contain the word); (5) `mine.py:64-69` joins all docs with `" "`, allowing multi-word terms to match across document boundaries. |
| **Low** | [lexical.py:1,191](../../src/ai_isms/rules/lexical.py#L1) & [engine.py:124](../../src/ai_isms/engine.py#L124) | Stale docstring (`L01-L06`); `AI_VOCAB_2026[w]` direct dict lookup will `KeyError` if any apostrophe/multi-word entry is ever added; `compute_metrics` `ai_vocab_per_1000` ignores `AI_VOCAB_2026`. |

---

## PART 2 — Recommended Approach (Grounded in 2024–2026 Research)

### 1. How "Slop" / AI-isms Are Best Characterized & Measured Today

Recent work separates **authorship detection** (who wrote it) from **slop / writing-idiosyncrasy detection** (what makes it read like generic, low-value LLM prose):

1. **Human-grounded taxonomies & datasets of AI writing defects:**
   - **Chakrabarty, Laban & Wu (CHI 2025 / [arXiv:2409.14509](https://arxiv.org/abs/2409.14509))** — *"Can AI writing be salvaged?"* interviewed professional writers to formalize a **7-category taxonomy** of LLM writing idiosyncrasies (including clichés, unnecessary exposition/padding, lack of specificity, awkward/forced transitions, purple prose, and unnatural tone) and released the **LAMP** corpus (1,057 LLM-generated paragraphs with span-level professional edits and rationales).
   - **Shaib, Chakrabarty, Garcia-Olano & Wallace (2025, [arXiv:2509.19163](https://arxiv.org/abs/2509.19163))** — *"Measuring AI 'Slop' in Text"* formalizes "slop" via expert interviews and span-level annotations across interpretable dimensions (coherence, relevance, verbosity, specificity, structural repetition, tone), showing that while binary "slop" labels are somewhat subjective, component dimensions align reliably with reader judgments.
   - **Russell, Karpinska & Iyyer (ACL 2025, [arXiv:2501.15654](https://arxiv.org/abs/2501.15654))** showed that frequent LLM users outperform automated detectors—even against paraphrasing/humanization—specifically because they attend to **cross-sentence tone, formulaic framing, cliché clusters, and hollowness** rather than token probabilities.
   - **WikiProject AI Cleanup (`Wikipedia:Signs of AI writing`)** provides a living, battle-tested practitioner catalog of structural tells (undue significance/symbolism, promotional puffery, superficial `-ing` participle tack-ons like *"highlighting its enduring legacy"*, rule-of-three inflation, negative parallelisms, formulaic "Challenges and Future Prospects" sections). Notably, your current rules miss several high-precision Wikipedia-documented patterns (e.g., participial significance tack-ons: `", (highlighting|underscoring|reflecting|showcasing|demonstrating|emphasizing|ensuring|fostering) ..."`).

2. **Empirical lexical & phrase over-representation ("Slop Scores"):**
   - **Kobak et al. (*Science Advances* / [arXiv:2406.07016](https://arxiv.org/abs/2406.07016))** demonstrated on 15M PubMed abstracts (2010–2024) that *excess vocabulary* relative to pre-LLM baselines reliably tracks LLM-assisted style shifts.
   - **Juzek & Ward (COLING 2025, [arXiv:2412.11385](https://arxiv.org/abs/2412.11385))** and **Juzek et al. (2025, [arXiv:2508.01930](https://arxiv.org/abs/2508.01930))** traced lexical overrepresentation (e.g., *delve*, *intricate*, *underscore*) primarily to **RLHF / human-feedback preference alignment**, not mere pretraining frequency.
   - **Paech, Roush, Goldfeder & Shwartz-Ziv (ICLR 2026 — *"Antislop"*)** and the **EQ-Bench Slop Score / Slop Forensics** framework measure slop as a **composite of three layers**: (a) over-represented unigrams weighted by excess rate over human baselines, (b) over-represented **2–3-word phrases/trigrams** (far higher precision than single words!), and (c) **structural/rhetorical templates** (e.g., `"not just X, but Y"` contrasts).

3. **Syntactic templates & stylometry (beyond bag-of-words):**
   - **Shaib, Elazar, Li & Wallace (EMNLP 2024, [arXiv:2407.00211](https://arxiv.org/abs/2407.00211))** — *"Detection and Measurement of Syntactic Templates in Generated Text"* showed that LLMs repeat **POS-tag sequence templates** (syntactic skeletons) far more densely than humans—and critically, these syntactic templates *survive RLHF and lexical synonym swapping*.
   - Recent stylometry studies (**Przystalski et al., ESWA 2025**; **PLOS ONE, 2025**) confirm that **POS bigrams/trigrams, function-word ratios, and grammatical standardization (low syntactic entropy)** separate default LLM prose from human prose even on short (~10-sentence) passages.
   - **Lexical diversity:** **MATTR** (already computed in [engine.py:116](../../src/ai_isms/engine.py#L116)) and **MTLD / HD-D** are length-invariant measures of lexical richness; however, raw lexical diversity is a weak standalone signal because ornate AI prose can have *higher* surface TTR while still repeating the same 3 semantic claims.

4. **Why perplexity & burstiness do NOT belong in a style linter:**
   - Zero-shot probability detectors like **Binoculars (Hans et al., ICML 2024)** achieve strong authorship separation on raw generations, yet perplexity/burstiness are actively counterproductive for a prose linter:
     1. **Non-actionable:** a high-probability token gives the writer no interpretable defect to fix.
     2. **Documented bias against non-native (ESL/L2) writers:** **Liang et al. (*Patterns* 2023)** showed commercial perplexity-based detectors flagged **61.22% of human TOEFL essays** as AI-generated (97.8% flagged by ≥1 detector) because clear, cautious L2 English has lower perplexity.
     3. **Penalizes clarity:** direct, well-structured technical documentation has low perplexity and moderate burstiness by design.
     4. **Fragile under light editing & domain shift:** **RAID (Dugan et al., ACL 2024)** showed probability-based detectors degrade sharply under simple perturbations, decoding changes, and cross-domain shifts.
   - **Takeaway:** Keep this tool strictly away from perplexity/burstiness scoring. Invest instead in **n-gram/phrase excess ratios, syntactic/POS-template repetition, concrete-claim/specificity analysis, and calibrated LLM/reward-model semantic review**.

---

### 2. Deriving Lexicons Empirically (Instead of by Hand)

Replace hand-edited Python tuples in [lexicon.py](../../src/ai_isms/lexicon.py) with an **automated, reproducible offline mining pipeline** that writes versioned JSON/TOML lexicon packs:

1. **Use Informative Dirichlet-Prior Log-Odds Ratio ("Fightin' Words", Monroe, Colaresi & Quinn, *Political Analysis* 2008)** instead of [mine.py](../../benchmark/mine.py)'s ad-hoc smoothed lift:
   - Given token/n-gram count $y_w^{(i)}$ in AI corpus $i$ ($n^{(i)}$ total), $y_w^{(j)}$ in pre-2022 human baseline $j$ ($n^{(j)}$ total), and background prior $\alpha_w$ (from pooled corpus, $\alpha_0 = \sum \alpha_w$):
     $$\delta_w = \log\frac{y_w^{(i)} + \alpha_w}{n^{(i)} + \alpha_0 - y_w^{(i)} - \alpha_w} - \log\frac{y_w^{(j)} + \alpha_w}{n^{(j)} + \alpha_0 - y_w^{(j)} - \alpha_w}$$
     $$\sigma^2(\delta_w) \approx \frac{1}{y_w^{(i)} + \alpha_w} + \frac{1}{y_w^{(j)} + \alpha_w}, \qquad z_w = \frac{\delta_w}{\sqrt{\sigma^2(\delta_w)}}$$
   - Unlike raw lift, $z_w$ accounts for **both effect size and sampling variance**, naturally shrinks rare noise words, handles zero counts without arbitrary `floor/2` hacks, and produces comparable standardized weights.
2. **Mine multi-word n-grams (2–5-grams) and lemmatized/POS-wildcarded frames, not just unigrams.** Single words (`robust`, `premise`, `quietly`) have high polysemy and genre risk; 2–4-grams (`"a testament to"`, `"in an era of"`, `"underscoring the importance"`, `"not just X, but Y"`, `"load-bearing"`, `"quietly accepts"`) have dramatically higher precision.
3. **Require *inside* dispersion + cross-genre stability + ESL negative filtering:**
   - A candidate term must appear in at least $k$ distinct documents/authors **inside the AI set** (fixing `mine.py`'s pooled-source bug).
   - **Cross-genre stability:** require positive $z_w$ across **≥3 distinct genres** (e.g., essays, Q&A, technical docs, creative) for the core `general` pack. Terms elevated only in one domain (like GitHub PRs: `bit-identical`, `footgun`, `sigkill`) belong in a genre-scoped or optional pack—never the global prose lexicon.
   - **ESL / Academic guardrail:** explicitly filter out any candidate whose baseline frequency is elevated in pre-2022 ESL/TOEFL or academic corpora (e.g., `moreover`, `furthermore`, `significantly`, `various`, `may`, `might`).
4. **Separate *cross-model* slop packs from *model-generation* packs to handle temporal drift:**
   - 2024–2026 longitudinal analyses (arXiv CS/PubMed/GitHub PR tracking) show individual lexical tells have an **~12–18 month half-life** (*"delve"* surged in 2023–2024 and collapsed sharply in 2025–2026 as post-training adjusted and writers self-censored, while em-dashes and terse evaluative metaphors like *"load-bearing"* / *"quietly"* rose).
   - Structure lexicons as versioned data files with provenance metadata:
     - `core_slop.json` — cross-model, multi-genre, high-precision phrases & structural templates (stable over years).
     - `lexical_era_2023_2024.json` — ornate RLHF register (`delve`, `tapestry`, `realm`, …).
     - `lexical_era_2025_2026.json` — terse evaluative register (mined across multiple 2025–2026 models, not just Claude PRs).
   - Store empirical log-odds weights $z_w$ and human baseline rates per term so scoring uses a **statistically grounded log-likelihood / excess-rate sum** over a sliding window rather than flat counts.

---

### 3. Evaluating a Style Linter Properly

Replace "45 samples + single human-vs-AI AUC" with a three-part evaluation harness:

1. **Strict `dev` / `test` split (zero leakage).**
   - Split all corpora by **author/source/document** into `dev` (used for mining lexicons, choosing thresholds, tuning weights) and `test` (frozen, touched only for release evaluations). Never tune a threshold on a sample you report in `RESULTS.md`.
2. **Corpus design (real outputs + modern human + ESL/domain stress tests):**
   - **Real multi-model AI corpus:** generate or sample real unedited outputs from ≥4 distinct model families (e.g., GPT-4o/5, Claude, Gemini, Llama/DeepSeek) across 6–8 genres using *neutral, realistic prompts* (not "write stereotypical AI slop"), plus a **humanized / lightly edited** subset (inspired by **RAID**, Dugan et al. ACL 2024).
   - **Modern pre-2022 human corpus** (length-matched to AI samples, 150–600 words): pre-2022 journalism/essays, technical RFCs/docs/pre-2022 GitHub PRs, Stack Exchange, Reddit, pre-2022 arXiv abstracts, marketing copy, modern fiction—all pinned to pre-Nov-2022 timestamps so Wikipedia/doc drift cannot contaminate them.
   - **Non-native English (ESL/L2) human negative control:** pre-2022 TOEFL/ELL/academic essays (e.g., ASAP / ICLE / LOCNESS / ELLIPSE if license-compatible, fetched locally like `fetch.py` does). Report ESL FPR explicitly in `RESULTS.md`.
3. **Span-level gold set & inter-annotator agreement (IAA):**
   - Annotate a modest **span-level gold set** (~80–150 documents across genres; or adapt **LAMP** [Chakrabarty et al., CHI 2025] / **Shaib et al. 2025** annotations where licenses permit) with 2+ human raters marking offending spans + overall 1–5 prose-quality/slop ratings.
   - Report **Krippendorff's $\alpha$ / Cohen's $\kappa$** on both span overlap and document quality scores so you know the human ceiling.
4. **Metrics that actually match a linter's contract:**
   - **Per-rule span precision & recall** (and **LLM/human dismissal rate per rule** — any rule dismissed >40% of the time on human text is broken and must be tightened or removed).
   - **FPR by genre and L1/L2 group** at the `Light` (12) and `Noticeable` (25) thresholds (target e.g. <5% FPR on clean modern human prose and <10% on ESL prose).
   - **Score calibration:** Spearman $\rho$ / Kendall $\tau$ between overall score and human quality ratings; **Expected Calibration Error (ECE)** for finding `confidence` against empirical per-rule precision.
   - **LLM-pass evaluation:** run ≥3 replicates on ≥50 stratified samples to measure run-to-run variance, dismissal accuracy on human false positives, and marginal precision/recall over local rules.

---

### 4. De-Slopping / Rewriting: What Works & What's Practical for a CLI Tool

1. **Why training-time & inference-time methods don't fit a post-hoc CLI linter (and what to borrow from them):**
   - **Antislop Sampling (Paech et al., ICLR 2026)** suppresses 8,000+ slop strings during decoding via backtracking logit adjustment. **FTPO (Final Token Preference Optimization, same paper)** surgically tunes weights at the offending token step, cutting slop ~90% without hurting MMLU/GSM8K. Both are state-of-the-art for *model builders* or local open-weight serving, but a CLI prose linter receives **already-written text** and calls closed APIs (or runs offline), so neither backtracking sampling nor weight fine-tuning is directly usable.
   - **What you *can* borrow:** (a) the **empirical multi-layer slop list** (words + n-grams + templates) as an explicit negative constraint during rewriting, and (b) **test-time candidate ranking** from **Chakrabarty et al. (2025, [arXiv:2504.07532](https://arxiv.org/abs/2504.07532))** (*AI-Slop to AI-Polish?*, generating candidate edits and selecting the highest-scoring one with a quality evaluator).
2. **Why whole-text "humanize/de-slop this" rewriting fails:**
   - Asking an LLM to rewrite an entire document "without AI clichés" routinely: (a) replaces 2023 clichés (*delve*, *tapestry*) with 2026 clichés (*quietly*, *load-bearing*, em-dashes), (b) hallucinates concrete numbers/examples to satisfy "add specifics", (c) alters technical meaning or flattens the author's actual voice.
3. **Recommended practical CLI architecture: `ai-isms --fix` (Span-Targeted, Closed-Loop Rewriting):**
   - **Step 1 — Triage findings into edit classes:**
     - *Deterministic/mechanical cuts* (`D04` wordy phrases, `L04` empty intensifiers, `T01` `"Great question!"`, `L03` throat-clearing openers): propose exact span deletion/tightening directly, or minimal single-sentence LLM edits.
     - *Structural/rhetorical rewrites* (`R01`, `R02`, `R04`, `R05`, `S02`, `S03`, `L01`/`L06`/`L07`): send **only the containing paragraph + 1 sentence of surrounding context** and the specific finding spans/rules to the LLM.
     - *Missing-substance flags* (`C01`, `C03`, `C06`, `C07`): **never invent facts, metrics, or citations!** Emit an explicit `[TODO: add specific metric/example for ...]` placeholder or tighten/delete the empty sentence. (This distinction is critical for trustworthiness.)
   - **Step 2 — Dynamic anti-slop prompt constraints:** pass the linter's top banned phrases/templates for the active profile as explicit *do-not-use* constraints in the rewrite prompt, instructing minimal diff while preserving voice and all facts/code/numbers/entities.
   - **Step 3 — Closed-loop verification (bounded to 1–2 retries per hunk):**
     1. Splice the candidate paragraph back into the document and **re-run the local deterministic linter** on it. Reject any candidate that introduces *new* findings or fails to eliminate the targeted finding.
     2. Run a **lightweight preservation check** (deterministic check that all numbers, URLs, inline code spans, and proper nouns from the original paragraph survive intact, unless explicitly deleted as part of a `remove` action; optional LLM faithfulness check when `--llm` is active).
     3. Optional `--best-of N` (default `1`, configurable `2–3` for high-value drafts): generate $N$ candidate paragraph rewrites, filter by preservation + zero new findings, pick the lowest local score (or highest LLM quality rank, mirroring Chakrabarty et al.'s test-time selection at ~$0.003–$0.01/page).
   - **Step 4 — Safe CLI UX:** output a unified diff (`--fix --diff`) or interactive hunk approval (`--fix -i`, `y/n/e/q`), never silently mutating files in place unless `--in-place` is explicitly passed.

---

### 5. Prioritized, Concrete Refactor Plan for This Codebase

Sized for incremental, independently shippable PRs.

#### Phase 1 — Correctness Fixes & Parser Hygiene (**High Priority**)

1. **Fix `doc.protected` vs `specifics()` regression** ([text.py:193-217](../../src/ai_isms/text.py#L193-L217), [_util.py:41](../../src/ai_isms/rules/_util.py#L41))
   - *Change:* Store `protected` as typed spans `(start, end, kind)` (e.g., `"code"`, `"url"`, `"markup"`) or keep a separate `doc.code_and_url_spans`. Only count `"code"` and `"url"` in `specifics()`, never HTML entities, checkboxes, HTML comments, or `[!NOTE]`.
   - *Validate:* Unit tests asserting `"&mdash;"`, `"- [x]"`, and `"<!-- note -->"` produce `specifics == 0` and do not suppress `C01`/`C06`.
2. **Fix `D03` top-of-document `## Summary` bug & `D01` indexing/triple-duplicate bug** ([redundancy.py:55-72,122-145](../../src/ai_isms/rules/redundancy.py#L55-L72))
   - *Change:* In `D03`, only treat a recap heading as a closing recap if it appears in the **final 40% of the document** (and at least 2 prose paragraphs precede it). In `D01`, report `sents[i].index + 1` and cluster duplicates via connected components / greedy pairing against `i` without prematurely breaking on the first match.
   - *Validate:* Unit tests with a 150-word PR starting with `## Summary` (must not fire `D03`), and a doc with headings + 3 near-identical sentences (must flag all 3 with matching sentence indices).
3. **Fix masking, `prose_only`, `HTML_TAG_RE`, and sentence-splitter bugs** ([text.py](../../src/ai_isms/text.py), [emptiness.py](../../src/ai_isms/rules/emptiness.py), [lexical.py](../../src/ai_isms/rules/lexical.py), [rhetoric.py](../../src/ai_isms/rules/rhetoric.py), [structure.py](../../src/ai_isms/rules/structure.py), [tone.py](../../src/ai_isms/rules/tone.py), [engine.py](../../src/ai_isms/engine.py))
   - *Change:*
     - Tighten `HTML_TAG_RE` to known HTML tag names (or require closing tag / attributes) so `Box<T>`, `Vec<String>`, and `a < b and c > d` are never masked.
     - Handle indented code fences and 4+ backtick fences in `FENCE_RE`.
     - In `split_sentences`, check the next non-space char in `doc.text` (not `doc.masked`) for lowercase continuation so `"Run `a`. `b` fails."` splits properly.
     - Audit every rule (`C01`, `C02`, `L02`, `L03`, `R02`, `R05`, `S05`, `S06`, `T01`, `T05`, plus `engine.py:133` `em_dashes`) to operate strictly on `doc.masked` with `prose_only=True` and `_in_quotes` respected; remove `"key"` from `C02._IMPORTANCE` and require true semantic copula/causal framing.
     - Fix `text.py:349` list continuation when prior line had trailing spaces; document/enforce slicing `report.text` (or preserve `\r\n` offsets without shrinking string length).
   - *Validate:* Parametrized regression tests for every bug above (`Box<T>`, inline-code sentence boundary, `"The API key expired so we rotated the key"`, tables/headings/quotes isolation, `\r\n` offsets).
4. **Fix LLM integration & `benchmark/run.py` bugs** ([engine.py:182-222](../../src/ai_isms/engine.py#L182-L222), [llm.py:303,343](../../src/ai_isms/llm.py#L303), [scoring.py:61](../../src/ai_isms/scoring.py#L61), [benchmark/run.py:90-100](../../benchmark/run.py#L90-L100))
   - *Change:*
     - Filter `SEMANTIC_RULES` by `disabled`, `only`, and `severity_scale > 0`; apply `severity_scale` to LLM findings too.
     - Send heading/document-scope findings to the first chunk (or dedicated doc review) so they are never silently skipped; set `ok = (chunks_ok == chunks_total)` (track partial failures explicitly).
     - Exclude `f.weight == 0.0` (dismissed) findings from `dims[key]["count"]`.
     - Update `dimensions` and `findings` in `benchmark/run.py` when `--llm` is active, and avoid running local `analyze()` twice.
   - *Validate:* Extend [tests/test_llm.py](../../tests/test_llm.py) and [tests/test_scoring.py](../../tests/test_scoring.py) to test `--disable`/`--only`/profile scaling with LLM, partial chunk failure, dismissed finding counts, and `run.py --llm` JSON consistency.

#### Phase 2 — Scoring, Normalization & Profile Redesign (**High Priority**)

5. **Fix length normalization, double-counting, and score compression** ([scoring.py](../../src/ai_isms/scoring.py), [engine.py](../../src/ai_isms/engine.py))
   - *Change:*
     - Remove the `scope == "document"` ×1.2 un-normalized multiplier; instead give every rule a declared `rate_basis` (either per-100-words density *already computed inside the rule*—so its points scale continuously with excess rate above threshold—or span-level density normalized consistently by `max(words / 100, 1.0)`).
     - Include `"document"` and `"section"` in overlap/relationship deduplication (specifically deduplicating `R06` against `R01`, or merging `R06` into `R01`'s repetition escalation and **deleting `R06`** as a separate rule!).
     - Stop double-counting `_ZERO_RULES` findings via `zero_share` into `semantic_emptiness`: either compute `zero_share` strictly from *semantic* non-contribution (excluding sentences already penalized by rhetoric/tone rules), or report `noncontributing_share` as a standalone metric rather than injecting `12.0 * zero_share` into `semantic_emptiness`. Keep local and `--llm` scoring formulas identical when no new findings are added (so 0 new findings = 0 score jump).
     - Replace the flat linear average across 6 dimensions (which caps single-dimension slop at ~25–39) with a **soft-max / power-mean (e.g., generalized mean $p \approx 2$ or `0.6 * weighted_mean + 0.4 * max_dim`)** so a document that is *saturated* in 1–2 dimensions can actually reach `Noticeable`/`Heavy` even when `repetition == 0`.
     - Apply profile scaling to **continuous points** (not rounded 1..5 integers where `0.8` is a no-op), and replace ad-hoc `confidence` formulas with empirical per-rule precision priors (updated once Phase 3's gold set exists).
   - *Validate:* Property tests for length invariance (duplicating a clean or sloppy 250-word passage to 1,000 words keeps score within ±3 points), zero-jump invariance when LLM adds 0 findings and dismisses 0 findings, and monotonic scoring under synthetic defect injection.

#### Phase 3 — Real Benchmark & Empirical Lexicon Pipeline (**High Priority**)

6. **Rebuild `benchmark/` with a strict `dev`/`test` split, real multi-model outputs, and ESL/modern-human controls** ([benchmark/](../../benchmark/))
   - *Keep:* `fetch.py` zero-redistribution pattern + `sha256` pinning + stdlib-only CLI ergonomics.
   - *Delete / Deprecate:* Stop using the 18 Claude-imitation files as the primary accuracy benchmark (demote them to a fast smoke-test fixture). Stop using live unpinned Wikipedia URLs without fixed `oldid` pre-Nov-2022 revisions.
   - *Add:*
     - Pre-Nov-2022 pinned Wikipedia `oldid`s, pre-2022 Stack Exchange/Reddit/arXiv/tech-blog/journalism samples, and an **ESL/L2 human negative-control slice** (50–100+ modern human docs per split).
     - Real unedited outputs from ≥4 model families (GPT, Claude, Gemini, open-weight Llama/DeepSeek) across 6+ genres using neutral prompts, plus a lightly edited/humanized subset.
     - A small **span-annotated gold set** (~100 docs, or LAMP-derived adapter) with a `benchmark/eval_spans.py` script reporting **per-rule span precision/recall, dismissal rate, FPR by genre & ESL status, and ECE**.
     - Fix `benchmark/prs.py` (check prose word count *after* masking before sampling so `early` and `late` have matched graded counts & length distributions; count prose-only em dashes; fix `per_author` ordering; add a `pr` profile or document why PRs differ).
   - *Validate:* Run `dev` vs `test` evaluation and publish per-rule precision + per-genre/ESL FPR tables in [benchmark/RESULTS.md](../../benchmark/RESULTS.md).

7. **Upgrade `benchmark/mine.py` to Dirichlet log-odds + versioned empirical lexicon packs** ([benchmark/mine.py](../../benchmark/mine.py), [src/ai_isms/lexicon.py](../../src/ai_isms/lexicon.py))
   - *Change:*
     - Run `mine.py` over `doc.masked` prose tokens (not raw text), compute **Monroe et al. (2008) Dirichlet log-odds $z$-scores** for **unigrams + 2–4-grams**, require `floor` distinct documents/authors *inside* the AI group, check cross-genre dispersion (≥3 genres), and filter against ESL/academic negative-control corpora.
     - Move lexicons out of hardcoded Python tuples into packaged JSON data files (`src/ai_isms/data/lexicons/*.json`) storing `{term, log_odds_z, human_per_10k, era, genres}`.
     - Refactor `L01` and `L07` into **one unified empirical lexical-cluster rule** (with selectable/versioned era packs: `core`, `ornate-2024`, `terse-2026`) using a **sliding window** weighted by `log_odds_z` (instead of a separate hardcoded `L07` rule tuned only on Claude PRs).
     - Trim high-FP common words from `VAGUE_REFERENTS`, `ABSTRACT_NOUNS`, `HEDGES`, and `INTENSIFIERS` based on `dev`-set FPR.
   - *Validate:* Re-mine on `dev` only; verify on held-out `test` that lexical-rule span precision improves and human/ESL FPR drops.

#### Phase 4 — Higher-Signal Local Rules & Lightweight Stylometry (**Medium Priority**)

8. **Add high-precision missing patterns & optional syntactic-template repetition** ([src/ai_isms/rules/](../../src/ai_isms/rules/))
   - *Add:*
     - **Participial significance tack-ons** (from *Wikipedia:Signs of AI writing* / LAMP): trailing `, (highlighting|underscoring|reflecting|showcasing|demonstrating|emphasizing|ensuring|fostering|paving the way|serving as a testament) ...` at clause/sentence end.
     - **Missing `R01` variant** (`"more than just X"` / `"not merely X"`), tightened `R01` pattern 1 so ordinary factual negations don't trigger, and tightened `S04` so paragraphs must actually be adjacent in the same section and share multi-feature structure (not just starting with `"The"`).
     - **Windowed lexical/topic redundancy in `D02`** (compare against a sliding window of prior $W$ paragraphs rather than all-history `seen |= st`, preventing long-document false positives).
     - **Optional `[nlp]` extra (lightweight POS tagger / `spacy` or `nltk`):** add a syntactic-template repetition rule (following Shaib et al., EMNLP 2024) that flags high repetition of 4–6-tag POS sequences inside a document, plus optional local sentence-embedding paraphrase detection for `D01`/`D02` (already on your [README.md:340](../../README.md#L340) roadmap). Keep core stdlib-only!
   - *Validate:* Positive/negative unit tests + `test`-set span precision ≥75% and human FPR <5% per new rule.

#### Phase 5 — Span-Targeted De-Slop Rewriting (`--fix`) (**Medium Priority**)

9. **Add `ai-isms --fix` with closed-loop verification** ([src/ai_isms/fix.py](../../src/ai_isms/fix.py), [cli.py](../../src/ai_isms/cli.py))
   - *Add:*
     - Deterministic fixer for safe mechanical deletions/replacements (`D04` where unambiguous, `T01` lead-ins) and LLM paragraph-scoped fixer for rhetorical/lexical/rhythm findings (`R01`–`R05`, `L01`/`L06`, `S02`/`S03`).
     - Explicit refusal to invent facts for `C01`/`C03`/`C06`/`C07` (insert `[TODO: ...]` or tighten without fabricating).
     - Closed-loop verifier: re-run local `analyze()` on each edited paragraph (reject if new findings appear or targeted findings persist, max 2 attempts) + deterministic preservation check (numbers, code spans, URLs, named entities).
     - CLI modes: `--fix --diff` (default, prints unified diff), `--fix -i` (interactive hunk review), optional `--best-of N` (test-time candidate selection).
   - *Validate:* Automated test suite verifying (a) score strictly drops on `examples/formulaic.md` and `test` AI samples, (b) zero new local rules are introduced, (c) all numbers/URLs/code blocks are preserved byte-for-byte, and (d) human spot-check of meaning preservation on 20 diffs.

#### Phase 6 — Polish, Deletions & Ecosystem (**Low Priority**)

10. **Cleanups & integrations**
    - *Delete:* Remove `R06` (folded into `R01` escalation) and merge `L07` into the unified versioned lexical-pack rule (`L01`) to eliminate rule proliferation and overlap.
    - *Add:* `pr` / `changelog` profile (relaxing `S02` single-line captions, `S05` headings, `S07` list starters); SARIF output (`--sarif`) for GitHub/editor integration; update `compute_metrics` (`engine.py:124`) so `ai_vocab_per_1000` covers all active lexical packs.
    - *Validate:* CI check scanning `README.md`, unit tests for SARIF schema, and `prs.py` regression check with `-p pr`.

---

**Skipped / not checked:** I did not execute `pytest`, `benchmark/run.py`, or `benchmark/prs.py`, and I did not read `src/ai_isms/report/template.html` or the remaining 16 files in `benchmark/ai/` beyond `story-opening.md` and `blog-remote-work.md`.  
**Risk to note:** The uncommitted working-tree changes in `src/ai_isms/text.py` (adding HTML entities, checkboxes, comments, and alert markers to `doc.protected`) currently interact with `_util.py:41` (`specifics()`) to silently suppress `C01`/`C06` and inflate sentence contribution scores—fix that before committing the dirty diff.
