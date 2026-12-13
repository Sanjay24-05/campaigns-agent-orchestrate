# Token usage and cost report

Run: final full-dataset run · requests: 500

All calls ran on free tiers (Groq, Gemini) or locally (Ollama): **actual cost $0.00**.
The list-price-equivalent column uses public pay-as-you-go prices for reference only.

## Per model

| provider | model | calls | input tokens | output tokens | total tokens | list-price equiv. USD |
|---|---|---|---|---|---|---|
| gemini | gemini-4-hydrogen | 13 | 132,057 | 31,119 | 163,176 | 0.0257 |
| groq | openai/gpt-oss-120b | 69 | 136,152 | 65,603 | 201,755 | 0.0696 |
| groq | openai/gpt-oss-20b | 88 | 164,993 | 55,920 | 220,913 | 0.0445 |
| groq | qwen/qwen3.8-27b | 39 | 112,311 | 18,952 | 131,263 | 0.0438 |
| ollama | qwen2.5:7b | 439 | 724,401 | 199,176 | 923,577 | 0.0000 |
| **total** | | **648** | **1,269,914** | **370,770** | **1,640,684** | **0.1835** |

## Per pipeline step

| step | provider | model | calls | input | output |
|---|---|---|---|---|---|
| clearance | groq | openai/gpt-oss-120b | 9 | 13,767 | 6,745 |
| clearance | groq | openai/gpt-oss-20b | 9 | 16,051 | 6,766 |
| clearance | groq | qwen/qwen3.8-27b | 14 | 19,536 | 2,636 |
| clearance | ollama | qwen2.5:7b | 4 | 8,639 | 816 |
| judge (evaluator) | groq | openai/gpt-oss-120b | 1 | 3,870 | 710 |
| judge (evaluator) | groq | openai/gpt-oss-20b | 7 | 28,760 | 5,210 |
| judge (evaluator) | groq | qwen/qwen3.8-27b | 22 | 89,180 | 15,290 |
| judge (evaluator) | ollama | qwen2.5:7b | 19 | 75,922 | 5,058 |
| labels | groq | openai/gpt-oss-20b | 19 | 17,061 | 9,324 |
| media | gemini | gemini-4-hydrogen | 13 | 132,057 | 31,119 |
| parse | groq | openai/gpt-oss-120b | 53 | 109,843 | 55,449 |
| parse | groq | openai/gpt-oss-20b | 53 | 103,121 | 34,620 |
| parse | groq | qwen/qwen3.8-27b | 1 | 995 | 323 |
| parse | ollama | qwen2.5:7b | 3 | 4,112 | 1,703 |
| write | groq | openai/gpt-oss-120b | 6 | 8,672 | 2,699 |
| write | groq | qwen/qwen3.8-27b | 2 | 2,600 | 703 |
| write | ollama | qwen2.5:7b | 413 | 635,728 | 191,599 |

## Averages

- Total tokens: 1,640,684 (1,269,914 input, 370,770 output) over 648 model calls.
- Average tokens per request: 3,281.4; calls per request: 1.30.
- Estimated total cost: $0.00 actual; list-price equivalent $0.1835.
- Estimated cost per request: $0.00 actual; list-price equivalent $0.000367.

## All attempts today (client quota ledger)

The tables above count the calls whose outputs the submitted run uses. The client's own ledger (`code/cache/quota_usage.json`, every request it sent, including superseded writer passes, retries and refused requests) shows the full spend:

| provider | model | requests | tokens (estimated in + actual out) |
|---|---|---|---|
| gemini | gemini-4-hydrogen | 20 | 163,433 |
| groq | openai/gpt-oss-120b | 66 | 182,971 |
| groq | openai/gpt-oss-20b | 78 | 182,906 |
| groq | qwen/qwen3.8-27b | 37 | 70,825 |
| ollama | qwen2.5:7b | 545 | 1,139,785 |

The ledger covers the agent's client; the evaluator's judge calls are counted from `evaluation/judge_cache/`. OCR (`campaign_agent/ocr.py`, RapidOCR on CPU, 28 videos) makes no model-API calls and is not counted as tokens.

## Notes

- Batched calls (parse 5 cases, writer 1–5, clearance 1–3, media 5–6 assets, judge 10) are counted once.
- Reruns replay the prompt-hash cache in `code/cache/llm/` at $0; tokens above are the original live counts.
- Fallthrough attempts (429s, validation failures, unreachable providers): 526; their token use is included only when the provider returned a response (validation failures).
- The evaluator's deterministic checks use no model calls; its LLM judge is listed as its own step.
