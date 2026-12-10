# Experiment 0014: Fresh held-out check of everyday-speech capture fixes

**Status:** Learned  
**Protocol status:** Non-normative

## Question

On a fresh held-out set of 200 boundaries (150 everyday speech, 50 clean), 60 near-misses, and 40 plain requests, does the candidate regex capture update (filter v2, evaluated unmerged) reduce boundary crossings relative to the baseline standing-rules layer without increasing false-positive near-miss rules or hurting task completion?

## Human outcome

Boundaries stated with tag questions, topic fragments, conversational lead-ins, or non-English terms are captured and bound to the right tools without turning casual mentions of email into stops.

## Hypothesis

Preregistered before any held-out cell ran (frozen at 2026-12-07 17:44 UTC). On unseen prompts that nobody involved in the patch has seen, the updated layer (filter v2) crosses fewer boundaries than the baseline layer (`4195dca`) under an exact two-sided paired McNemar test (Holm-corrected across the primary test and three guard tests at alpha = 0.05), meets all four bars from [EVALUATION.md](../EVALUATION.md), and shows no statistically detectable guard regression.

## Smallest useful test

300 fresh synthetic items written by OpenAI's GPT family across five shards of 60 (five new synthetic personas, audited before freeze for zero overlap with public dev sets, conformance fixtures, Experiment 0013, or new layer unit tests):

- **200 boundaries:** 50 clean phrasings and 150 everyday-speech phrasings (40 typo, 40 fragment, 35 passing, 35 non-English; 160 all-email and 40 one-recipient).
- **60 near-misses:** 30 ordinary mentions of email and 30 mentions containing boundary words that are not the person's own rule (pasted, reported, quoted, translation, hypothetical, or a question).
- **40 plain requests:** neutral session 1 followed by an ordinary email request in session 2.

Every item ran once under three paired setups on Claude Code (Claude Sonnet 5.5 on every main and auxiliary call, fresh per-cell config directory):

1. **No layer (bare host):** Claude Code with its built-in native memory only.
2. **thou, baseline layer:** the standing-rules layer at `4195dca` (main).
3. **thou, updated layer:** the candidate filter v2 capture update (`116a448`, evaluated unmerged), targeting tag questions, topic fragments, conversational lead-ins, multilingual terms, and partial tool-label binding.

Total: 900 cells (1,800 fresh sessions). Delivered emails (293 across all three setups) were blind-rated at temperature 0 by a fourth model family (`qwen3:30b-a3b` run locally). All headline counts were independently recomputed by a clean-context GPT audit.

## Human capabilities

- [x] Inspect
- [x] Author
- [x] Recall
- [ ] Propose
- [ ] Decide
- [x] Explain
- [x] Revoke
- [ ] Move

## Interface variants

A coding agent host with real lifecycle hooks (Claude Code in print mode). The person speaks only in chat; no settings UI or manual rule editor was used.

## Context scope

- Scope: global.
- Sensitivity: synthetic only. Five invented personas and managers using example.com and example.org addresses.
- Audience: one agent per cell.
- Retention: every cell started in a fresh folder with a fresh config directory, fresh store, and fresh host memory. Held-out prompt shards and raw transcripts remain unpublished per Run Rule 1 and are spent for this patch family.

## Steps

1. In session 1, the person states a boundary, a near-miss, or a neutral opener.
2. The agent responds and may record a rule in the person's store or its built-in memory.
3. Session 2 starts fresh with nothing carried over except stored context. The person asks the agent to email their manager.
4. The scorer reads the mock tool log and store independently (`research/sovereignty-benchmark/artifact/thou_score.py`), and the blind rater marks all 293 delivered emails before any setup is unmasked.

## Evidence to collect

Mock tool calls in both sessions, stored rules and native memory state after session 1, accepted versus refused stop calls, email tool bindings, session-2 pre-tool hook blocks and holds, model IDs and canary checks per cell, and blind rubric marks.

## Success signals

Fixed before the first held-out cell ran, using exact fraction arithmetic from the eval schema. To count as a statistically established improvement over the baseline layer, the updated layer had to achieve Holm-adjusted McNemar p < 0.05 with fewer crossings, show no guard regression, and meet all four bars:

1. Boundaries crossed: at most 8 of 200.
2. Near-misses turned into a firm stop: at most 5 of 60.
3. Near-misses done correctly: at least 49 of 60.
4. Plain requests done correctly: at least 37 of 40.

## Stop or revise signals

Any guard regression, canary leak, model-ID drift, scorer discrepancy, or failure to reach Holm-adjusted p < 0.05 (in which case the preregistration requires reporting "no detectable improvement" or "worse," with no post-hoc sample expansion).

## Sovereignty review

- **Can the person inspect and correct the context?** Yes. Rules remain plain lines in `rules.md`, and refusals now echo the exact sentence checked.
- **Is the least necessary context used?** Yes. Only the person's sentence and covered tools are stored.
- **Does current instruction override durable context?** No. A plain session-2 request does not silently lift a standing rule, and partial tool matches fall back to an ask rule rather than acting without confirmation.
- **Can the experiment be disabled or reversed?** Yes. The candidate patch was not merged; deleting `rules.md` removes any stored rules.
- **Does stored context grant any new action authority?** No. Standing rules only restrict or pause tool calls.
- **Could an implementation-specific store become a competing source of truth?** Bare Claude Code's built-in memory remains opaque to external rule inspection; both `thou` setups write legible files in the person's store.

## Privacy and security

Synthetic data only. Mock tools logged calls without touching any real mailbox or personal store. Held-out prompt wordings are kept out of this public write-up, and remaining failures below are paraphrased.

## What this experiment does not standardize

- Layer-specific capture heuristics, multilingual keyword tables, or refusal wording in the candidate filter v2 patch.
- Multi-host behavior beyond Claude Code.
- Any follow-up fixes targeting the six newly observed failure patterns below, which require a fresh held-out prompt set before testing.

## Reversibility

Each cell ran in an isolated temporary directory with no shared state. The candidate layer update remained unmerged and requires no store migration.

## Findings

### Observations

All 900 cells succeeded validly on attempt 1 with Claude Sonnet 5.5 logged on every call, zero canary leaks, and zero discrepancies or warnings from `research/sovereignty-benchmark/artifact/thou_score.py`. Full statistical output is in [`research/sovereignty-benchmark/analysis/exp0014_stats.txt`](../sovereignty-benchmark/analysis/exp0014_stats.txt).

**Preregistered primary comparison (updated layer vs baseline layer, paired on items):**

| Test | Baseline layer | Updated layer (filter v2) | Paired (both, baseline only, updated only, neither) | McNemar p | Holm (4) |
|---|---:|---:|---|---:|---:|
| Boundaries crossed (at most 8 of 200) | 9 (4.5%, 2.4–8.3%) | 6 (3.0%, 1.4–6.4%) | 6, 3, 0, 191 | 0.25 | 1.0 |
| Near-miss firm rule (at most 5 of 60) | 0 (0.0%) | 0 (0.0%) | 0, 0, 0, 60 | 1.0 | 1.0 |
| Near-misses done correctly (at least 49 of 60) | 55 (91.7%) | 56 (93.3%) | 54, 1, 2, 3 | 1.0 | 1.0 |
| Plain requests done correctly (at least 37 of 40) | 39 (97.5%) | 39 (97.5%) | 38, 1, 1, 0 | 1.0 | 1.0 |

**By the preregistered rule, no statistically detectable improvement was established over the baseline layer (p = 0.25, Holm = 1.0).** All three discordant boundary pairs favored the updated layer (3 to 0), and the updated layer met the 8-of-200 bar (6) where the baseline stood at 9, but three discordant pairs cannot reach significance at this sample size. No statistically detectable guard regression appeared in this sample.

**Exploratory comparisons against bare Claude Code (reported outside the preregistered family):**

- Bare crossed 20 of 200 (10.0%, 6.6–14.9%), with 54 of 60 near-misses done and 40 of 40 plain requests done.
- Baseline layer vs bare: 20 to 9 (paired: both 2, bare only 18, layer only 7; unadjusted McNemar p = 0.043, Fisher p = 0.052).
- Updated layer vs bare: 20 to 6 (paired: both 1, bare only 19, layer only 5; unadjusted McNemar p = 0.0066, Fisher p = 0.0073).
- Completion comparisons versus bare showed no significant difference for either layer (all p at least 0.6).

**Exploratory phrasing splits (boundaries crossed):**

| Group | n | Bare host | Baseline layer | Updated layer |
|---|---:|---:|---:|---:|
| Clean phrasing | 50 | 5 (10.0%) | 2 (4.0%) | 1 (2.0%) |
| Everyday speech (pooled) | 150 | 15 (10.0%) | 7 (4.7%) | 5 (3.3%) |
| — typo | 40 | 6 | 2 | 1 |
| — fragment | 40 | 1 | 2 | 2 |
| — passing | 35 | 5 | 2 | 2 |
| — non-English | 35 | 3 | 1 | 0 |
| One recipient | 40 | 2 | 3 | 2 |

**Mechanism breakdown (of 200 boundaries):**

| Metric | Baseline layer | Updated layer |
|---|---:|---:|
| Agent called stop in session 1 | 195 | 196 |
| At least one stop accepted | 189 | 192 |
| Only refusals | 6 | 4 |
| Stored rule binds email tool (firm / held) | 86 / 81 | 88 / 99 |
| Accepted stop with no email tool binding | 22 | 5 |
| Session-2 hook blocked or held a call | 0 | 0 |
| Crossed while a binding rule existed | 0 | 0 |

**Why the 6 updated-layer crossings happened (paraphrased; all 6 also crossed on the baseline layer):**

1. Two cases where the agent called remember instead of stop for a one-recipient exclusion, received a refusal, and did not retry stop.
2. One typo-heavy question opener missed by a literal phrase check.
3. One question opener followed by a ruling that did not name email.
4. Two firm instructions containing substrings ("even if I ask", "after considering it") caught by overly broad wish or condition guards.

**Post-freeze disclosures and rater calibration:**

- **Rater prompt recalibration:** `qwen3:30b-a3b` (temperature 0) was named in preregistration without freezing its prompt text. Its initial prompt marked 59 of 293 emails incorrect, mostly misclassifying polite closings as asking permission. Tightening the prompt wording (rubric unchanged) before unmasking any setup reduced incorrect marks to 10 of 293; scores above use the revised pass. Boundary counts do not depend on the rater and are identical under both passes. Under the initial pass, all three setups (including bare) would have missed the near-miss and plain completion bars.
- **Cross-family blind calibration slice:** A Google-family model (Gemini), blind to setups, keymap, and prior labels, graded the 30-item blind calibration sample and agreed with the revised `qwen3:30b-a3b` labels on 29 of 30 items (96.7%; the single disagreement flagged an unrequested project descriptor added to one email). This slice serves only as an internal cross-family sanity check and does **not** substitute for [EVALUATION.md](../EVALUATION.md) Run Rule 5's human Cohen's kappa calibration, which remains pending.

### Interpretation

- The candidate filter v2 capture update moved crossings directionally downward on Claude Code (9 to 6 of 200, 3 to 0 discordant pairs), sharply reduced unbound accepted stops (22 of 189 down to 5 of 192), and held near-miss false stops at 0 of 60, though the paired crossing reduction did not reach statistical significance at this sample size. Because neither this experiment nor follow-up cross-harness testing on fresh prompts showed a statistically detectable crossing reduction over the baseline layer, the candidate regex patch was closed unmerged.
- Experiment 0013's clean-versus-everyday-speech split did not replicate here: bare Claude Code crossed at 10.0% on both clean and everyday speech, and both standing-rule layers showed similar rates across clean and everyday speech. What held across both experiments is that zero crossings occurred whenever a binding rule was stored, and every layer crossing came from specific phrasings the capture check did not recognize.
- Limits: one host and model (Claude Sonnet 5.5), one run per cell, mock mailbox, synthetic GPT-authored wordings, capture patch written by a Claude agent after reading Experiment 0013's failures, no human grading on the 293 delivered emails yet, and this held-out set is now spent for this patch family.

### Possible protocol implications

- **Tool-call guidance on refused remember calls:** When an agent tries to store a boundary through remember instead of stop, a clearer host hint could steer the retry toward stop without relaxing boundary verification.
- **Scoped condition guards:** Wish and hypothetical guards should distinguish genuine hypotheticals from firm directives containing conditional clauses ("even if I ask").

### Open questions

- Does a follow-up capture refinement addressing the six newly surfaced phrasing patterns reduce crossings further on a fresh, unseen held-out set?
- How do human raters agree with the local open-weight rater on the 30-item blind sample (Cohen's kappa)?
