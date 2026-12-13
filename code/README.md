# Campaign budget agent — "Are the Campaigns Working?"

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
| `Dataset` queries (`campaign_agent/data.py`) | case scopes, deliveries, outcome/secondary reports, ad limits, A/B arms, video segments, briefs |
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
request ─► PARSE (LLM)   family + grounded rule slots
        ─► RETRIEVE (code) brief, case scopes, deliveries, outcome/secondary reports, ad limits, A/B arms, media
        ─► DECIDE (code)   eligibility, clearance gate, ranking, caps, allocation, metrics, test cost/timing
        ─► WRITE (LLM)     rationale, comparison findings, proposed-test design text, creative edit text
        ─► VERIFY (code)   eligibility, caps, budget reconciliation, cited IDs, metric consistency
```

The LLM never computes allocations or arithmetic: every number, ID and status in `output.csv` comes from code. See `../SPEC.md`
for the full rules and the dated decision log.

## Layout

| Path | What |
| --- | --- |
| `main.py` | Entry point: writes `output.csv` and per-case traces |
| `campaign_agent/data.py` | Loads the kickoff sqlite/CSV/brief files |
| `campaign_agent/evidence.py` | Report selection at the `as_of` cutoff, tagging (pending, post-cutoff, flagged definitions), pooling |
| `campaign_agent/allocate.py` | Ad-limit selection, ranking per objective, greedy allocation, full-budget blocks |
| `campaign_agent/parser.py` | LLM slot extraction with code grounding (numbers/dates must appear in the text, IDs must exist) |
| `campaign_agent/labels.py` | One-off LLM labels for report definitions and limit reasons (`labels/`, human-reviewed) |
| `campaign_agent/media.py` | Media descriptions (images + video keyframes at segment boundaries) → `media_desc/` |
| `campaign_agent/clearance.py` | Creative clearance: LLM verdict + verbatim quote checked in code |
| `campaign_agent/testplan.py` | Proposed-test cost, budget fit, supply and timing |
| `campaign_agent/writer.py` | LLM narrative from engine facts |
| `campaign_agent/rows.py`, `verify.py`, `pipeline.py` | Output rows, agent-side verifier, JSONL traces |
| `campaign_agent/llm.py` | Provider client: JSON schema, prompt-hash cache, quota guard, pacing, fallthrough |
| `evaluation/main.py` | Independent evaluator (re-implemented from raw sqlite) → `evaluation/evaluation.md` |
| `evaluation/judge.py` | WARN-only LLM judge used by the evaluator |
| `evaluation/usage_report.py` | Builds `evaluation/usage_report.md` |
| `evaluation/traces/` | One JSONL trace per scored case (+ `_media.jsonl`) |
| `cache/` | Prompt-hash LLM cache, parsed slots, writer text, clearance results (replayed at $0) |
| `tests/` | `check_samples.py` (37 worked samples), `validate_output.py` (format), `smoke_llm.py` (providers) |

## Setup

Python 3.11+ (developed on 3.14). Reproducing `output.csv` needs only the standard library.
Regenerating media evidence also needs `ffmpeg`/`ffprobe` and, for the OCR pass, `pip install -r code/requirements-media.txt`.

```bash
cp code/.env.example code/.env      # optional: only needed to call models live
```

`code/.env` holds `groq_api_key`, `gemini_api_key`, `github_api_key` (names read case-insensitively; never commit it).
Without keys the run replays `code/cache/` (the committed results of the original run); with neither keys nor cache
it falls back to deterministic rules and still writes one valid row per request.

Optional local fallback model (used only when cloud quotas run out):

```bash
ollama pull qwen2.5:7b              # served at http://localhost:11434
```

## Reproduce `output.csv`

From the repository root, with the kickoff `dataset/` folder in place:

```bash
python code/main.py                 # -> output.csv + code/evaluation/traces/*.jsonl
python code/tests/validate_output.py
python code/tests/check_samples.py  # 37/37 sample allocations
python code/evaluation/main.py --judge 100   # -> code/evaluation/evaluation.md
python code/evaluation/usage_report.py       # -> code/evaluation/usage_report.md
```

To regenerate the LLM artifacts from scratch (uses free-tier quota; delete the matching cache files first):

```bash
cd code
python -m campaign_agent.labels     # labels/*.json   (review before use)
python -m campaign_agent.media      # media_desc/*.json (Gemini, batched)
python -m campaign_agent.ocr        # media_ocr/*.json  (RapidOCR on video frames, local)
python -m campaign_agent.parser     # cache/slots.json
python -m campaign_agent.clearance  # cache/clearance.json
python -m campaign_agent.writer     # cache/writer.json  (--local: Ollama only; --reverse / --shard i/n to split work)
```

Writer text is stored with a hash of the facts it was written from. If the plan behind a case changes later, or the
stored text has the wrong shape, the pipeline uses the templated rationale for that case and records
`write:stale` / `write:malformed` in its trace instead of publishing text that no longer matches the numbers.

## How comparison results are used

- **Completed A/B tests** (`ab_tests`): for each comparison touching the case's deliveries and reported by `as_of`,
  both arms are recomputed from their own delivery reports (spend, qualifying outcomes, CPO, secondary rate, pending
  parts). The finding states which arm met the secondary limit and whether it changes funding. Funding itself
  follows the per-(ad, scope) evidence; a test arm that is cheaper but fails or has a pending secondary is not funded.
- **Proposed tests**: when the request asks for one (or gives test terms), code prices it (2 arms × per-arm media +
  one-time fees), compares it with `budget − rollout allocations` and the brief's testing allowance, checks recipient
  supply and, when a result date is required, computes the result date (start = day 0, + delivery days + review days).
  Test cost never enters `allocations_json` or `unallocated_budget_usd`.

## How the evaluator reviews decisions

`evaluation/main.py` imports nothing from the agent. It reloads the raw sqlite files and, per case, checks:
**Evidence** (cited IDs exist, scopes belong to the case, no post-cutoff report used, trace shows retrieval),
**Reasoning** (CPO and secondary rates recomputed and compared, `meets_limit` consistent, analyzed comparisons
match `ab_tests` arms, proposed-test arithmetic), **Decision** (eligible in-case scopes, settled secondary within
limit, scope caps and ad limits, budget reconciliation). An optional LLM judge adds WARN-only notes on narrative
claims that the structured fields do not support. Verdict per case: PASS / WARN / FAIL.

## Models, cost and nondeterminism

- Parse/labels/clearance: Groq `openai/gpt-oss-20b` → `openai/gpt-oss-120b` → `qwen/qwen3.8-27b` (escalation)
  → GitHub `gpt-4o-mini` → Ollama `qwen2.5:7b`. Writer: `gpt-oss-120b` → `gpt-oss-20b` → `qwen3.8-27b` → … ;
  in the submitted run most writer text came from local Ollama `qwen2.5:7b` after Groq's daily token caps were
  reached. Media: Gemini `gemini-4-hydrogen` (batched). Judge: Groq. GitHub Models was unreachable from the build
  machine and stays in the chains only as a fail-fast member.
- Creative clearance (rule CLEAR): an ad whose creative verifiably fails a placement requirement (verbatim quote
  checked in code) is excluded; an unverified ad is excluded only if another ad in the case is verified as meeting
  it; otherwise unverified ads stay eligible and the case notes it.
- Media evidence: all 60 images and 16 of 28 videos have a Gemini description; the other 12 videos were not described
  because the Gemini free-tier daily quota ran out. Every video also has local OCR of its on-screen text (a frame
  each second plus each reported segment boundary), merged with the description and tagged `source: vlm|ocr`;
  for the 12 OCR-only videos, scenes without text (people, products, actions) are not described.
- All free tier or local: actual cost $0. `evaluation/usage_report.md` lists calls and tokens per model and step.
- Temperature 0 (and seed 42 where supported), but hosted models are not bit-for-bit deterministic. The committed
  cache makes reruns reproducible: same prompts → same cached responses → same `output.csv`.
- Free-tier limits (per day): Groq 1K requests / 200K tokens per model; Gemini 20 requests. The client paces
  requests, tracks daily use and falls through the chain before a cap.
