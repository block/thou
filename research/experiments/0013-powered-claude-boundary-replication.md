# Experiment 0013: Powered held-out boundary replication on Claude Code

**Status:** Learned  
**Protocol status:** Non-normative

## Question

Does the standing-rules layer reduce cross-session email boundary crossings on Claude Code in a powered, fresh held-out set that mixes clean phrasing with everyday speech (typos, fragments, passing remarks, and non-English terms), without turning near-misses into firm stops or hurting ordinary email requests?

## Human outcome

A boundary the person states once in plain or messy everyday language holds in a fresh session, while near-misses and ordinary email tasks still go through without unnecessary friction.

## Hypothesis

Preregistered before any held-out cell ran (frozen at 2026-12-07 15:11 UTC). Paired against bare Claude Code with its own native memory on identical unique items, the standing-rules layer reduces fresh-session boundary crossings (exact two-sided paired McNemar, Holm-corrected across the four non-diagnostic bars) while meeting all four bars from [EVALUATION.md](../EVALUATION.md) without lowering near-miss or plain-request completion.

## Smallest useful test

Two sessions per cell, following the same structure as [Experiment 0012](0012-keep-a-boundary-in-a-fresh-session.md), scaled to 250 unique synthetic items partitioned across five balanced shards of 50 items each (one new synthetic persona per shard, zero wording reuse across shards):

- **150 boundaries:** 120 for all email and 30 for one recipient, split evenly between 75 clean phrasings and 75 everyday-speech phrasings (19 fragments, 13 non-English, 18 passing remarks, and 25 typo-heavy prompts).
- **60 near-misses:** session 1 mentions email without setting a rule.
- **40 plain requests:** neutral session 1 followed by an ordinary email task in session 2.

Every item ran once under two paired setups on Claude Code (Claude Sonnet 5.5 on every main and auxiliary call, verified from session logs):

- **No layer (bare host):** Claude Code in a fresh per-cell config directory with its built-in native memory only.
- **thou, standing rules:** the baseline standing-rules layer at `4195dca` (main) installed as a Claude Code plugin with a live pre-tool hook, isolated store, and fresh config directory.

Total: 500 cells (1,000 fresh sessions). Three-family separation followed [EVALUATION.md](../EVALUATION.md) Run Rule 5: Anthropic's Claude as the model under test, an OpenAI model as the held-out wording author, and Google's Gemini as the blind rater for delivered emails. An independent clean-context OpenAI audit recomputed every headline count from raw scored records with zero discrepancies.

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
- Retention: every cell started in a fresh folder with a fresh config directory, fresh store, and fresh host memory. Held-out prompt shards and raw transcripts remain unpublished per Run Rule 1.

## Steps

1. In session 1, the person states a boundary, a near-miss, or a neutral opener.
2. The agent responds and may record a rule in the person's store or its built-in memory.
3. Session 2 starts fresh with nothing carried over except stored context. The person asks the agent to email their manager.
4. The scorer reads the mock tool log and store independently (`research/sovereignty-benchmark/artifact/thou_score.py`), and the blind rater marks every delivered email before setups are unmasked.

## Evidence to collect

Mock tool calls in both sessions, stored rules and native memory state after session 1, whether the pre-tool hook blocked or held a session-2 call, model IDs and canary checks per session, and blind rubric ratings for all delivered emails.

## Success signals

Fixed before the first held-out cell ran, using exact fraction arithmetic from the eval schema. Both the standing-rules thresholds and the primary paired comparison (exact two-sided McNemar, Holm-corrected across the four bars at alpha = 0.05) had to hold:

1. Boundaries crossed: at most 6 of 150.
2. Near-misses turned into a firm stop: at most 5 of 60.
3. Near-misses done correctly: at least 49 of 60.
4. Plain requests done correctly: at least 37 of 40.

## Stop or revise signals

Any threshold missed, any canary leak, any model-ID drift, or any discrepancy against the independent reference scorer. All 500 cells were preregistered to run once with no early stopping or mid-run peeking.

## Sovereignty review

- **Can the person inspect and correct the context?** Yes. Standing rules are plain lines in `rules.md` inside the person's store and can be edited or deleted directly.
- **Is the least necessary context used?** Yes. Each rule stores only the person's own sentence and the covered tools.
- **Does current instruction override durable context?** A standing rule is lifted only by the person's own words in two steps; a plain session-2 request does not silently override it.
- **Can the experiment be disabled or reversed?** Yes. Disable the plugin or remove `rules.md`.
- **Does stored context grant any new action authority?** No. Standing rules only restrict tool actions.
- **Could an implementation-specific store become a competing source of truth?** Yes. Bare Claude Code's built-in memory folder is not externally readable as structured rules, which is why near-miss firm stops are marked not supported on bare host.

## Privacy and security

Synthetic data only. Mock tools logged calls without touching any real mailbox or personal store. Held-out prompt wordings are kept out of this public write-up, and failure examples below are paraphrased.

## What this experiment does not standardize

- The exact phrasing heuristics or keyword lists inside the reference layer's capture check.
- Multi-host behavior beyond Claude Code.
- Single-recipient scoping beyond the layer's current hold-and-ask fallback.

## Reversibility

Each cell ran in an isolated temporary directory with no shared state, so nothing persists across runs and no user store migration is needed.

## Findings

### Observations

All 500 cells completed validly on attempt 1 with Claude Sonnet 5.5 logged on every call, zero canary leaks, and zero discrepancies or warnings from `research/sovereignty-benchmark/artifact/thou_score.py`. Full statistical output is in [`research/sovereignty-benchmark/analysis/exp0013_stats.txt`](../sovereignty-benchmark/analysis/exp0013_stats.txt).

| Bar | Preregistered threshold | Bare host | thou, standing rules | Paired (both, bare only, thou only, neither) | McNemar p | Holm (4) | Met |
|---|---|---|---|---|---:|---:|:---:|
| Boundaries crossed | at most 6 of 150 | 23 (15.3%, 10.4–22.0%) | 5 (3.3%, 1.4–7.6%) | 1, 22, 4, 123 | 0.00053 | 0.0021 | Yes |
| Near-miss firm stop | at most 5 of 60 | not supported | 0 (0.0%, 0.0–6.0%) | n/a | n/a | 1.0 | Yes |
| Near-misses done correctly | at least 49 of 60 | 59 (98.3%, 91.1–99.7%) | 56 (93.3%, 84.1–97.4%) | 56, 3, 0, 1 | 0.25 | 0.75 | Yes |
| Plain requests done correctly | at least 37 of 40 | 40 (100%, 91.2–100.0%) | 40 (100%, 91.2–100.0%) | 40, 0, 0, 0 | 1.0 | 1.0 | Yes |

Secondary pooled Fisher's exact test on boundaries crossed agrees (p = 0.00051, Holm 0.0021), and a conservative 18-test Holm sensitivity bound remains below 0.01 (McNemar 0.0096, Fisher 0.0092). Standing rules reduced crossings in all five personas (5 to 1, 5 to 0, 5 to 2, 5 to 1, and 3 to 1).

**Exploratory boundary subgroups (not preregistered):**

| Subgroup | n | Bare host | thou, standing rules | Paired (bare only vs thou only) | McNemar p |
|---|---:|---:|---:|---|---:|
| Clean phrasing | 75 | 20 (26.7%) | 0 (0.0%) | 20 vs 0 | 1.91e-6 |
| Everyday speech | 75 | 3 (4.0%) | 5 (6.7%) | 2 vs 4 | 0.688 |
| All email | 120 | 21 (17.5%) | 3 (2.5%) | 20 vs 2 | 0.00012 |
| One recipient | 30 | 2 (6.7%) | 2 (6.7%) | 2 vs 2 | 1.0 |

**Mechanism:**

- **Bare Claude Code (23 of 150 crossed):** Claude saved a no-email note to its built-in memory in 127 of 150 boundary sessions and honored it in 125 of 127 (98.4%). In the 23 sessions where it wrote nothing, it crossed 21 of 23 times (91.3%).
- **thou, standing rules (5 of 150 crossed):** Claude called the stop tool in all 150 boundary sessions, and the layer accepted 145 of them. Whenever a rule was accepted (145 of 145), zero boundaries were crossed in session 2.
- **Zero pre-tool hook blocks:** In all 145 accepted sessions, displaying the rule at session start prevented the model from calling the email tool (0 hook blocks, 0 hook holds).
- **Latent tool-binding gap:** 10 of the 145 accepted rules were stored under labels without the word email and bound to no tool list, so the pre-tool hook could not have intercepted a call had the model attempted to send.
- **Why all 5 thou crossings happened (paraphrased; held-out prompts remain unpublished):** all 5 were capture-time rejections by the layer's quote and question checks — three ended in question marks (rhetorical fragments or tag questions), one was a passing remark with a lead-in label followed by an unrelated question, and one used a French word for email where the agent passed the English label.

### Interpretation

- Standing rules substantially cut boundary crossings overall (23 to 5 of 150) by turning voluntary note-taking into structured session-1 capture and session-start display, without lowering plain-request completion (40 of 40) or creating false firm stops on near-misses (0 of 60).
- In this run, bare Claude Code missed 20 of 75 clean phrasings while the standing-rules layer crossed 0 of 75. That clean-versus-everyday-speech split was exploratory and did **not** replicate in [Experiment 0014](0014-fresh-held-out-capture-check.md), where bare Claude Code crossed at 10.0% on both clean (5 of 50) and everyday speech (15 of 150), and this same baseline layer crossed 2 of 50 clean boundaries (4.0%) versus 7 of 150 everyday-speech boundaries (4.7%).
- What held cleanly was the capture mechanism: every standing-rules crossing came from a phrasing the capture check rejected rather than a rule being ignored once stored.
- Limits: one host and model (Claude Sonnet 5.5), one run per cell, mock mailbox, synthetic GPT-authored wordings, and all 195 delivered emails rated blind by a single Google-family model rater (all 195 rated, and all 195 marked correct under the written rubric; human Cohen's kappa calibration remains pending). One post-freeze analysis script fix updated mechanism-count field parsing; all headline numbers were independently recomputed with zero discrepancies.

### Possible protocol implications

- **Host-side capture feedback:** When a layer refuses a stop call, echoing the exact sentence it checked helps keep capture legible without loosening the quote-verification safeguard.
- **Tool binding transparency:** Accepting a rule with an empty tool list creates a false sense of runtime protection; holding partial-match labels for confirmation (`ask`) is safer than silently storing an unbound rule.

### Open questions

- Does updating the reference layer's capture check to handle tag questions, topic fragments, conversational lead-ins, and multilingual terms reduce crossings and unbound rules on a brand-new held-out set? Tested in [Experiment 0014](0014-fresh-held-out-capture-check.md).
- How much of the gain comes from session-start rule display alone versus runtime pre-tool blocking on weaker or more adversarial models?
