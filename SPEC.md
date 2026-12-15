# SPEC — "Are the Campaigns Working?" (HackerRank Orchestrate, Dec 2026)

Living spec. Update the decision log and changelog whenever a rule changes.
Status: **build started 2026-12-13**. Owner: participant + Claude Code (claude-opus-5-5).
Planning and major prompts come from a separate claude.ai conversation, pasted verbatim by the user.

## 1. Goal

For each of 500 scored requests (`dataset/marketing_requests.csv`) produce one row of `output.csv`
(header and JSON shapes per `problem_statement.md` and `dataset/output_json.md`): rollout allocations
per (ad, scope), unallocated budget, decision metrics, creative recommendations, comparisons
(analyzed or proposed), evidence refs, rationale. Plus an independent evaluator
(`evaluation/evaluation.md`, one verdict per case), usage report (`evaluation/usage_report.md`),
scored traces in `code.zip`, `log.txt` + `agent-trace.zip`.

LLM budget: **$0** (free tiers + local Ollama). Deterministic fallback always yields 500 valid rows.

## 2. Agent design: tool-using agent with guardrails

A **tool-using agent with guardrails**. For each request the agent runs an orchestrated loop over typed tools:
the LLM *interprets* (which question family it is, which rule slots and report overrides apply, whether a creative
meets a placement requirement) and *writes* (rationale, comparison findings, test design, creative suggestion);
deterministic tools retrieve and inspect the evidence, and code owns every number and constraint. The step order is
fixed; what each step does is steered by the LLM's reading of the request. Guardrails sit between the LLM and the
output: grounding checks on everything the LLM extracts, verbatim-quote checks on clearance verdicts, number and
reference checks on everything it writes, and a verifier that loops back (retry, escalate, or fall back to code
templates) before a row is emitted.

| Tool (code) | What it does |
| --- | --- |
| `Dataset` queries (`data.py`) | case scopes, deliveries, outcome/secondary reports, ad limits, A/B arms, video segments, briefs |
| `EvidenceBuilder.pick_outcome / pick_secondary / pair` | latest report by `as_of`, pending/post-cutoff/flagged tags, pooling |
| `ad_cap_for`, `current_shared_caps`, `signed_value` | limit rows in force at the cutoff, priced capacity, signed values |
| `media_desc`, `ad_sheet` | inspect a creative: copy, CTA, Gemini description and OCR text with timestamps |
| `build_plan` (`allocate.py`) | eligibility, ranking per objective, caps, cents-exact allocation, full-budget blocks |
| `feasibility` (`testplan.py`) | proposed-test cost, budget fit, recipient supply, result date |
| `analyzed_comparisons`, `best_segment`, `peer_info` | completed A/B arms recomputed, segment CTA rates, peer comparability |
| `verify_row` (`verify.py`) | eligibility, caps, budget reconciliation, cited IDs, creative references |

| LLM role | Guardrail |
| --- | --- |
| Interpret the request: family, rule slots, report overrides | numbers/dates must appear in the text, IDs must belong to the case, family must be in the enum; else retry/escalate/default + flag |
| Label free-text report definitions and limit reasons (offline, reviewed) | masked + deduped strings; labels only restrict, never widen evidence |
| Judge creative clearance | verdict needs a verbatim quote from the ad's copy, CTA or media text; unverified verdicts follow rule CLEAR |
| Write reasoning and creative text | written from a fact sheet; every number must match the facts, references must be checkable, stale or malformed text falls back to a template |

Per-request flow:

```
request ─► [1 PARSE  LLM]  family + shared slots  ─► grounding check (code) ─► retry once / escalate / defaults+flag
        ─► [2 RETRIEVE code] brief, case scopes, deliveries, reports, limits, A/B, media desc ─► TAG evidence
        ─► [3 DECIDE  code] eligibility, clearance gate, ranking, caps, allocation, metrics, test math
        ─► [4 WRITE   LLM]  rationale, creative rec text, comparison finding/decision_rule (from engine facts)
        ─► [5 VERIFY  code] eligibility, caps, budget reconcile, metric recompute, cited IDs, quotes ─► loop back
        ─► output row + trace lines
```

Offline, once, cached and committed in `code/`:
- `labels/measurement_definitions.json` — LLM labels for masked, deduped `measurement_definition` strings.
- `labels/limit_reasons.json` — multi-label LLM labels for `ad_limits.reason` strings.
- `media_desc/*.json` — VLM descriptions of the 88 media files (60 jpg, 28 mp4).
All human-reviewed before the full run.

### Field ownership
| Field | Owner |
| --- | --- |
| allocations_json, unallocated_budget_usd, decision_metrics_json, evidence_refs_json | code |
| comparisons_json numbers (arms, spend, outcomes, rates, costs, dates, fits_*) , element_credit | code |
| comparisons_json `finding`, `decision_rule` text | LLM |
| creative_recommendations_json (`element`, `reference` from code facts; `proposed_change` text LLM) | mixed |
| rationale | LLM (code-supplied facts only) |

## 3. Data rules

### 3.1 Evidence scope
- A case's evidence = deliveries in that case's own scopes (`case_scopes.case_id`). Peer scopes (case_id null)
  only as benchmark when goal, audience and measurement window are comparable (or a `reference_delivery` slot names it).
- Only `eligible=1` scopes can be funded. Same city with different audience/OS/age/language may be ineligible.
- Join `delivery_report.ad_id` → `ads`; `ads.ad_source` distinguishes campaign vs peer.

### 3.2 Report selection (as_of cutoff)
- Per delivery: candidate outcome reports for the request's `success_event` with `reported_on <= as_of`.
- `measurement_definition` labels (multi-label allowed, null = valid):
  `final_signed`, `provisional`, `placeholder`, `non_outcome_export`, `partial_window`.
- Pick the **latest valid** report (`reported_on <= as_of`, not placeholder/non_outcome_export/provisional
  unless overridden). `count` null or `settles_on > as_of` ⇒ **pending**.
- Post-cutoff reports: tagged `post_cutoff`, cited, never used.
- Secondary: latest `secondary_reports` row for the request's `secondary_metric`, same cutoff rules;
  numerator null ⇒ pending; denominator 0 ⇒ unavailable; `window_days` shorter than required ⇒ partial_window.
- Per-case overrides from parsed slots: `report_overrides[{target, rule}]`, e.g.
  `{"target":"audit_rate","rule":"latest_published_even_if_pending"}` (case_189 pattern).
- Tag, don't drop: every tagged record stays citable.

### 3.3 Pooling
- Pool settled deliveries of the same ad × scope: sum spend, outcomes, numerators, denominators.
- Pending deliveries excluded from the pool but cited. (Recheck 37/37 after enabling.)

### 3.4 Caps
- Scope cap `case_scopes.max_spend_usd`: **null = no scope-level cap** (bounded by ad limits and budget);
  `0` = closed. Null-cap scopes tagged `"scope_cap": null` in decision_metrics. *(Tested assumption — no
  sample covers it; golden fixtures case_118, case_116.)*
- Ad limits (`ad_limits`): a row applies only if `effective_on <= as_of` **and** `reported_on <= as_of`.
- `ad_limits.reason` multi-labels: `signed`, `provisional`, `superseded`, `next_window`, `backup_capacity`,
  `creative_restriction`, `test_terms`, `cap`.
  - Use the latest `signed` row. If none, apply latest `provisional` **as a restriction only** (lower of it and
    other caps), flagged; never to grant room beyond the scope cap.
  - `next_window`, `superseded`: never caps; cited.
  - `backup_capacity`: only its own ad×scope; unused room is not transferable.
  - `creative_restriction` → clearance requirement (3.6); `test_terms` → test slots (3.7). Either still acts as
    a spend cap when it carries `max_spend_usd`.
  - `remaining_capacity` → dollars = capacity × historical cost per outcome (pooled); take the lower cap.
    Zero historical outcomes ⇒ ad excluded with reason.
- Shared caps across ads (from slots, with dated versions) are applied on top.

### 3.5 Allocation
1. Candidates = (ad, eligible scope) with ≥1 delivery.
2. Exclude (with `excluded_reason`): secondary pending/unavailable/fails limit (respect operator),
   below `min_outcomes`, clearance not satisfied, closed scope, zero outcomes where CPO undefined, closed_scopes slot.
3. Rank globally across scopes by objective:
   - `cost_per_outcome`: spend/outcomes asc.
   - `max_confirmed_outcomes`: outcomes per dollar desc *(unverified assumption — logged)*.
   - `net_value`: ((outcome_value − incentive_cost) × outcomes − spend) per dollar desc; fund only if > 0.
     Values/incentives from request columns or parsed slots (signed per-ad values).
   - Ties: higher confirmed outcomes, lower spend, then numeric ad_id asc.
4. Greedy fill: each pair up to min(scope remaining, ad limit, shared cap, budget remaining). If an ad limit
   binds, the next qualifying ad fills the rest of the scope.
5. Amounts in **exact cents** (no rounding). Only projected outcome counts round down.
6. Leftover = `unallocated_budget_usd`. **Test cost never enters allocations.**
7. "Unproven option": unfunded; propose a test.

### 3.6 Creative clearance
- Requirements from question text (`placement_requirement`, `language_requirement`) and `creative_restriction`
  reasons. Ads without a requirement are unaffected.
- One batched LLM call per case: {ad_id, satisfies true|false|null, quote, required_display}.
- `quote` must match ad copy/CTA or the cached media description verbatim; else satisfies=null ⇒ not funded,
  `excluded_reason`.
- Spatial rules (e.g. "only top 76% of height cleared") evaluated in code from VLM text positions.

### 3.7 Tests (proposed comparisons)
- Cost = per_arm × arms + Σ fees[{name, usd}].
- Delivery days = ⌈recipients per arm ÷ per_day⌉ with `per_day_basis` per_arm|total respected.
- Result date = start (day 0; stated start, else as_of — logged assumption) + delivery days + review days.
- `fits_deadline` vs the **test's own** result/review deadline (`result_deadline`), only when one is given.
- `available_for_test_usd` = budget − rollout allocations; `fits_budget` also bounded by brief testing allowance.
- Supply check: available recipients per arm < required ⇒ infeasible regardless of cost.

### 3.8 A/B analysis (completed comparisons)
- Use only reports available by as_of; report both arms' primary and secondary, which met the limit, pending.
- Element credit only when code diff of arm ads (first sentence, body, CTA, media_path, VLM diff) shows exactly
  one element differs **and** held-fixed dimensions match in delivery records (scope, dates, spend/arm,
  audience) **and** assignment is randomized. Otherwise compare full ads, `element_credit: false` + reason.
- Language arms: check copy language and the audience/scope language setting.

### 3.9 Decision metrics
- One entry per ad × eligible scope with a delivery (no cap on count).
- Shape: `ad_variant_id, scope{scope_id}, spend_usd, qualifying_outcomes, primary{name,value,unit,status},
  secondary{name,value,unit,status,operator,limit,meets_limit}`, `excluded_reason` on every unfunded entry,
  `scope_cap: null` where applicable.
- Statuses separate for primary/secondary: confirmed | pending | unavailable | partial_window | projected.
- 2-decimal values; measured zero = 0; undefined CPO = null/unavailable; partial_window ⇒ meets_limit null;
  projected ⇒ computed.

### 3.10 Creative recommendations

- **Keep / edit / make.** One recommendation per case: *keep* or *edit* an element of an existing ad (`ad_variant_id`
  set, `element` = the part kept or changed), or *make* a new creative (`ad_variant_id: null`) when the request asks
  for a new ad or a brief.
- **Every recommendation cites a checkable detail** in `reference` plus its `source_id`, and that source is listed in
  `evidence_refs_json`. Accepted references: a segment window (`mm:ss–mm:ss`, source = the `video-segment_*` row),
  a verbatim copy, CTA or on-image text line (source = the ad), or an image detail paraphrasing the ad's media
  description (≥60% of its content words found there). Code checks this; if the writer's reference fails, code
  picks one (segment window for video elements, CTA for CTA edits, else the ad's first copy sentence) and the trace
  logs `write:creative_ref`. The verifier rejects a row whose recommendation lacks a reference or an evidence ref.
- **Segment metrics choose what to TEST; qualifying outcomes decide FUNDING.** CTA clicks per playbacks and the
  window bounds (`video_segment_metrics`) pick the opening or element worth testing; they never move budget, which
  follows only the outcome-based ranking (§3.5).
- **Only when asked.** As in the samples (7 of 37 carry one), a recommendation is emitted only when the request asks
  for a creative idea, edit, brief or peer borrowing (`wants_creative`: peer-benchmark and next-dollar families plus
  question wording; 36/37 agreement with the samples; 152 scored cases). For those cases the writer must return a
  complete creative; code repairs an existing-ad edit mislabelled as new.
- **New-creative briefs** give scene, headline/copy and CTA (`Scene: …; Headline: …; CTA: …`) with the inspiring
  detail cited as above.
- **Peer ads** (`ad_source = peer`, named reference delivery) are benchmarks only when code finds them comparable:
  same qualifying event (goal), same audience and country as a case scope, and a settled report of that event by
  `as_of` (measurement window). Otherwise the writer must say which check fails and may borrow the peer creative only
  as an idea, citing the peer detail. In the scored set 4 of 57 peer references are comparable.

## 4. Parsing (LLM step 1)

- 21 families: 17 verbatim templates (peer_benchmark, efficient_breakdown, commit_min_outcomes,
  creative_next_dollar, deck_misattribution, additional_spend, credited_edit_ab, revise_after_launch,
  placement_review, full_budget_blocks, shared_cap, ab_report_review, split_draft_test, test_slot_feasibility,
  funnel_vs_outcome, audited_floor, per_ad_signed_values) + creative_clearance, experiment_validity,
  test_pricing_deadline, generic.
- Template prefix-hash check in code overrides the LLM family; disagreement is flagged.
- One shared nullable slot schema; each family lists required slots in code:
  `min_outcomes, shared_caps[{ads,amount,effective_on}], floor{metric,value},
  test_terms{per_arm,fees[{name,usd}],recipients,per_day,per_day_basis,available,review_days,start},
  deadline, result_deadline, blocks[], signed_values{ad:usd}, placement_requirement, language_requirement,
  reference_delivery, report_overrides[{target,rule}], outcome_value, incentive, followup_condition,
  focus_ads[], closed_scopes[]`.
- Enums built from the case's real IDs/events. Grounding: every number/date in slots appears in the text
  (or test_terms reason), every ID exists. Fail ⇒ one retry with the error ⇒ escalate ⇒ defaults + flag.
- Batches of ~5 cases per call. Cached by prompt hash.

## 5. Providers ($0)

**Verified limits** (from the participant's consoles, 2026-12-13):

| Provider / model | RPM | RPD | TPM | TPD | Notes |
| --- | --- | --- | --- | --- | --- |
| Groq openai/gpt-oss-20b | 30 | 1K | 8K | 200K | separate pool |
| Groq openai/gpt-oss-120b | 30 | 1K | 8K | 200K | separate pool |
| Groq qwen/qwen3.8-27b | 30 | 1K | 8K | 200K | separate pool |
| Gemini "Gemini 4 Hydrogen" (exact id from model list) | 5 | 20 | 250K | — | all other Gemini models 0 on free tier |
| GitHub Models gpt-4o-mini (fine-grained PAT, Models read) | 15 | 150 | — | — | 8K in / 4K out per request |
| Ollama qwen2.5:7b, qwen2.5vl:7b (local, RTX 4060 8GB) | — | ∞ | — | ∞ | one model loaded at a time |

No llama-3.1-8b / 70b on Groq (allam, prompt-guard ignored).

**Smoke test 2026-12-13** (`code/tests/smoke_llm.py`): Groq gpt-oss-20b OK 3.6 s, qwen3.8-27b OK 0.9 s, gpt-oss-120b OK 2.3 s; Gemini `gemini-4-hydrogen` OK 26 s (rejects `seed`; omitted); **GitHub Models unreachable from this machine** (models.github.ai answers `200 OK` text/plain for any path, later DNS failure) — kept in chains, fails fast and falls through; Ollama pending model pull. Groq requires a User-Agent header (403 otherwise).

**Chains as actually used in the submitted run** (all fall through on 429 / daily cap / validation failure and end
in local Ollama, so nothing is skipped for quota):

| Step | Chain | What happened |
| --- | --- | --- |
| Parse | Groq gpt-oss-20b ⇄ gpt-oss-120b (rotated per worker) → qwen3.8-27b → GitHub gpt-4o-mini → Ollama qwen2.5:7b | 500/500 parsed, 0 fallbacks; almost all on the two gpt-oss pools |
| Labels | parse chain, once | Groq gpt-oss-20b |
| Clearance | parse chain, 3 cases/call (re-check: 1 case/call) | Groq gpt-oss; video re-check falls back to Ollama when Groq is spent |
| Write | `--local` Ollama qwen2.5:7b workers (two, from both ends of the case list); Groq gpt-oss-120b / qwen3.8-27b where quota remained | most writer text is local Ollama; a few early cases Groq |
| Media | Gemini `gemini-4-hydrogen`, batched (6 images or 5–6 videos per request) + RapidOCR on video frames (local CPU) | 60/60 images and 16/28 videos described by Gemini before its 20/day cap; 28/28 videos OCR'd |
| LLM judge | Groq gpt-oss-20b → gpt-oss-120b → qwen3.8-27b → Ollama qwen2.5:7b (WARN-only) | leftover Groq, then Ollama |

- **GitHub Models is unreachable** from the build machine (models.github.ai answers `200 OK` text/plain for any path,
  later DNS failure; possibly the local network proxy). It stays in the chains as a fail-fast member.
- **qwen2.5vl was not used:** the 6 GB download would not have finished in time (cut order, logged).
- qwen3.8-27b on Groq has a 1,000 output-tokens-per-minute limit; its requests are capped at 950 output tokens.

- One OpenAI-compatible client (Groq, GitHub Models, Gemini OpenAI endpoint) + Ollama native `/api/chat` with
  JSON-schema `format`, temperature 0, seed 42, num_ctx 8192, one model loaded at a time (keep_alive=0 when switching).
- Per-model RPD/TPD usage tracked from traces; switch provider before a cap; back off on 429 and fall through the chain.
- Prompt-hash cache shipped in code.zip. Keys in `code/.env` (gitignored), `.env.example` committed.
- No keys ⇒ cache replay ⇒ deterministic fallback.

## 6. Media

- **Gemini description** per file (cached JSON in `code/media_desc/`): summary, visible text verbatim with position
  (region + approximate vertical % of height), objects, people, background, product, place names, on-image CTA;
  videos are sent as keyframes at `video_segment_metrics` boundaries (≤6 per video) labelled with their timestamp.
  Coverage: **60/60 images, 16/28 videos** (Gemini free tier: 20 requests/day, exhausted).
- **OCR** (`campaign_agent/ocr.py`, RapidOCR on onnxruntime, local CPU) for **28/28 videos**: one frame per second
  plus every segment boundary; each text line verbatim with first/last timestamp and vertical %, score ≥ 0.6,
  cached in `code/media_ocr/`.
- **Merge** (`writer.media_desc`): Gemini lines tagged `source: vlm`, OCR lines `source: ocr`; the clearance quote check
  matches against both. For the 12 OCR-only videos the summary is built from the on-screen text.
- **What OCR-only videos lack:** anything that is not text — people, products, actions, scene changes, colours,
  cropping. Clearance requirements about those can come out "unverified" and are then handled by rule CLEAR.
- Audio was not transcribed (no requirement needed it once OCR covered on-screen text).

## 7. Evaluator (`code/evaluation/main.py`)

- **Independent re-implementation** from raw sqlite (does not import the agent's verifier/engine).
- Per case verdict PASS/WARN/FAIL grouped **Evidence / Reasoning / Decision**:
  - Evidence: right scopes, cutoff respected, traces show retrieval, cited IDs exist.
  - Reasoning: metrics recomputed match, A/B claims supported, test cost/timing arithmetic.
  - Decision: eligibility, caps, budget reconcile, secondary limit, objective ordering.
- LLM judge on rationale claims: WARN-only, batches of ~10.
- Fixtures: 37 samples (allocations must match) + 5 golden (shared cap, full-budget blocks, test-slot
  feasibility, min outcomes, audited floor) + case_118 and case_116 null-cap fixtures. Claude drafts, user verifies.

## 8. Traces (`evaluation/traces/case_XXX.jsonl`)

One line per step: run_id, timestamp, case_id, step, inputs hash, provider, model, tokens in/out, latency,
cache_hit (cache hits keep original token counts), source IDs retrieved/cited, output summary, verifier result.
Retries / escalations / fallbacks as separate lines with reason. Full prompts/responses stored in cache by hash.
No keys anywhere. `usage_report.md` generated from traces.

## 9. Boundaries

- **Never:** LLM computes allocations or arithmetic; hardcode per-case answers; hand-edit output.csv; commit keys.
- **Always:** as_of cutoff; cite source IDs; run verifier; append every turn to log.txt.
- **Ask first:** output schema changes; evidence-rule changes.
- **Git:** `upstream` = HackerRank repo (fetch-only, push disabled); `origin` = private participant repo. Commit after each build step, push after steps that pass verification. Before every push: `git grep -nE "gsk[_]|ghp[_]|github[_]pat[_]|AIz[a]"` (same pattern, bracketed so this line does not match itself) must return nothing. Keys only in `code/.env` (gitignored), read case-insensitively by `campaign_agent/config.py`.

## 10. Success criteria

- 37/37 sample allocations match.
- 100% of rows pass the agent verifier; all cited IDs exist.
- 500 rows, exact header, compact single-line JSON, UTF-8, LF.
- Golden fixtures pass.
- Per-request tokens/cost reported (actual $0 + list-price equivalent).

## 11. Time plan / cut order

Planned: 0:20 setup/SPEC → 1:20 engine (safety-net 500 rows) → 2:20 parser + slots → 3:00 writer (+media) →
3:40 full run + evaluator → 4:30 reports/packaging → 5:00 submit. Cut order: media VLM first, then LLM writer; keep the parser.

Actual (IST, 2026-12-13): 12:40 start, grilling and SPEC · 13:10 engine + safety net (500 rows, 0 verifier failures) ·
13:30 LLM client, provider smoke test, labels · 13:58 parse + Gemini media in background · 14:07 parse restarted after
quota fixes · 14:17 parse 500/500 · 14:20 golden fixtures verified, exact fractions · 14:25 clearance + rule CLEAR ·
14:30 writers moved to local Ollama · 14:45 last Gemini batch, OCR backstop · deadline corrected to 18:00 IST:
nothing cut; final run + reports by 16:45, packaging by 17:15, submission 17:30. Safety rule: anything still running
at 17:00 is stopped; unfinished cases ship with template text (logged per case in traces).

## 12. Decision log

| Date | # | Decision |
| --- | --- | --- |
| 2026-12-13 | R1-Q1 | Parse: Groq 8B batches ~5 → Groq 70B / GitHub gpt-4o-mini on validation failure → Ollama qwen2.5:7b. Write: Gemini Flash-Lite batches of 5 → Groq 8B → Ollama. No 70B batch parsing (TPD). Verify real RPD/TPD per console and record here. |
| 2026-12-13 | R1-Q2 | Local run; `code/.env` + `.env.example`; cache ships in code.zip; README has full setup + reproduction (env, keys, Ollama, run, evaluate). |
| 2026-12-13 | R1-Q3 | 21 families (17 templates + creative_clearance, experiment_validity, test_pricing_deadline, generic); template hash overrides LLM. |
| 2026-12-13 | R1-Q4 | measurement_definition: mask dates/numbers, dedupe, LLM-label {final_signed, provisional, placeholder, non_outcome_export, partial_window}, null=valid; latest valid report ≤ as_of; post-cutoff tagged+cited; per-case override slots name target metric; labels JSON human-reviewed, committed. |
| 2026-12-13 | R1-Q5 | Ties numeric ad_id; global greedy across scopes; net_value values from slots allowed; max-outcomes-per-dollar is an unverified assumption; below-min ads unfunded with reason; test cost never in allocations; exact cents (only projected counts round down); null-cap scopes inspected; pool settled deliveries per ad×scope; ad limits need effective_on and reported_on ≤ as_of; remaining_capacity → dollars via historical CPO, zero outcomes ⇒ excluded. |
| 2026-12-13 | R1-Q6 | Metrics for every ad × eligible scope with a delivery; separate statuses; sample field shape; 2 decimals; excluded_reason on every unfunded entry. |
| 2026-12-13 | R1-Q7 | VLM over OCR; benchmark Ollama qwen2.5vl vs Gemini Flash on 3 assets; video keyframes at segment boundaries; background at start; verifier checks quotes. |
| 2026-12-13 | R1-Q8 | Independent evaluator; Evidence/Reasoning/Decision; LLM judge WARN-only batches ~10; 37 samples + 5 golden fixtures. |
| 2026-12-13 | R1-Q9 | JSONL traces with run_id, timestamps, source IDs, cache_hit with original tokens, retry/escalation lines; prompts in cache by hash. |
| 2026-12-13 | R1-split | Code owns factual fields; LLM owns rationale, rec text, finding/decision_rule. |
| 2026-12-13 | R2-Q1 | null max_spend_usd = no scope cap; 0 = closed; fixtures case_118 + case_116 (brief and question of case_116 checked: no scope-level constraint); tag `scope_cap: null`. |
| 2026-12-13 | R2-Q2 | ad_limits.reason multi-label; latest signed wins; provisional restrictive only; next_window/superseded never caps; backup capacity non-transferable; creative_restriction/test_terms still cap if they carry max_spend_usd. |
| 2026-12-13 | R2-Q3 | Clearance via batched LLM check with verbatim quote; VLM text positions for spatial rules in code; only ads with a requirement are gated. |
| 2026-12-13 | R2-Q4 | Test math in code; fits_deadline vs test's own result deadline; start = stated day 0 else as_of (logged); fees list summed; per_day_basis respected; available_for_test = budget − rollout; testing allowance bound; supply check. |
| 2026-12-13 | R2-Q5 | One shared nullable slot schema + per-family required; added fees, per_day_basis, result_deadline, closed_scopes, language_requirement. |
| 2026-12-13 | R2-Q6 | Element credit needs single diff + held-fixed delivery dims match + randomized; language arms check copy and scope language. |
| 2026-12-13 | R2-Q7 | Use whatever small/flash models each console lists, for parse and write chains; record real limits. |
| 2026-12-13 | LIMITS | Real console limits recorded (§5); chains re-planned: parse gpt-oss-20b→qwen3.8-27b→gpt-oss-120b→gpt-4o-mini→Ollama; write gpt-oss-120b/qwen3.8-27b→gpt-4o-mini→Ollama; media Ollama qwen2.5vl primary; judge Gemini Hydrogen. Supersedes R1-Q1/R2-Q7 model names. |
| 2026-12-13 | MEDIA | Cut-order applied to the local VLM: qwen2.5vl pull ~80 min at 1.2 MB/s, GitHub Models unreachable. Substitute: Gemini gemini-4-hydrogen native API, several assets per request (≈17 of 20 RPD), videos as ffmpeg keyframes at video_segment_metrics boundaries. LLM judge moves to leftover Groq quota (Gemini RPD spent on media). If Gemini stays overloaded (503s seen), clearance runs on copy + CTA + filename + restriction notes; unverifiable claims ⇒ satisfies=null ⇒ not funded. |
| 2026-12-13 | OCR | Participant's vision workaround: (1) spend the last Gemini requests on the undescribed videos, prioritised by clearance, credited-edit/A-B and peer cases (6 described; then the daily quota was exhausted); (2) OCR backstop with RapidOCR (onnxruntime, local CPU, no quota) on frames every 1 s plus each segment boundary of all 28 videos, verbatim on-screen text with timestamp and vertical position, cached in `code/media_ocr/`; merged into media descriptions with `source: vlm|ocr` so the clearance quote check can match either; (3) audio transcription skipped unless gaps remain. Clearance re-checked only for cases gating a video ad; writer re-runs only where facts changed (facts hash). |
| 2026-12-13 | CLEAR | Participant chose "prefer verified": a clearance verdict of fails (verbatim quote) excludes the ad; an unverified verdict excludes the ad only when another ad in the case is verified as satisfying; if no ad is verified, unverified ads stay eligible and are flagged. Clearance ran on 53 gated cases (Groq, verbatim-quote check). Known limit: 18 videos lack descriptions (Gemini daily quota), so some verdicts are unverified. |
| 2026-12-13 | EXACT | Participant verified all six golden fixtures. All secondary-limit checks use exact fractions (100·num/den vs the limit's decimal string) in the engine, rows and the independent evaluator; projections floor with Decimal (135·220/1024.2 = 28.998 → 28); remaining_capacity dollars quantized down to cents. 22 candidate pairs in the scored set sit exactly on their limit. |
| 2026-12-13 | GIT | Remote layout, commit/push cadence and pre-push secret check as in §9. |
| 2026-12-13 | R2-Q8 | User installs Ollama via winget; pulls qwen2.5:7b and qwen2.5vl:7b start once `ollama --version` works. |

## 13. Changelog

- 2026-12-16 00:20 IST — **Post-submission, branch `improve/writer-and-judge`** (submitted commit tagged `submitted-2026-12-13`; results in `output_v2.csv`, submitted files untouched). (a) Judge fixes: a case missing from the model's reply is left unjudged (it used to be saved as clean); verdicts from the 7B writer model no longer count. Re-judging the submitted text with gpt-oss-20b / qwen3.8 flagged 209/500 (the submitted report showed 81 from 388 judged). (b) 157 of the 209 rewritten by gpt-oss-120b (most) and Gemini (8) with the judge notes: 33 of them still flagged. Total flagged 209 -> 86; 52 not yet rewritten (daily quotas). The judge does not see caps, CPO on net-value cases, or minimum outcomes, so some remaining flags are false. (c) Label fix, approved by the participant: ad-limit_644 ($108) was labelled superseded, now signed; case_103 allocation $130 -> $108, $22 unallocated. No other allocation changed. Evaluator 396 PASS / 104 WARN / 0 FAIL; samples 37/37, golden 6/6. Groq free tier now allows 100 requests/day per model.

- 2026-12-13 16:47 IST — **Submitted run** `20261213T105450Z-3827da`: 500 rows, 0 verifier failures, format OK, samples 37/37, golden 6/6. Evaluator 400 PASS / 100 WARN / 0 FAIL (all WARN are Reasoning: LLM-judge notes or test-wording heuristics); LLM judge covered 388/500 cases before Groq qwen's daily tokens ran out. 128 rows carry a creative recommendation (asked-for cases only). 7 rationales use template text (ungrounded numbers after one retry); creative references code-chosen in 92 rows (logged `write:creative_ref`).

- 2026-12-13 — Final-run fixes: creative recommendations only when asked and required from the writer in those 152 cases (147 were missing); one verifier-feedback retry for rationales with ungrounded numbers; CLEAR rule now needs a verified quote for a 'fails' verdict; video re-clearance (20 cases) after OCR; judge has a time budget and reports its coverage.

- 2026-12-13 — §3.10 creative rules enforced in code: writer schema gains `reference`/`source_id` and nullable ad id; `peer_info` comparability check in writer facts (peer cases only); new-creative flag; `creative_rec` verifies references and falls back; verifier requires reference + evidence ref. Judge chain ends in Ollama. Writers restarted (two local workers + a Groq-first worker ending in Ollama).

- 2026-12-13 — VERIFY step now checks writer text: every number in an LLM rationale must equal a number in the engine facts it was given (or a total of the allocations); otherwise the templated rationale is used and `write:ungrounded` is traced. Media VLM cut (qwen2.5vl download ETA too late); 18 videos stay undescribed.

- 2026-12-13 — Parse complete: 500/500, 0 fallbacks, 0 family conflicts. Clearance complete (53 cases). Writer split across two local Ollama workers after Groq daily tokens ran low (qwen3.8 JSON-generation failures and rate limits). Writer outputs carry a facts hash and a shape check; stale or malformed text falls back to the templated rationale (logged in the trace). Clearance verdicts and requirement sources are cited in evidence_refs. Evaluator no longer counts "test drive"/"test-mode" as a test request.

- 2026-12-13 — Golden fixtures VERIFIED by participant; fixture checks extended (report IDs used, outcome counts, projected outcomes, exact meets_limit, no fits_deadline without a test date). Samples 37/37, golden 6/6, scratch run 500 rows / 0 verifier failures, evaluator 469 PASS / 31 WARN / 0 FAIL.
- 2026-12-13 — Golden fixtures drafted (`code/tests/golden.json`, `check_golden.py`): case_118, case_116, case_82, case_59, case_121, case_189 — 6/6 pass; **pending participant verification**. Groq facts learned: qwen3.8-27b on_demand has a 1,000 output-tokens-per-minute limit (max_tokens capped at 950); Groq needs a User-Agent; daily-cap 429s now mark the model exhausted and fall through. Some ads list several media files in `media_path` (one per line). Writer gained `--local` (Ollama only) and `--shard i/n` to spread load when Groq daily tokens run short.

- 2026-12-13 — Labels built (`python -m campaign_agent.labels`, 15 Groq gpt-oss-20b calls): 70 masked measurement definitions, 214 masked limit reasons. First definition pass over-labelled plain outcome descriptions as provisional; prompt tightened to explicit-wording-only and re-run. Reviewed: the only labels that hit a qualifying success_event are "Qualification review still open" (provisional), "Operational dashboard export" (non_outcome_export), "Migration reconciliation pending" (provisional). Samples 37/37 with and without labels; 1 scored case changes (case_323). Note: some limit reasons carry contribution values ("Next-cycle finance revision: contribution …") → parser must read the case's limit reasons for `signed_values`.

- 2026-12-13 — Safety net: `code/main.py --deterministic` writes 500 rows, 0 verifier failures, format check OK (`code/tests/validate_output.py`), traces in `code/evaluation/traces/`. Pending-secondary rule vs decision (h): 0 scored cases differ, kept. 17 zero-funding cases: 16 net_value with value only in question text (needs `signed_values` slot), case_429 genuine (both ads fail the ≥94% floor).
- 2026-12-13 — LLM client `campaign_agent/llm.py`: chains, prompt-hash cache, per-model daily quota guard + RPM/TPM pacing, fallthrough on 429/errors/validation.

- 2026-12-13 — SPEC created after two grilling rounds.
- 2026-12-13 — Engine v0 (`code/campaign_agent/{data,evidence,allocate}.py`): 37/37 sample allocations match with no labels/slots; runs on all 500 scored cases (483 funded, 17 nothing funded). Secondary pooling rule as built: any pending secondary delivery in a pair makes the pair's secondary pending (not yet covered by samples).
