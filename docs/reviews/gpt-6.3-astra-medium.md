> External review by GPT-6.3 Astra (medium reasoning) via `codex exec -s read-only`, 2026-12-17, of the working tree at `deb32b9` plus uncommitted changes. Model output, kept for the record. Claims were reproduced before acting on them (one, emoji offsets in the HTML report, was already handled); see [METHODOLOGY.md](../METHODOLOGY.md#what-changed-in-this-revision).

# AI-isms Scanner — repository review

**My recommendation is to keep the deterministic, span-level linter, substantially revise the scoring model, and make human editorial judgments the primary benchmark.** The architecture is already a good foundation for an editing tool. The weakest part is the evidence connecting a detected pattern to an actual writing problem.

The recent additions are directionally promising. In particular, mining overrepresented vocabulary and testing on real pull requests are worthwhile improvements over maintaining a dictionary entirely by intuition. The PR benchmark also exposes a valuable negative result that should inform the next iteration.

I reviewed the working tree, including the uncommitted changes, regenerated example reports, and the three untracked benchmark scripts. I made no file changes.

## Executive summary

| Area | Assessment |
|---|---|
| Architecture | Good. Modular rules, stable identifiers, explicit spans, local-first execution and explainable findings are worth keeping. |
| Lexical detection | Useful for recognizable constructions. Needs empirical reference distributions, context and versioning. |
| Structural detection | Reasonable exploratory features, with insufficient genre conditioning and several arbitrary thresholds. |
| Semantic detection | The weakest local component. Vocabulary novelty and specificity are poor substitutes for information gain. |
| Scoring | Internally understandable but uncalibrated, with several sources of double counting and length bias. |
| Benchmark | Useful regression suite. Insufficient evidence of editorial accuracy. |
| New PR benchmark | Valuable distribution-shift experiment. Its labels cannot establish precision or authorship. |
| Optional LLM pass | Potentially valuable, but overly trusted by the scorer and insufficiently validated. |
| Rewriting | Start with constrained, reviewable edits and independent meaning-preservation checks. |

---

# Part 1 — Review of the current approach

## 1. What the benchmark actually demonstrates

I reran the local benchmark against the cached corpus and independently reproduced the PR experiment using its cached model and source files.

### Local benchmark

| Measurement | Human | Typical AI-style | Polished AI-style |
|---|---:|---:|---:|
| Documents | 27 | 14 | 4 |
| Median words | 830 | 211 | 206.5 |
| Median score | 2.9 | 21.25 | 0 |
| Documents with any finding | **26/27** | 13/14 | 1/4 |
| Total findings | 68 | 154 | 1 |
| Documents scoring ≥12 | 1/27 | 11/14 | 0/4 |
| Documents triggering L07 | 0 | 0 | 0 |

The reported human-versus-typical AUC reproduces at **0.902**.

The most important observation is that **96% of the human documents receive a warning**, despite 96% receiving a Clean grade.

That does not establish a 96% false-positive rate. Human writing can contain genuine problems. It does undermine the claim that ordinary human writing rarely triggers the rules in `README.md:207`.

The distinction matters because the primary product is the individual warning.

The cached human corpus contains 17,008 words and receives approximately **4 findings per 1,000 words**. Whether that is an acceptable editing burden depends on how many of those findings an editor would endorse.

### PR benchmark

I reproduced the following results from the untracked `benchmark/prs.py` implementation.

| Group | Sampled | Graded | Median | Score ≥12 |
|---|---:|---:|---:|---:|
| January 2025 | 300 | 199 | 3.5 | 9% |
| October 2026, all | 300 | 283 | 1.3 | 1% |
| October 2026, Claude-style cluster | 300 | 295 | 1.2 | 1% |
| October 2026, other clusters | 300 | 282 | 1.2 | 2% |

The more revealing AUC measurements are:

| Comparison | AUC |
|---|---:|
| Late Claude-style vs early | 0.325 |
| Late Claude-style vs late other | **0.490** |
| Late other vs early | 0.335 |
| Late all vs early | 0.337 |

The scanner distinguishes the two periods more strongly than it distinguishes the vocabulary-defined groups within the later period.

That is evidence of **domain and temporal sensitivity**. It is also entirely plausible that some recent PR descriptions genuinely have fewer editorial problems.

I would resist tuning the overall score until the Claude-style group scores higher. Doing so would quietly change the optimization target from writing quality to resemblance to a particular model.

---

## 2. Detection methodology

### 2.1 Pattern recognition frequently becomes an unsupported semantic judgment

Many rules correctly identify a surface construction, then assert something much stronger about its function.

| Rule | What the implementation detects | What the warning claims | Location |
|---|---|---|---|
| R01 | Particular contrast constructions | Artificial correction of a strawman | `rules/rhetoric.py:22–73` |
| R02 | A short question followed by a statement | Manufactured question-answer hook | `rules/rhetoric.py:91–122` |
| R05 | Short closing sentence or matching opener | Dramatic conclusion without meaning | `rules/rhetoric.py:194–207` |
| C03 | Sweeping-claim vocabulary and sentence-local detail | Unsupported claim | `rules/emptiness.py:95–109` |
| C05 | Significance vocabulary | Manufactured significance | `rules/emptiness.py:136–144` |
| T01 | Praise or validation phrase | Unsolicited validation | `rules/tone.py:18–30` |
| T05 | Particular qualifying constructions | False balance or unwarranted uncertainty | `rules/tone.py:104–124` |

For example:

> The failure was not caused by the database. It was caused by the connection pool.

This is a useful diagnostic correction. R01 cannot determine whether someone actually proposed the first explanation.

Similarly:

> It was a seismic event.

I verified that this triggers C05, because `seismic` is listed as manufactured significance in `lexicon.py:215–222`.

There is no check for its literal geological meaning.

**Recommendation:** distinguish the observed construction from its possible editorial consequence.

A better R01 message would be:

> Contrast construction. Used four times in this section. Check whether each correction addresses a plausible misunderstanding.

A weaker isolated match should generally be informational. Escalation should depend on repeated use, context or evidence of redundancy.

### 2.2 The original vocabulary list lacks an empirical definition

`src/ai_isms/lexicon.py:45–62` calls its vocabulary strongly overrepresented in LLM output. The repository contains no corresponding reference counts, source corpus, models, dates, confidence intervals or inclusion criteria.

The list combines several phenomena:

- Recognizable chatbot vocabulary, such as *delve*.
- Generic marketing language, such as *seamless*.
- Ordinary technical language, such as *optimize* and *robust*.
- Academic discourse markers, such as *moreover*.
- Legitimate subject-specific language, such as *ecosystem*.

L01's clustering requirement is a sensible mitigation. However, `rules/lexical.py:29–53` treats three distinct surface forms in 150 words as equivalent evidence regardless of their background frequency.

It also counts inflections separately. A document using *delve*, *delves* and *delving* can satisfy the distinct-term requirement.

The window is greedy. Once a cluster is found, scanning jumps past the entire group, potentially missing overlapping concentrations.

The documentation makes a broader claim than the implementation warrants. `README.md:179` says single words are never penalized independently. That is true of L01 and L07 under their defaults, but C03, C05, L06 and other rules can flag individual words.

### 2.3 The new L07 rule improves provenance but introduces substantial methodological problems

The uncommitted `AI_VOCAB_2026` dictionary in `lexicon.py:64–94` is a useful experiment. The recorded lift values are a meaningful improvement over an unexplained list.

I would keep the data and change how it is used.

#### The reference population is too narrow

These weights describe a vocabulary cluster within GitHub PR descriptions. They do not establish equivalent overrepresentation in essays, fiction, marketing, academic writing or general conversation.

Terms such as *premise*, *falsified*, *empirically*, *orthogonal*, *latent*, *hazard* and *refuted* have perfectly ordinary disciplinary uses.

The wording “Recent-Claude vocabulary” also gives the finding an authorship-adjacent interpretation that the underlying evidence cannot support.

#### The density calculation penalizes longer documents

At `rules/lexical.py:183–195`:

```python
per1k = 1000 * len(distinct) / max(doc.word_count, 1)
```

This divides the number of **unique vocabulary types** by document length. Vocabulary types generally grow sublinearly with document length.

With the current thresholds:

| Document length | Minimum distinct L07 terms required |
|---:|---:|
| 100 words | 3 |
| 750 words | 3 |
| 751 words | 4 |
| 2,000 words | 8 |
| 10,000 words | 40 |

Repeating the same obviously formulaic phrase throughout a document can eventually cause the warning to disappear.

The new test at `tests/test_rules.py:66–70` explicitly codifies dilution as expected behavior. I would test whether the **local cluster survives** when unrelated material is appended.

#### The confidence calculation lacks statistical justification

```python
weight = sum(math.log(AI_VOCAB_2026[w]) for w in distinct) / math.log(10)
confidence = min(0.9, 0.35 + 0.08 * weight)
```

Summing log-lifts resembles a likelihood-ratio calculation, but the implementation lacks the assumptions and normalization needed for that interpretation.

The terms are correlated. The original population was selected by vocabulary. The confidence transformation is arbitrary. More importantly, the lift estimates concern vocabulary membership, while the desired target is whether the wording warrants revision.

**Recommendation:** ship L07 as an experimental, preferably opt-in vocabulary profile until it has independent editorial evaluation. Use local windows, normalized term families and genre-specific reference rates.

Also, none of the 45 main benchmark documents triggers L07. The main benchmark currently provides almost no evidence about this new rule.

### 2.4 Semantic emptiness is conflated with vocabulary novelty

The most consequential code is `engine.py:59–95`, especially:

```python
novelty = len(st - seen) / len(st) if st else 0.0
```

The set `seen` accumulates across the whole document.

This assumes that introducing new vocabulary is evidence of introducing new information.

Consider:

> The server must accept signed requests.  
> The server must not accept signed requests.

These statements make contradictory claims using nearly identical vocabulary.

I verified that the scanner produces:

- D01 with confidence **0.90**.
- A contribution rating of **0** for the second sentence.
- A suggestion to delete one of the sentences.

The problem is compounded by `text.py:58–101`, which removes negations, modal verbs and short tokens before comparison.

Consequently, these distinctions may disappear:

- Must versus may.
- Can versus cannot.
- Allowed versus prohibited, when expressed through negation.
- Changes in short identifiers or numerical values.

The same issue affects D02 at `rules/redundancy.py:82–101`, which progressively considers previously used vocabulary recycled.

Technical documentation is particularly vulnerable. Consistently naming the same concept is frequently desirable.

A related issue is position bias. A sentence near the end of a long document has fewer opportunities to introduce new stems than an otherwise identical sentence at the beginning.

**Recommendation:** retain lexical similarity as a candidate generator. Require stronger evidence before asserting redundancy, assigning zero contribution or recommending deletion.

### 2.5 Specificity measures visible tokens, not supporting evidence

`rules/_util.py:32–50` treats the following as specificity signals:

- Digits.
- Quotes.
- Example phrases.
- Acronyms and identifiers.
- Protected regions.
- Certain capitalized words.

This is simple and explainable but easy to fool.

A meaningless percentage, arbitrary quotation or irrelevant acronym can suppress an emptiness warning. A clear explanation of causality without proper nouns or figures may receive no specificity credit.

The detector counts individual digits up to two. A single four-digit year can therefore provide two numeric signals.

C03 is particularly misleading. Its description refers to support in the surrounding text, but the implementation only checks the matching sentence and emits a finding even when it detects supporting detail (`rules/emptiness.py:95–109`).

C06 similarly filters out headings, lists and other material before constructing consecutive runs (`rules/emptiness.py:153–177`). This can join unrelated sections across real structural boundaries.

I would rename the underlying metric to **concrete-detail indicators** and stop treating it as a measure of factual support.

### 2.6 Rhythm and formatting depend heavily on genre

The structural features are reasonable candidates for profiling. Their current thresholds lack reference distributions.

Examples include:

- S01 requiring at least three dashes and more than three per 250 words.
- S03 using a sentence-length coefficient of variation below 0.35.
- S04 using paragraph length and first-word signatures.
- S05 treating frequent headings in short documents as excessive.
- S07 requiring three matching starters within five sentences.

See `rules/structure.py:24–34,89–110,119–158,167–189,225–256`.

Several issues follow:

1. S03 excludes sentences shorter than three words, so the variability being measured differs from the reader's experienced rhythm.
2. S04 filters paragraphs before identifying consecutive runs, potentially treating separated paragraphs as adjacent.
3. S07 groups all flagged occurrences by starter across the document, so several independent clusters can generate one finding.
4. S01 counts spaced en dashes and double hyphens alongside em dashes, which mixes different punctuation conventions.
5. Structural repetition in checklists, specifications, instructions and parallel arguments is often functional.

The uncommitted S07 change correctly avoids treating version-number starters as stylistic repetition. The checklist test at `tests/test_rules.py:73–77` still expects repeated checklist pronouns to trigger S07. That may be a useful observation, but its editorial value is doubtful in a PR template.

### 2.7 Genre profiles are hand-tuned and sometimes ineffective

`profiles.py:9–46` defines sensible genre categories, but applies floating-point multipliers to integer severity values through `engine.py:186–194`.

This produces surprising behavior:

| Base severity | Multiplier | Result |
|---:|---:|---:|
| 1 | 0.6 | 1 |
| 2 | 1.2 | 2 |
| 3 | 1.1 | 3 |
| 4 | 1.2 | 5 |

Some intended adjustments do nothing. Others cause large jumps in scoring points.

There is also a discontinuity at a multiplier of 0.6. Below this value, confidence is additionally reduced by 20%.

Genre affects how useful a warning is. It should not generally change confidence that a regex matched.

I would separate:

- **Pattern evidence** — what was observed.
- **Editorial severity** — how consequential it appears in context.
- **Expected usefulness** — how often editors endorse this finding for this genre.
- **Profile policy** — display, suppress or escalate.

---

## 3. Scoring and aggregation

### 3.1 The published score formula is incomplete

`README.md:183` describes severity, confidence, overlap, length and exponential saturation.

The actual implementation adds a substantial extra penalty in `scoring.py:50–52`:

```python
pts["semantic_emptiness"] += 12.0 * zero_share * (1.0 if llm else 0.5)
```

This contribution is not represented as a finding and does not appear in `top_rules`.

I reproduced a particularly confusing case:

```python
analyze(
    "The server must accept signed requests. " * 20,
    only=["S01"],
)
```

Result:

- Zero findings.
- Overall score **15.3**.
- Light band.

The user requested only the em-dash rule. The score still penalizes repetition through the contribution estimator.

This breaks the intuitive meaning of `--only`, makes score attribution incomplete and allows scores to rise without any accompanying warning.

I also ran a simple ablation on the main benchmark, removing only this hidden contribution penalty.

| Configuration | AUC | Human median | Typical median | Typical ≥12 |
|---|---:|---:|---:|---:|
| Current | 0.902 | 2.9 | 21.25 | 11/14 |
| Without contribution penalty | 0.901 | 1.4 | 20.45 | 11/14 |

This is a small development set, but it offers little evidence that the extra penalty provides useful discrimination.

**I would remove it from the default score immediately**, retaining contribution as an exploratory report metric.

### 3.2 Length normalization is inconsistent

`scoring.py:35–39` applies:

```python
if f.scope == "document":
    return base * 1.2
return base / max(words / 100.0, 1.0)
```

Three different concepts are being combined:

- The number of findings.
- The amount of text affected.
- The frequency of the underlying phenomenon.

A single local finding becomes progressively less consequential as unrelated text is added. A document-wide finding retains a fixed 1.2 multiplier regardless of length.

Meanwhile, several rules already normalize by document length internally. Others rely on raw event counts.

This creates inconsistent penalties across rules. For example, an S03 finding may switch from a document-level finding to several local paragraph findings after a relatively small text change, producing a large scoring change unrelated to editorial impact.

The 80-word grading boundary is also unsupported by evidence. It is reasonable to abstain on short texts, but reliability should depend on the feature being estimated.

A five-word document can contain an unmistakable verbose phrase. A 100-word document cannot reliably establish an author's paragraph rhythm.

### 3.3 Scoring double-counts correlated signals

The consolidation logic in `engine.py:31–56` is a useful heuristic, but:

- It excludes document and section findings.
- It excludes some long spans from being downweighted.
- It ignores same-rule overlaps.
- It orders by `severity × confidence`, while scoring uses nonlinear severity points.
- Already downweighted findings can themselves downweight later findings.
- Its overlap measure is asymmetric.

A repeated rhetorical contrast can contribute through R01 and R06. A three-fragment slogan can contribute through R03, S02 and the contribution estimator. D01 can contribute directly, and again through a zero-rated sentence.

The fixed 35% residual weight has no empirical basis.

A better model would group evidence describing the same editing opportunity. One underlying problem could have several explanations and one score contribution.

### 3.4 The fixed weighted average produces unintuitive limits

`models.py:10–41` assigns:

- 30% semantic emptiness.
- 20% repetition.
- 15% rhetoric.
- 15% structure.
- 10% vocabulary.
- 10% tone.

Since each dimension saturates at 100, vocabulary alone can contribute at most ten points. A document saturated with vocabulary problems can remain Clean if other dimensions contribute nothing.

Similarly, two documents with quite different editorial needs can receive identical overall scores.

The current benchmark contains no local result above 38.9, despite having deliberately exaggerated samples. The Heavy and Saturated bands are therefore essentially unvalidated.

I would keep the dimension scores visible and treat the overall number as an experimental summary until it predicts editor-rated revision burden.

### 3.5 Confidence is currently a heuristic weight

Finding confidence is generally assigned using constants or threshold-distance formulas, such as:

- `rules/lexical.py:46`
- `rules/rhetoric.py:69`
- `rules/structure.py:100`
- `rules/emptiness.py:52`
- `rules/redundancy.py:67`

There is no labeled data establishing that findings assigned 0.8 are correct approximately 80% of the time.

Furthermore:

- LLM confirmation raises confidence to at least 0.85 (`engine.py:217–221`).
- Document confidence becomes high for sufficiently long text whenever the LLM pass reports success (`scoring.py:76`).

The current confidence values conflate match strength, pattern frequency, genre suitability and editorial correctness.

I would label these values **heuristic strength** until calibration exists.

---

## 4. Benchmark validity

### 4.1 The main benchmark measures recognizability

`benchmark/README.md:17–29,70–76` describes the composition honestly.

The typical samples were written by Claude to imitate recognizable AI writing. The polished samples were written to avoid recognizable tells.

This is useful for checking whether the scanner recognizes its intended patterns. It is a weak test of generalization.

There are several confounds:

- The AI-style examples share a generator and construction objective.
- The human corpus includes historical literary prose.
- Genres and topics are unevenly distributed.
- Some genres occur only on the AI-style side.
- The human corpus is substantially longer.
- Formatting conventions differ.
- The selected polished examples are deliberately easy negative cases.

The AUC implementation in `benchmark/run.py:54–59` is mathematically reasonable. The problem is the target it is evaluating.

It answers:

> How often does a deliberately constructed typical AI-style sample score above one of these selected human documents?

It does not answer:

> How often would an editor agree with an individual finding?

Nor does it measure whether the tool improves drafts.

### 4.2 Length matching does not actually match lengths

`benchmark/run.py:42–50` retains complete paragraphs until reaching the requested size.

With `--truncate 250`, I measured:

| Group | Minimum | Median | Maximum |
|---|---:|---:|---:|
| Human | 166 | 269 | **903** |
| Typical AI-style | 145 | 211 | 275 |

The Rust ownership sample remains 903 words. Several other human samples exceed 400 words.

The truncated AUC reproduces at 0.898, but this is not a persuasive length-controlled result.

Use fixed-size contiguous windows, matched length buckets, multiple windows per long document and source-level grouping for uncertainty estimates.

### 4.3 Circularity and contamination

The repository explicitly recommends adding phrases to cover identified benchmark misses (`README.md:337`).

This is reasonable during development. However, once those examples influence rule selection, they become development data.

Splitting the existing corpus after inspecting all its errors will provide only limited protection against leakage. The examples have already informed the development process.

Additional concerns:

- Wikipedia and Rust documentation are mutable.
- `benchmark/fetch.py:207–211` warns about changed hashes but permits continuing.
- `benchmark/run.py:37–51` does not enforce source identity.
- `benchmark/run.py:292–308` joins prior results using sample IDs without validating content hashes or configurations.
- Well-known public texts may be present in an LLM evaluator's training data. Actual memorization is unknown.

I would permanently designate the current set as **development and regression data** and collect a genuinely unseen evaluation set.

### 4.4 The PR experiment contains selection leakage

The new `benchmark/loadbearing.py:111–124` computes a vocabulary-based mixture-component posterior.

The new `benchmark/prs.py:189–202` selects extreme values of this posterior.

L07 uses vocabulary derived from the same external analysis.

Testing whether L07 fires more frequently in the selected cluster therefore contains a circular relationship. The classifier has already selected examples using language evidence related to the feature being tested.

`benchmark/README.md:98` recognizes this. However, describing the rule as precise at line 110 goes beyond the available evidence.

A 9% firing rate on one cluster and 0% on the early corpus establishes neither editorial precision nor reliable model attribution.

The comparison of early versus late-all is less circular, but remains confounded by changes in:

- Repository composition.
- PR automation.
- Templates.
- Markdown conventions.
- Types of changes submitted.
- Human writing habits.
- Available writing assistants.

`README.md:215` should also avoid asserting that the descriptions are verified model output. The repository has proxy labels.

### 4.5 PR sampling has additional measurement problems

The following are concrete implementation issues in `benchmark/prs.py`.

| Location | Problem |
|---|---|
| `94–117` | Eligibility uses whitespace-split words, while grading uses parsed prose words. |
| `110–114` | Deduplication and author caps are applied before minimum-length eligibility. Short descriptions can consume author slots. |
| `104–110` | Boilerplate is learned separately for each period, introducing different preprocessing conditions. |
| `110` | A `frozenset` of tokens ignores order and frequency, potentially collapsing distinct descriptions. |
| `133–138` | Raw em-dash occurrences are divided by a masked prose word count. |
| `144` | Ungraded documents silently disappear from statistical groups. |
| `193–201` | An unavailable posterior becomes zero and can enter the other-style group. |
| `197–202` | Late-all and the conditional late groups are sampled from overlapping pools. |

The eligibility problem is substantial. Only **66% of early samples** receive a grade, compared with **98% of late Claude-style samples**.

I also confirmed that the sampled late-all group shares 13 descriptions with late-Claude and 22 with late-other. This is acceptable for descriptive subgroup analysis if accounted for, but these samples cannot be treated as independent.

Use the same parser for eligibility, filtering and measurement. Report attrition at every stage.

### 4.6 The new mining script is a candidate generator, not a statistical lexicon builder

`benchmark/mine.py:46–59` computes:

\[
\mathrm{lift}(w)=
\frac{c_A(w)/N_A}
{(c_H(w)+f/2)/N_H}
\]

Some smoothing is useful, but this particular estimator has limitations:

- Asymmetric smoothing.
- No uncertainty estimates.
- No correction for searching a large vocabulary.
- No adjustment for topic.
- No genre conditioning.
- The minimum source count is pooled across both populations.
- A prolific source can still dominate token counts.
- The main corpus treats separate documents by the same generator as independent sources.

I ran the default mining command. Its highest-ranked candidates included:

| Term | Estimated lift |
|---|---:|
| technology | 59.7× |
| build | 22.4× |
| create | 22.4× |
| learning | 22.4× |
| digital | 18.6× |

This is a good demonstration of topic leakage. The benchmark's AI-style samples discuss technology and work disproportionately often.

There are two additional technical problems:

- `mine.py:36–43` uses a different tokenizer from the scanner and includes code, URLs and formatting content.
- `mine.py:62–69` joins documents before counting phrases. A word ending one document and a word starting the next can form a nonexistent phrase.

The statement in `benchmark/README.md:123` that any term found in human writing is a candidate for removal is also too aggressive. Almost every useful natural-language marker will occur in legitimate human writing.

The relevant quantities are **relative frequency, contextual meaning, and editorial usefulness**.

### 4.7 Missing metrics

The current benchmark reports document scores, AUC, threshold exceedance and aggregate rule rates (`benchmark/run.py:215–267`).

I would add the following before making stronger performance claims.

| Metric | Question answered |
|---|---|
| Per-rule precision | How many warnings would editors endorse? |
| Per-rule recall | How many annotated problems does each rule find? |
| Span overlap | Does the tool highlight the right words? |
| Suggestion acceptance | Would the proposed action improve the passage? |
| False alerts per 1,000 words | How much unnecessary review work does it create? |
| Clean-document false-positive rate | How often does independently approved prose receive a substantive warning? |
| Calibration error | Do confidence estimates correspond to observed correctness? |
| Draft-pair ranking | Does the tool prefer the better revision? |
| Genre-specific performance | Which profiles actually improve results? |
| Subgroup performance | Does the tool disproportionately penalize particular writing populations? |

The benchmark's human-side breakdown illustrates why more data is needed.

| Genre | Human documents | Any finding | Score ≥12 |
|---|---:|---:|---:|
| Academic | 4 | 4 | 0 |
| Creative | 4 | 4 | 0 |
| Essay | 5 | 5 | 0 |
| Q&A | 6 | 5 | 1 |
| Reddit | 5 | 5 | 0 |
| Technical | 3 | 3 | 0 |

There is no meaningful direct evaluation of non-native English writers, translated prose, contemporary professional emails, or human marketing and cover-letter writing.

Even if all human samples were independently judged clean, observing one threshold exceedance in 27 documents gives a very wide approximate 95% Wilson interval of **0.7%–18.3%**.

That is insufficient to establish a low false-positive rate.

---

## 5. Correctness bugs and fragile behavior

These are separate from disagreements about detection methodology.

### High priority

#### 5.1 L07 can crash on Unicode input

`lexicon.py:40–42`, `rules/lexical.py:184–192`

Python's Unicode case-insensitive regex matching accepts certain characters whose lowercase representation is different from the dictionary key.

I reproduced:

```python
analyze("The premıse is quietly falsified.")
```

The word contains a dotless `ı`.

Result:

```text
KeyError: 'premıse'
```

The regex accepts the match, then the dictionary lookup fails.

Use a canonical match-to-entry mapping or explicitly define the supported case-folding behavior.

#### 5.2 Markdown masking can delete the remainder of a document

`text.py:25,204–211`

The new HTML comment masking runs before inline-code masking. An unmatched comment marker extends through the end of the input.

I reproduced:

```text
Use `<!--` here. Great question!
```

The parser counted one word and suppressed the rest.

A documentation page explaining HTML comment syntax can therefore lose most of its content.

Protected-region parsing needs precedence rules that understand code boundaries.

#### 5.3 Masked content can still trigger semantic rules

`rules/emptiness.py:68–78`

C02 searches the original sentence text.

I reproduced:

```text
Use `it is what it is` here.
```

The scanner emits C02, despite the phrase being inline code.

Related raw-text access occurs in `rules/rhetoric.py:194–206` and `rules/lexical.py:72–79`.

The parser's masking guarantee in `README.md:86` is consequently too strong.

#### 5.4 Hidden Markdown can suppress real findings

`text.py:193–217`, `rules/_util.py:40–41`

Every protected region counts as concrete information. The new masking changes add HTML comments, entities, images and other invisible syntax to that collection.

I verified that this sentence triggers C01:

> Growth creates opportunities for innovation and change across the entire world of technology today.

Adding `<!-- hidden -->` between words removes the finding without changing the rendered prose.

Introduce typed protected ranges. An invisible comment should have no influence on specificity.

This also merits checking the changed `rust-book-box` baseline in `benchmark/RESULTS.md:39`. Its word count changed from 735 to 715 and its score from 3.4 to 3.0. The source contains several HTML comments.

#### 5.5 The LLM pass can bypass rule selection

`engine.py:183–215`, `llm.py:83–88,317–333`

Local rules respect `disabled` and `only`. The semantic pass receives its own fixed rule list, and its returned findings are appended without reapplying effective rule selection.

Using an in-memory fake response, I confirmed that `only=["S01"]` can produce a C03 LLM finding.

The same problem applies to disabled rules and profile suppression.

#### 5.6 A partial LLM response changes the scoring of the entire document

`llm.py:300–350`, `engine.py:210–225`, `scoring.py:50–52,62,76`

The LLM pass sets:

```python
"ok": bool(result.contributions or result.findings)
```

One finding is sufficient for the entire scoring pipeline to behave as if the semantic pass succeeded.

Consequences include:

- Doubling the contribution penalty for locally estimated sentences.
- Marking dimensions as no longer estimated.
- Assigning high document confidence.
- Combining partially reviewed and unreviewed material without clear coverage information.

I confirmed this with a fake response containing one finding and no sentence ratings.

Track coverage per sentence, finding and chunk. Score each according to its actual evidence source.

#### 5.7 Quote verification does not enforce evidence

`llm.py:167–199`, `tests/test_llm.py:90–94`

An unlocatable quote falls back to the cited sentences. This is explicitly tested.

An invented quote paired with a valid sentence ID can therefore produce a scored finding.

The search also spans the continuous interval between the earliest and latest cited sentences. Nonconsecutive citations can match an intervening, uncited sentence.

An evidence-based linter should reject these findings or retain them as visibly unverified suggestions with zero scoring weight.

#### 5.8 Original offsets are not preserved for CRLF input

`text.py:288–290`

The parser normalizes line endings before generating offsets.

I reproduced an incorrectly sliced T01 excerpt when using the original CRLF input string with the returned span.

The report's normalized text remains internally consistent, but the API example in `README.md:72` slices the original input.

Either preserve original character offsets or provide an explicit normalization map. This becomes essential before implementing automatic edits.

#### 5.9 HTML highlights can shift after emoji

`src/ai_isms/report/template.html:340,440–485`

Python string offsets count Unicode code points. JavaScript `String.slice()` uses UTF-16 code units.

An emoji outside the Basic Multilingual Plane occupies one Python character and two JavaScript code units.

Subsequent highlights can shift or split characters.

Convert offsets when rendering or use a precomputed code-point-to-UTF-16 map.

The current HTML tests in `tests/test_report.py:8–21` validate data embedding but do not exercise browser highlighting.

### Medium priority

| Issue | Evidence and consequence |
|---|---|
| Same-rule duplicate LLM findings | `engine.py:48` skips same-rule overlap checks. A local finding and an LLM finding can collect full penalties for the same issue. |
| Contributions calculated before LLM review | `engine.py:200–221` can leave dismissed local findings influencing contribution ratings when there is no replacement LLM rating. |
| LLM review IDs lack chunk isolation | `llm.py:296,334–337` accepts any known finding ID, including findings outside the current chunk. |
| Masked text is still transmitted | `llm.py:145–155` uses original sentence text and excerpts, which can contain inline code, URLs or hidden comments. Document this clearly and offer explicit redaction. |
| Inconsistent benchmark LLM rows | `benchmark/run.py:80–100` replaces score and band with LLM results while retaining local dimensions and finding counts. |
| Incorrect LLM Markdown reporting | `benchmark/run.py:139–150,304–308` can describe an LLM run as local. Saved scores are also joined by ID alone. |
| Unvalidated threshold overrides | `cli.py:17–24`, `rules/__init__.py:32–33` accept unknown or nonsensical values. Zero or negative windows can cause errors and, for some combinations, nonadvancing loops. |
| Rounding near band boundaries | `scoring.py:65–71` chooses a band before rounding the displayed overall score. A displayed 12.0 can theoretically be Clean. |
| Incomplete reproducibility metadata | `engine.py:235–243` omits effective threshold overrides. Comparing reports cannot establish that the same settings were used. |
| Quote exclusions are inconsistent | `text.py:41,167–182` only covers certain short quotation styles. Some rules bypass `Document.finditer()` entirely. |
| Misleading metric names | `engine.py:116–121` returns ordinary type-token ratio for short inputs under the MATTR name. `engine.py:124–150` measures only L01 vocabulary even after L07 was added. |
| Poor scaling on long documents | `engine.py:38–56` performs pairwise finding comparisons. `rules/_util.py:41` scans protected regions repeatedly for every sentence. |

One additional documentation issue affects automated editing. `LLM-README.md:126,168–176` encourages prioritizing findings by severity and confidence without explicitly excluding dismissed findings. The example should filter dismissed and zero-weight findings first.

### Test coverage

I ran the 48 tests outside the two optional LLM test modules. All passed.

The checkout's Python 3.14 virtual environment has a missing interpreter target. The available Python 3.13 interpreter could run the core tests but could not load the environment's compiled Python 3.14 Pydantic dependency. I reviewed both LLM test modules and used in-memory fake responses for the specific LLM behaviors above. I did not make live model calls.

The existing tests are predominantly positive examples, catalog checks and broad score comparisons:

- `tests/test_rules.py:16–46`
- `tests/test_scoring.py:13–25`
- `tests/test_benchmark.py:31–37`

They are useful, but they do not establish semantic correctness. The new benchmark scripts also need dedicated tests for sampling, preprocessing, classifier decoding and measurement consistency.

---

# Part 2 — Recommended approach

## 6. What recent research suggests measuring

There are several distinct research traditions here. Combining them carefully would make this project much stronger.

### 6.1 Human-perceived slop is multidimensional

The closest research match to this repository is **Shaib, Chakrabarty, Garcia-Olano and Wallace, _Measuring AI “Slop” in Text_** (2025, revised January 2026).

[Paper and methodology](https://arxiv.org/html/2509.19163v2)

The authors derive a taxonomy through expert interviews and collect span-level annotations over 150 news articles and 100 question-answering passages.

Their framework distinguishes:

| Dimension | Components |
|---|---|
| Information utility | Density, relevance |
| Information quality | Factuality, bias |
| Style quality | Repetition, templatedness, coherence, fluency, verbosity, word complexity, tone |

There are two particularly important findings for this project.

First, agreement on binary slop judgments was weak. The authors report pairwise Cohen's κ values ranging from −0.15 to 0.29, alongside prevalence-aware agreement measures.

Second, automated metrics and reasoning models struggle with some of the properties people care about, including relevance and coherence.

This supports keeping the scanner's multidimensional approach while being cautious about its aggregate score.

The authors reference an annotation repository. The [linked GitHub repository](https://github.com/cshaib/slop) I could inspect still displayed a coming-soon notice. I verified the paper and methodology, but could not establish that a reusable annotation download is currently available there.

I would adopt the taxonomy as an annotation starting point and build a smaller, application-specific corpus regardless.

### 6.2 Excess vocabulary is a sound corpus-level technique

Kobak et al., **_Delving into LLM-assisted writing in biomedical publications through excess vocabulary_**, published in *Science Advances* in 2025, examine unusual increases in vocabulary usage across large biomedical corpora.

[Full paper](https://pmc.ncbi.nlm.nih.gov/articles/PMC12219543/)

This is a stronger methodological foundation for L01 than collecting commonly mocked words.

The transferable idea is to estimate how much a term's observed rate exceeds a well-matched expected rate, including its historical trajectory.

The limitation is equally important. A term's aggregate rise in a corpus does not establish that its use in a particular sentence is poor writing.

The scanner should expose these as distinct levels of evidence.

### 6.3 Model-specific overrepresentation and Antislop

Paech, Roush, Goldfeder and Shwartz-Ziv, **_Antislop: A Comprehensive Framework for Identifying and Eliminating Repetitive Patterns in Language Models_**, published at ICLR 2026, is directly relevant.

[ICLR proceedings](https://proceedings.iclr.cc/paper_files/paper/2026/hash/467746c8e15fbfca34dcf23be9ef9229-Abstract-Conference.html) · [Detailed paper](https://arxiv.org/html/2510.15061v1) · [Implementation](https://github.com/sam-paech/auto-antislop)

The work includes:

- Model-specific lexical profiling.
- Overrepresented words and multiword patterns relative to human baselines.
- Regex-based constructions.
- Backtracking during sampling.
- Final Token Preference Optimization, or FTPO.

The researchers find unusually large overrepresentation for some patterns, particularly in creative writing, and substantial differences between model families.

This supports moving from a universal list of AI vocabulary toward **versioned, empirically derived pattern inventories**.

It also supports genre-specific phrase detection. A creative-writing cliché, a software-engineering cliché and an assistant-response cliché usually require different reference populations.

### 6.4 Syntactic templates survive vocabulary changes

Shaib et al., **_Detection and Measurement of Syntactic Templates in Generated Text_**, EMNLP 2024, investigate repeated part-of-speech sequences as a feature of generated language.

[ACL Anthology](https://aclanthology.org/2024.emnlp-main.368/)

This is especially relevant as conspicuous lexical markers become less fashionable.

Consider:

> By improving visibility, teams can identify risks earlier.  
> By reducing friction, developers can release changes faster.  
> By increasing automation, organizations can improve efficiency.

The vocabulary changes but the syntactic construction repeats.

Current S07 might detect the common first word. It will miss many variants that use different surface openings while preserving the same grammatical structure.

An optional POS-based module could detect:

- Repeated participial openings.
- Repeated subordinate-clause structures.
- Repeated grammatical sequences.
- Repeated clause-ending constructions.
- Paragraphs built around the same rhetorical progression.

Such patterns should be measured relative to genre expectations and compared with ordinary human parallelism.

### 6.5 Recent multidomain benchmarking cautions against composite scores

Roongta, Gaddipati and Huynh's **_SlopBench: How Well Can We Rank Language Models by Slop?_** (September 2026 preprint) is unusually relevant.

[Paper](https://arxiv.org/html/2609.33905v1)

It examines 19,928 outputs from 18 models over 112 tasks and four domains. Its measurements include:

- Deviation from requested length.
- Repetition of openings across generations.
- Paragraph rhythm.
- Fixed lexical constructions.

The authors find that model rankings change materially with domain and metric weights. Their additional human-preference and lexical-diversity checks do not establish a reliable complete ranking.

This is a useful precedent for reporting multiple interpretable measurements alongside uncertainty and sensitivity analysis.

It also illustrates something the scanner currently conflates. Repetition **within one document** and repetition **across a model's outputs** are different phenomena.

A phrase might occur only once in a document but appear in 40% of outputs to unrelated prompts. A single-document scanner needs external corpus statistics to identify that behavior.

### 6.6 Lexical diversity deserves a supporting role

Keep MATTR as a diagnostic. Consider adding:

- Moving-window type-token ratio with a documented fixed window.
- HD-D or MTLD for additional length-aware lexical diversity measurements.
- Repeated bigram, trigram and four-gram coverage.
- Content-word repetition relative to section length.
- Sentence-opener diversity.
- Distributional similarity between neighboring paragraphs.

Do not assume that higher diversity means better prose.

A technical specification deliberately repeats consistent terms. An overly decorative paragraph can achieve high lexical diversity while conveying little information.

The SlopBench results are another reason to avoid treating diversity as a monotonic quality signal.

### 6.7 Perplexity and burstiness are poor default linting signals

I would avoid adding perplexity to the core score.

Perplexity depends on:

- The reference model and its tokenizer.
- Domain familiarity.
- Model training data.
- Generation settings.
- Editing and translation.
- The predictability of the task.

Predictable language can be excellent. An emergency instruction, API reference or conventional scientific methods section benefits from predictable terminology.

Burstiness is similarly ambiguous. Sentence-length variation measures one aspect of rhythm, while variation in token surprisal measures something different. Neither gives an intrinsic measure of editorial quality.

The 2024 [RAID benchmark](https://aclanthology.org/2024.acl-long.674/) demonstrates the brittleness of machine-generated text detectors across models, domains, decoding conditions and transformations. Its primary target is authorship detection, so the result is indirect evidence for this project.

The earlier [Liang et al. study on non-native English writers](https://pubmed.ncbi.nlm.nih.gov/37521038/) is also important. Its findings illustrate how predictability-based detection can disproportionately penalize some writing populations.

This scanner avoids model perplexity today. That is a good decision. However, aggressive penalties for simple vocabulary, limited lexical novelty or uniform rhythm could recreate similar problems through different mechanisms.

---

## 7. How I would derive the lexicons empirically

### 7.1 Build a matched corpus

The basic experimental unit should be a **writing task**, with multiple possible realizations.

For example:

| Task | Reference material |
|---|---|
| Explain caching | Human explanation, model explanations, edited versions |
| Write a bug-fix PR | Human PR, model PR using the same change description |
| Explain a research finding | Human abstract, multiple model abstracts using the same results |
| Write customer support | Human answer, model answers to the same question |
| Write fiction | Human passage and model continuations under matched constraints |

Keep the source facts, audience, requested length and genre as comparable as possible.

A practical first research corpus might contain:

- 500–1,000 independently sourced human passages.
- Four to eight model families.
- Several model versions where available.
- Multiple generations per task.
- Default, concise, explicitly edited and “make this sound human” prompt conditions.
- Human-edited model drafts.
- Model-edited human drafts.

Those are proposed starting sizes, not measured minimum requirements.

Include both strong and weak writing from each source population.

Record provenance such as:

```json
{
  "task_id": "pr-cache-042",
  "source_type": "model",
  "model_family": "example",
  "model_version": "version-id",
  "generated_at": "2026-12-01",
  "genre": "pull_request",
  "prompt_condition": "default",
  "revision_stage": "first_draft",
  "language": "en",
  "split": "development"
}
```

For human material, retain source date, revision history where available, and consented language-background metadata when relevant.

### 7.2 Mine multiple feature types

Replace unigram-only ranking with a shared extraction pipeline.

| Feature | Example | Primary use |
|---|---|---|
| Unigram | `delve` | Historical vocabulary profiling |
| Bigram | `pivotal role` | Collocation detection |
| Trigram | `a testament to` | Phrase detection |
| Longer phrase | `voice barely above a whisper` | Creative-writing clichés |
| Skip-gram | `not just * but also` | Flexible constructions |
| Regex template | `The <noun>?` | Rhetorical hooks |
| POS sequence | Repeated grammatical frame | Syntactic templating |
| Discourse sequence | Problem → contrast → slogan | Paragraph structure |
| Cross-output frequency | Same opener across unrelated tasks | Model-family tendencies |

Use the same normalization and protected-region handling during mining and scanning.

Maintain separate surface and normalized forms so that a pattern can be located precisely in the original text.

### 7.3 Estimate effect sizes and uncertainty

For initial implementations, use a symmetric smoothed log-frequency ratio.

\[
L(w)=\log_2
\left(
\frac{(c_A(w)+\alpha_w)/(N_A+\alpha_0)}
     {(c_H(w)+\alpha_w)/(N_H+\alpha_0)}
\right)
\]

Here:

- \(c_A,c_H\) are counts in matched model and human corpora.
- \(N_A,N_H\) are comparable opportunity counts.
- \(\alpha_w\) represents a background prior.
- \(\alpha_0\) is the total prior mass.

For multiword patterns, the denominator should represent valid n-gram opportunities or another explicitly defined exposure.

Combine this with:

1. Minimum independent document and author support.
2. Minimum support across tasks.
3. Document prevalence alongside token frequency.
4. Bootstrap intervals clustered by task or source.
5. Multiple-comparison control during large-scale discovery.
6. Manual inspection of randomly sampled concordances.
7. Independent evaluation of whether the pattern merits a warning.

Use informative-prior log-odds or a hierarchical count model once the corpus is large enough. These are established statistical techniques and preferable to interpreting rare-count ratios literally.

A candidate with 25× lift based on two occurrences is generally less useful than one with 4× lift supported by hundreds of independent documents.

### 7.4 Separate model-specific, shared and universal writing problems

I would organize the resulting resources approximately as:

```text
lexicons/
  general/
    verbosity.json
    vague_language.json
  genres/
    academic.json
    creative.json
    marketing.json
    pull_request.json
  empirical/
    shared_patterns.json
    model_family_a.json
    model_family_b.json
  metadata/
    corpus_manifest.json
    extraction_config.json
```

Each empirical entry should include enough information to audit it.

```json
{
  "pattern": "load-bearing",
  "kind": "unigram",
  "genre": "pull_request",
  "human_count": 14,
  "model_count": 212,
  "human_documents": 12,
  "model_documents": 164,
  "log2_lift": 3.7,
  "status": "experimental",
  "last_evaluated": "2026-12-01"
}
```

These numbers are illustrative.

Only widely replicated patterns should enter a shared inventory. A model-specific phrase may remain interesting for research without becoming a default editing warning.

### 7.5 Treat vocabulary as time-dependent

The 2026 paper [Pelizzari, _Delving into Decline_](https://ccsenet.org/journal/index.php/ijel/article/view/0/54023) reports declines in previously elevated LLM-associated vocabulary across biomedical abstracts through June 2026.

This is evidence of changing corpus usage. It does not isolate a particular cause, such as model updates, user behavior or editorial intervention.

I would maintain:

- Quarterly or model-release-specific reference snapshots.
- Historical frequencies and confidence intervals.
- Separate human-baseline drift and model-output drift.
- A held-out recent-model evaluation.
- Deprecation criteria for outdated markers.

For example, `delve` might remain valuable for historical analysis while becoming less useful for current general-purpose scanning.

The project should be able to discover the next marker without an issue being filed specifically requesting it.

---

## 8. How I would evaluate this as a style linter

### 8.1 Annotate editorial problems independently of the scanner

Start with a pilot of approximately 150–300 documents, stratified across genres and source types.

Have two or preferably three editors independently annotate them without seeing:

- Who produced the text.
- The scanner's findings.
- Its overall score.
- The corpus label.

For each issue, collect:

```json
{
  "start": 123,
  "end": 169,
  "category": "redundancy",
  "subtype": "restated_claim",
  "severity": 2,
  "action": "consolidate",
  "revision_needed": true,
  "rationale": "Repeats the preceding sentence without adding a condition."
}
```

Allow multiple related spans, especially for repetition and contrast. A document-level issue should be annotated at document level.

Include an explicit option for legitimate stylistic use.

One important detail is to annotate the editorial category independently of existing rule IDs. Otherwise, the evaluation will inherit the scanner's existing taxonomy and overlook unimplemented problems.

### 8.2 Measure agreement before measuring model performance

Report:

- Pairwise span overlap F1.
- Per-category agreement.
- Weighted κ or ordinal Krippendorff's α for severity.
- Raw agreement and prevalence.
- A prevalence-aware measure such as Gwet's AC1 where appropriate.

Low agreement is useful information. It may indicate an unclear definition, an inherently subjective stylistic preference or a rule that should remain advisory.

### 8.3 Evaluate spans properly

Use one-to-one matching between predicted and annotated issues.

Report both exact and relaxed matching:

\[
IoU(P,G)=\frac{|P\cap G|}{|P\cup G|}
\]

For a first implementation:

- Exact boundary match.
- Token overlap with IoU ≥0.5.
- Correct category with approximate localization.
- Multi-span matching for repeated passages.
- Separate structural or document-level evaluation.

Do not permit several overlapping findings to claim credit for one annotation.

Report per-rule precision, recall and F1 with support counts. For high-impact deletion recommendations, prioritize precision.

### 8.4 Separate alert burden from false-positive rate

Publish three measurements:

1. **Any-warning rate** — proportion of documents with at least one finding.
2. **False-alert density** — rejected findings per 1,000 words.
3. **Clean-document false-positive rate** — proportion of independently approved documents receiving at least one substantive incorrect warning.

Report these by:

- Genre.
- Document length.
- Writing experience where known.
- Native and non-native English writing.
- Translation status.
- Academic discipline.
- Technical and professional context.

For ESL evaluation, use appropriately licensed learner-writing resources and consented contemporary samples. Avoid inferring language background from names or writing style.

A strong tool should tolerate a writer's consistent, uncomplicated English even when it differs from the vocabulary of professional Anglophone editors.

### 8.5 Keep separate development, calibration and test sets

I would use four evaluation resources.

| Resource | Purpose |
|---|---|
| Existing 45 samples | Regression and demonstration |
| Development corpus | Rule discovery and threshold selection |
| Calibration corpus | Confidence, severity and score calibration |
| Frozen test corpus | Final editorial performance and subgroup results |

Split by author, source document, prompt family and task.

Keep all rewrites and variants of a source within the same split.

Also maintain a temporal test set containing newer model versions and contemporary human material.

This is particularly important for the new vocabulary mining workflow. `mine.py` should default to discovery data and require explicit selection of other splits.

### 8.6 Calibrate confidence and overall scores separately

For findings, define confidence as:

\[
P(\text{editor endorses finding}\mid
\text{rule, context, evidence, genre})
\]

Start with empirical acceptance rates using partial pooling across related rules. With sufficient data, compare logistic and isotonic calibration.

Measure reliability diagrams, Brier score and calibration error on held-out data.

For the overall score, collect independent document ratings or pairwise preferences:

> Which draft requires more editorial revision for its intended audience?

Initially, I would train an interpretable, regularized model with nonnegative contributions from validated features.

Candidate features include:

- Endorsed finding density.
- Severity-weighted affected-text coverage.
- Number of distinct recurring problems.
- Repetition-cluster density.
- Maximum concentrated problem density within a section.
- Genre-normalized structural deviations.

Evaluate with:

- Spearman correlation against human ratings.
- Pairwise draft-ordering accuracy.
- Error by length and genre.
- Sensitivity to weight changes.
- Stability when unrelated clean paragraphs are appended.

Keep the existing 0–100 interface if users find it useful. Derive the bands from observed editorial burden, with a versioned scoring model.

---

## 9. De-slopping and rewriting

The best practical addition to this project would be a **targeted revision pipeline** built on its existing spans and rule IDs.

### 9.1 Start with deterministic edits

D04 already contains many potential replacements in `lexicon.py:262–313`.

Classify them according to edit safety.

| Original | Candidate | Policy |
|---|---|---|
| in order to | to | Usually safe, subject to context |
| due to the fact that | because | Usually safe |
| at this point in time | now | Review tense and context |
| make a decision | decide | Check grammatical agreement |
| each and every | each | Check intended emphasis |
| plays a crucial role in | Describe the mechanism | Requires semantic revision |
| it is worth noting that | Delete introduction | Check sentence structure |

The current dictionary mixes replacement text, alternatives and instructions such as `(cut)` and `(rephrase)`. These should become typed edit strategies.

A proposed data structure:

```python
@dataclass(frozen=True)
class Edit:
    start: int
    end: int
    original: str
    replacement: str
    rule_ids: tuple[str, ...]
    risk: str
    rationale: str
```

Require the original text to match before applying any replacement.

Resolve overlapping edits explicitly. Apply accepted edits from right to left.

### 9.2 Use a targeted LLM editor for semantic changes

I would separate the existing semantic evaluator from the rewriting model.

Suggested pipeline:

```text
Scan
  ↓
Group related findings
  ↓
Select the smallest editable passage
  ↓
Generate candidate revisions
  ↓
Verify preserved facts and constraints
  ↓
Rescan the complete document
  ↓
Present a diff and accept, reject or abstain
```

The editor should receive:

- The target passage.
- Limited neighboring context.
- Relevant definitions.
- Specific rule IDs and explanations.
- Protected spans.
- Required facts and qualifications.
- The author's intended genre and voice.

It should be permitted to return `no_change` or `needs_author_input`.

Consider:

> Our innovative platform significantly improves operational efficiency.

A bad rewrite would invent a measurement:

> Our platform reduces processing time by 30%.

A useful editor could suggest:

> Our platform improves operational efficiency.

And add:

> Specify which operation improves and provide a measured comparison if available.

An even better revision may be possible if the surrounding text already contains that information.

**Never manufacture specificity to satisfy C01 or C06.**

### 9.3 Verify meaning preservation independently

Rescanning alone is insufficient. A rewrite can remove every flagged phrase while destroying the argument.

I would implement three layers.

#### Deterministic checks

Compare protected information before and after:

- Numbers, percentages and units.
- Dates.
- Named entities.
- URLs and citations.
- Code and identifiers.
- Quoted text.
- Negations.
- Modal verbs.
- Conditions and exceptions.
- Comparatives and direction of changes.

Reject edits that change protected values without an explicitly justified transformation.

#### Semantic checks

Optionally ask a separate evaluator to compare claims bidirectionally:

- Was any original claim removed?
- Was any new claim introduced?
- Did certainty increase?
- Did a qualification disappear?
- Did causality replace correlation?
- Did the subject or responsible actor change?

A relevant recent preprint is Kaliutau's [*Same Change, Different Meaning: A Paired Audit of Epistemic Drift in LLM Rewrites*](https://arxiv.org/abs/2611.37726). It reports that broader rewriting can make planted changes in modality, frequency or precision harder for model judges to catch. The study supports explicit commitment checks, although it is recent and should not be treated as a settled general result.

#### Editorial checks

Rescan the entire document and compare:

- Targeted findings resolved.
- New findings introduced.
- Changes in unrelated dimensions.
- Change in length.
- Edit distance.
- Changes in terminology.
- Preservation of formatting.

A lower aggregate score should be supporting evidence only.

### 9.4 Prefer constrained edits over whole-document rewriting

For a CLI tool, I would make localized editing the default.

Whole-document rewriting is appropriate when:

- The argument needs restructuring.
- Paragraphs repeat the same material throughout.
- The user explicitly wants a different register.
- Local edits cannot address the underlying problem.

Its disadvantages are substantial:

- More opportunities for semantic drift.
- Greater risk of erasing individual voice.
- Larger diffs.
- Higher evaluation cost.
- More difficulty determining why a result improved.

Suggested CLI design:

```bash
ai-isms draft.md --suggest
ai-isms draft.md --suggest --only D04
ai-isms draft.md --suggest --llm --diff
ai-isms draft.md --fix-safe --diff
ai-isms before.md --compare after.md
```

Default to previewing changes. Make writing changes an explicit operation.

### 9.5 Antislop sampling and FTPO

The [Antislop paper](https://proceedings.iclr.cc/paper_files/paper/2026/hash/467746c8e15fbfca34dcf23be9ef9229-Abstract-Conference.html) provides two approaches worth distinguishing.

#### Antislop sampling

During generation:

1. Detect completion of an unwanted pattern.
2. Backtrack to the beginning of that pattern.
3. Reduce the probability of the relevant continuation.
4. Resample.

This avoids some collateral damage associated with banning every token that might begin an unwanted phrase.

It is most practical when controlling decoding directly through a local model or an inference engine with the necessary sampling access.

The current Claude SDK and CLI integration is structured around complete responses. It does not expose the decoding loop required by this technique.

For this repository, a practical approximation would be generating a small number of candidates, rescanning them and selecting the least disruptive candidate that passes meaning-preservation checks.

#### FTPO

FTPO stands for **Final Token Preference Optimization**.

The paper proposes training at the token level to suppress completion of unwanted patterns, with regularization intended to limit broader degradation.

The authors report approximately 90% reduction under their slop measurement, alongside maintained or improved performance on their evaluated tasks.

That result concerns their operational definition, models and training conditions. It does not establish a 90% reduction in human-perceived poor writing across domains.

I would consider FTPO only after the project has:

- Reliable empirical pattern inventories.
- A stable human-rated evaluation.
- Evidence that suppression improves editorial quality.
- A reason to maintain or fine-tune an open-weight model.

For a Python CLI, this is a research extension with low near-term return.

### 9.6 Test whether rewriting actually improves prose

Create a benchmark of paired revisions with these conditions:

1. Original draft.
2. Deterministic fixes only.
3. Targeted LLM edits.
4. Whole-document LLM rewrite.
5. Human-edited reference, where available.

Blind the evaluators to the method.

Measure:

- Pairwise editorial preference.
- Claim preservation.
- Introduced factual errors.
- Loss of qualifications.
- Style and voice preservation.
- Targeted-problem resolution.
- New problems introduced.
- Edit size.
- Cost and latency.

An important negative control is synonym substitution. The system should strongly prefer an informative revision over a cosmetic change that merely avoids the lexicon.

---

# 10. Prioritized refactor plan

The changes below are intended to be implemented independently and incrementally.

**Size estimates:** S is roughly a small focused change, M is several related changes with tests, and L is a larger implementation or data-collection effort.

| Priority | Size | Change | How to validate |
|---|---|---|---|
| **High** | S | Fix Unicode L07 crashes, threshold validation and CRLF offsets. | Regression tests using Unicode case variants, invalid overrides and original-source slicing. |
| **High** | M | Introduce typed protected spans and enforce consistent masking across rules. | Property tests showing that adding invisible comments cannot affect findings or specificity. Test inline comment markers inside code. |
| **High** | S | Fix D01's treatment of negation, modality, numbers and identifiers. Downgrade deletion suggestions when semantic equivalence is uncertain. | A suite of minimal sentence pairs with opposite meanings and genuine duplicates. |
| **High** | S | Remove the implicit contribution penalty from default scoring. Make `--only` and `--disable` apply to all scoring inputs. | Assert zero active findings produces zero score for graded text when no other explicit scoring feature is enabled. |
| **High** | M | Harden LLM evidence validation, rule filtering, chunk isolation and partial-success handling. | Fake responses with fabricated quotations, disabled rules, missing ratings, invalid IDs and failed chunks. |
| **High** | S | Fix HTML Unicode offsets and make effective configuration part of the report. | Browser-level tests with emoji, combining characters and multiple overlapping findings. |
| **High** | S | Reclassify the current benchmark as a development suite. Correct unsupported precision and model-output claims. | Regenerate summaries with explicit denominators, coverage and provenance. |
| **High** | M | Correct benchmark sampling, length handling, cache identity and LLM result serialization. | Golden tests for sampled IDs, eligibility, missing data, hashes, group overlap and score consistency. |
| **High** | L | Build a small independently annotated editorial benchmark. | Report agreement, span metrics, per-rule precision, false-alert density and subgroup support. |
| **Medium** | M | Replace unigram-only mining with shared tokenization, n-grams, prevalence, uncertainty estimates and corpus metadata. | Recover deliberately planted patterns and reject topic-only differences in matched controls. |
| **Medium** | M | Move L07 into a versioned experimental inventory. Implement local windows and genre-conditioned baselines. | Evaluate on unseen PRs and independently annotated academic, technical and general prose. |
| **Medium** | M | Replace greedy overlap weighting with grouped editing opportunities and explainable score attribution. | Assert that duplicate evidence does not create multiple independent penalties. |
| **Medium** | M | Introduce rule-specific applicability and a PR profile derived from annotated examples. | Compare precision and warning burden against `technical`, holding the evaluation data fixed. |
| **Medium** | M | Add calibration and sensitivity analysis for confidence and overall scores. | Held-out reliability plots, Brier score, draft-pair accuracy and weight perturbation tests. |
| **Medium** | M | Add deterministic suggested edits and unified diff output. | Golden before-and-after tests, idempotence, protected-span preservation and formatting checks. |
| **Medium** | L | Add constrained LLM rewriting with preservation checks and an abstention option. | Blind paired editorial evaluation and planted semantic-drift tests. |
| **Low** | M | Add optional POS-template detection and section-level stylistic features. | Incremental held-out precision and recall improvements over existing structural rules. |
| **Low** | M | Add optional embedding-based paraphrase retrieval. | Evaluate candidate recall and false matches on contradictions, related concepts and legitimate terminology reuse. |
| **Low** | L | Integrate generation-time Antislop sampling for supported local models. | Compare human preference, pattern suppression, latency and unintended vocabulary suppression. |
| **Low** | L | Investigate FTPO or other preference fine-tuning. | Independent multi-domain evaluation against simpler candidate-selection and editing baselines. |

## 11. Suggested repository structure

I would preserve the current package and introduce new modules only where the responsibilities are becoming mixed.

```text
src/ai_isms/
    engine.py
    models.py
    text.py
    profiles.py
    scoring.py
    llm.py

    rules/
        lexical.py
        rhetoric.py
        structure.py
        emptiness.py
        redundancy.py
        tone.py

    lexicons/
        general.json
        empirical.json
        genres/
        experimental/

    evidence.py
    calibration.py

    editing/
        edits.py
        deterministic.py
        semantic.py
        verification.py
        diff.py

benchmark/
    regression/
    annotations/
    manifests/

    run.py
    mine.py
    prs.py
    loadbearing.py
    evaluate_spans.py
    evaluate_calibration.py
    evaluate_rewrites.py
```

The existing standard-library-only core is worth preserving. POS tagging, embeddings, model inference and research dependencies can remain optional extras.

## 12. What I would keep, change and delete

### Keep

- The style-linter positioning.
- Stable rule identifiers.
- Span-level findings.
- The six existing dimensions as an initial user-facing taxonomy.
- The deterministic local pipeline.
- Context profiles.
- The interactive HTML report.
- Optional semantic review.
- The new empirical mining and PR experimentation infrastructure.
- Ungraded short documents, pending better reliability estimates.

### Change

- Treat lexical markers as evidence requiring context.
- Make semantic proxies explicitly provisional.
- Evaluate editing opportunities independently of text origin.
- Replace confidence constants with calibrated acceptance estimates when enough data exists.
- Separate document-wide diagnostics from individual warnings.
- Make every score contribution attributable and reproducible.
- Make lexical inventories versioned and auditable.
- Present LLM coverage and evidence quality explicitly.

### Delete or retire from the default path

- The hidden zero-contribution score bonus.
- The assumption that adding a new content word implies new information.
- The assumption that protected content always adds specificity.
- The global confidence boost triggered by any successful LLM result.
- Scored LLM findings without verified supporting evidence.
- Universal application of PR-specific vocabulary weights.
- Human-versus-AI AUC as the principal success criterion.
- Any future CI gate justified solely by authorship-style score separation.

---

## Final assessment

The repository has a stronger foundation as a **transparent editorial diagnostics tool** than as a statistical classifier.

Its most valuable property is that users can inspect an individual warning, understand what triggered it and decide whether to revise the passage. That property remains useful as model vocabulary changes.

The next major improvement should come from measuring which warnings editors actually endorse.

If I were choosing the next three development milestones, I would prioritize:

1. **Correctness and trust** — fix masking, offsets, semantic contradictions, hidden scoring and LLM evidence handling.
2. **Measurement** — collect independent span-level editor annotations and build a reproducible evaluation harness.
3. **Revision** — implement conservative suggested edits, followed by targeted rewriting with explicit meaning-preservation checks.

I would postpone expanding the phrase lists substantially until the second milestone. The existing benchmark already shows that the scanner can recognize deliberately formulaic writing. The more valuable unanswered question is whether acting on its advice reliably makes writing better.