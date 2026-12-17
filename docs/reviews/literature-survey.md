> Literature survey compiled 2026-12-17 by a Claude research agent (web search and reading of the papers). Sources marked **[search-only]** were seen only in search listings. 2026 items were checked on their arXiv abstract pages but most are unreviewed preprints with small samples.

# How recent research measures, mines, evaluates and removes LLM "slop"

## 1. Characterising and measuring slop

- **Measuring AI "Slop" in Text** (Shaib, Chakrabarty, Garcia-Olano, Wallace; [arXiv 2509.19163](https://arxiv.org/abs/2509.19163)).
  - *Taxonomy and labels:* built from interviews with 19 experts, in three themes:
    - Information Utility: density, relevance.
    - Information Quality: factuality, bias.
    - Style Quality: repetition, templatedness, coherence, fluency, verbosity, word complexity, tone.
    - Three copy-editors then made span-level annotations of news articles and MS MARCO answers; about 34% of the articles were judged slop.
  - *Agreement between annotators:*
    - Pairwise span precision was 0.65–0.80.
    - On the binary slop label, Cohen's κ ranged from −0.15 to 0.29 and Gwet's AC1 from 0.12 to 0.42. κ is low partly because slop is rare in the data.
  - *Automatic metrics:*
    - A linear model over compression ratio (words and POS), templates-per-token, Gunning-Fog, length and subjectivity reached AUPRC 0.52–0.55, about twice the prevalence.
    - Zero-shot GPT-5 reached κ ≈ 0.01. A fine-tuned Qwen-7B reached span F1 of about 0.26.
- **Detection and Measurement of Syntactic Templates in Generated Text** (Shaib, Elazar, Li, Wallace; EMNLP 2024; [arXiv 2407.00211](https://arxiv.org/abs/2407.00211)).
  - *Method:* a template is a frequent POS n-gram with n = 4–8. Metrics are CR-POS, template rate and templates-per-token.
  - *Prevalence:* about 95% of model summaries contain a 6-gram template, against 46% of human references.
  - *Origin:* about 75% of OLMo's templates appear in its pretraining data, and templates survive preference tuning.
  - *Use:* the authors say explicitly that this is not a detection method.
- **Antislop** (Paech, Roush, Goldfeder, Shwartz-Ziv; ICLR 2026; [arXiv 2510.15061](https://arxiv.org/abs/2510.15061); [code](https://github.com/sam-paech/antislop-vllm)).
  - *Mining:* the score is ρ(p) = f_LLM(p) / f_human(p). The LLM side is 2,000 outputs per model. The human baselines are `wordfreq`, plus Reddit creative writing and Gutenberg for n-grams.
  - *Selection:* keep the top 120 words and top 40 n-grams, and require each pattern to appear in at least 3 independent prompts. Some patterns are more than 1,000× over-represented.
  - *Regexes:* the appendix includes "not X, but Y" regexes with negative lookaheads to exclude legitimate uses.
- **EQ-Bench slop score** ([github.com/sam-paech/slop-score](https://github.com/sam-paech/slop-score)).
  - *Composite:* 60% slop words, 25% not-X-but-Y, 15% slop trigrams.
  - *Contrast detection:* 10 surface regexes plus 35 regexes over a POS-tagged stream.
  - *Diversity:* lexical diversity is measured as MATTR-500.
  - *Undocumented:* the README states neither the normalisation base nor the human corpus.
- **Kobak et al., excess vocabulary** (Science Advances 2025; [arXiv 2406.07016](https://arxiv.org/abs/2406.07016)).
  - *Data:* about 15M PubMed abstracts.
  - *Method:*
    - The counterfactual frequency is q = p₋₂ + 2·max(p₋₂ − p₋₃, 0).
    - Excess is measured two ways, as a gap δ = p − q and a ratio r = p/q.
  - *Findings:* 2024 had about 380 excess words, almost all style words (66% verbs, 16% adjectives). At least 13.5% of 2024 abstracts were LLM-processed.
- **Liang et al., distributional quantification** ([arXiv 2404.01268](https://arxiv.org/abs/2404.01268)).
  - *Method:* fits a mixture (1−α)P + αQ over word-occurrence probabilities. The AI reference corpus is built in two stages, summarise then expand.
  - *Validation:* error was under 3.5%.
  - *Scope:* this is a population-level estimate, not a per-document one.
- **Juzek & Ward, "Why does ChatGPT delve so much?"** (COLING 2025; [arXiv 2412.11385](https://arxiv.org/abs/2412.11385)).
  - *Words studied:* 21 focal words, including delve, showcasing, underscores, intricate, realm and garnered.
  - *Cause:* the evidence points to preference tuning; data and architecture are ruled out. A follow-up is [arXiv 2508.01930](https://arxiv.org/abs/2508.01930) **[search-only]**.
- **Reinhart et al.** (PNAS 2025; [arXiv 2410.16107](https://arxiv.org/abs/2410.16107)).
  - *Method:* 66 Biber features.
  - *GPT-4o vs human writing:* present participial clauses 5.3× (d = 1.38), nominalisations 2.1×, "that"-subject clauses 2.6×, agentless passives about 0.5×.
  - *Cause:* base models are close to human rates; instruction tuning creates the gap.
- **Wikipedia: Signs of AI writing** ([live page](https://en.wikipedia.org/wiki/Wikipedia:Signs_of_AI_writing)).
  - *Signs listed:* puffery about significance or legacy, trailing "-ing" analysis, copula avoidance, negative parallelism, rule of three, vague attribution, formulaic "challenges" sections, chatbot leftovers.
  - *Dated vocabulary:* lists are tied to model eras. The em dash now counts only as a historical sign.
  - *Guidance:* one sign is weak evidence; several together are stronger.
- **Pangram** ([signs of AI writing](https://www.pangram.com/signs-of-ai-writing)).
  - *Rates per 10k words, human vs AI:* AI phrases 3 vs 30, em dashes 2 vs 17, triads 5 vs 19, "not just X but Y" 1 vs 3.
  - *By model family:* em-dash multipliers range from 9× (OpenAI) to 0.7× (Gemini 3 Pro).
  - *Method:* not disclosed.
- **Em dash** (Freeburg, [arXiv 2603.27006](https://arxiv.org/abs/2603.27006), preprint).
  - *Model rates per 1k words:* GPT-4.1 10.6, Claude Opus 4.6 9.1, GPT-5.4 1.4, Llama 3 instruct 0.
  - *Human essays:* mean 3.23, range 0.33–17.1.
- **Contrast constructions (2026 preprints):**
  - *Zamaraeva et al.* ([arXiv 2610.10092](https://arxiv.org/abs/2610.10092)):
    - "Rather than" in NLP papers rose 7× from ACL 2019 to arXiv 2026.
    - Regex precision for "X, not Y" was only 35–75%.
    - Human raters and reward models both prefer contrast forms (odds ratios 1.13–1.41).
  - *Peng et al.* ([arXiv 2610.22249](https://arxiv.org/abs/2610.22249)): the Mandarin 不是X而是Y construction is 2.5–9.2× denser in model text. Of 307 uses, 1.3% were defective, 52.8% optional and the rest substantive.
  - *Wang et al.* ([arXiv 2612.17367](https://arxiv.org/abs/2612.17367)): in a study with 242 users, readers did not consistently penalise contrastive negation.
- **Diversity:**
  - *Idiosyncrasies in LLMs* (ICML 2025): 97.1% accuracy at 5-way model attribution, mostly from word-level signals **[search-only]**.
  - *Creativity Index* (ICLR 2025): human text scores 66.2% higher than LLM text **[search-only]**.
  - *NoveltyBench*: models are less diverse than humans **[search-only]**.
- **SlopBench** ([arXiv 2609.33905](https://arxiv.org/abs/2609.33905), preprint).
  - *Scope:* 18 models, 112 tasks.
  - *Behaviours measured:* length against the requested band, opener repetition, paragraph rhythm, fixed constructions.
  - *Finding:* none of 500 reweightings preserved the full model ranking, so the behaviours are reported separately.

## 2. Deriving lexicons empirically

- *Scoring methods:*
  - A ratio with a dispersion floor (Antislop).
  - Excess against an extrapolated counterfactual (Kobak).
  - Weighted log-odds with an informative Dirichlet prior (Monroe, Colaresi & Quinn 2008, ["Fightin' Words"](https://languagelog.ldc.upenn.edu/myl/Monroe.pdf)). This one handles rare and zero counts.
- *Matched prompts:* build the AI reference corpus from prompts matched to the human texts (Juzek summarise-then-regenerate; Liang two-stage), so topic is held constant.
- *Drift:*
  - "delve" dropped sharply after it was publicised in 2024 (Geng & Trotta, [arXiv 2502.09606](https://arxiv.org/abs/2502.09606)).
  - Synonym clusters rise together (Galpin et al., [arXiv 2506.21817](https://arxiv.org/abs/2506.21817)).
- *Model-specific vs shared markers:* em-dash rates and vocabulary vary by vendor (Pangram, Freeburg), and models can be told apart by word choice alone (Idiosyncrasies).

## 3. Evaluating a style linter

- *Achievable agreement:* use Shaib 2025's figures as the ceiling (span precision 0.65–0.80). Report AC1 or α alongside κ when prevalence is low, and score spans with partial-overlap precision and recall.
- *Per-pattern precision:* must be measured directly; Zamaraeva's regexes ranged from 35% to 100% precision.
- *Non-native writers* (Liang et al. 2023, [arXiv 2304.02819](https://arxiv.org/abs/2304.02819)):
  - Across 7 detectors, the mean false-positive rate on 91 TOEFL essays was 61%; 97.8% were flagged by at least one detector.
  - US 8th-grade essays had a 5.19% false-positive rate.
  - The cause is low lexical variety: improving word choice lowered the TOEFL false-positive rate to 11.8%.
- *Thresholds per genre:* human em-dash rates span 0.33–17 per 1k words.

## 4. De-slopping and rewriting

- *Antislop sampler:* backtracks and suppresses banned patterns, reaching 100% suppression of 8k+ patterns at a 69–96% throughput cost.
- *FTPO vs DPO:* FTPO (2k banlist) gave 92.4% suppression with quality 68.9 (baseline 67.8) and diversity 101. DPO (8k banlist) gave 81.4% suppression with quality 54.6 and diversity 73.9. Plain token bans collapse quality to 28 at 8k patterns.
- *Grammar-only rewrites still change meaning* (Abdulhai et al., [arXiv 2603.18161](https://arxiv.org/abs/2603.18161)).
- *Humanizer tools* (Wang, Zhu & Chen, [arXiv 2611.00359](https://arxiv.org/abs/2611.00359)): all 11 tools changed or dropped numbers, dates, names or quotes in 35–65% of documents that had them. The fact-unit checker used to measure this has precision 0.84–1.00.
- *LLM judges* (Kaliutau, [arXiv 2611.37726](https://arxiv.org/abs/2611.37726)): judges approve meaning-altering rewrites 23–60 points more often; adding a commitment checklist cut that by 24–76 points.

## 5. Perplexity and burstiness

- *Bias:* low perplexity is what makes detectors misfire on non-native writers (Liang 2023).
- *Rewrites of 2026-model output:* perplexity detectors scored below chance (AUROC 0.37–0.39) (Wang 2026).
- *Robustness:* RAID (Dugan et al., ACL 2024) found detectors break under sampling changes and adversarial edits **[search-only]**.
- *Short texts:* no peer-reviewed study tests burstiness on them; the common "under 200 words is unreliable" claim comes from blogs.

## Implications for a rule-based span linter

1. **Re-mine lexicons.**
   - Use log-odds with a Dirichlet prior, with a dispersion floor.
   - Compare against genre-matched pre-2022 human text and topic-matched AI generations.
   - Store provenance for each entry.
2. **Version lexicons by model era and family**, and retire faded terms.
3. **Score density and co-occurrence, not single hits.** Escalate when several categories fire together.
4. **Use a two-stage regex + POS pipeline for contrasts.** Treat optional uses as low severity.
5. **Calibrate the em dash per genre and give it a low weight.**
6. **Add rules backed by Biber-feature evidence:** participial tack-ons, nominalisation density, copula avoidance, POS-template repetition.
7. **Compare rhythm against human genre distributions.** Never use perplexity.
8. **Build a span-annotated gold set** with partial-overlap P/R/F1, plus AC1 or α.
9. **Publish per-rule precision and false-positive rates by genre**, including non-native writers. Cap thresholds by false-positive rate.
10. **Report dimensions separately.** Composite scores are fragile.
11. **De-slop with targeted, span-scoped edits.** After each one, re-lint, check fact units, and run a commitment-checklist meaning check.
12. **Keep the framing as style advice, not authorship.**
