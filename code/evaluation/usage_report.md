# Token usage and cost report

Run: final full-dataset run · requests: 500

All calls ran on free tiers (Groq, Gemini) or locally (Ollama): **actual cost $0.00**.
The list-price-equivalent column uses public pay-as-you-go prices for reference only.

## Per model

| provider | model | calls | input tokens | output tokens | total tokens | list-price equiv. USD |
|---|---|---|---|---|---|---|
| gemini | gemini-4-hydrogen | 15 | 140,189 | 33,602 | 173,791 | 0.0275 |
| groq | openai/gpt-oss-120b | 119 | 266,340 | 113,583 | 379,923 | 0.1251 |
| groq | openai/gpt-oss-20b | 184 | 243,700 | 73,716 | 317,416 | 0.0612 |
| groq | qwen/qwen3.8-27b | 105 | 240,066 | 40,646 | 280,712 | 0.0936 |
| ollama | qwen2.5:7b | 290 | 467,276 | 140,286 | 607,562 | 0.0000 |
| **total** | | **713** | **1,357,571** | **401,833** | **1,759,404** | **0.3074** |

## Per pipeline step

| step | provider | model | calls | input | output |
|---|---|---|---|---|---|
| clearance | groq | openai/gpt-oss-120b | 9 | 13,767 | 6,745 |
| clearance | groq | openai/gpt-oss-20b | 9 | 16,051 | 6,766 |
| clearance | groq | qwen/qwen3.8-27b | 14 | 19,536 | 2,636 |
| clearance | ollama | qwen2.5:7b | 4 | 8,639 | 816 |
| judge (evaluator) | groq | openai/gpt-oss-20b | 103 | 107,467 | 23,006 |
| judge (evaluator) | groq | qwen/qwen3.8-27b | 88 | 216,935 | 36,984 |
| labels | groq | openai/gpt-oss-20b | 19 | 17,061 | 9,324 |
| media | gemini | gemini-4-hydrogen | 13 | 132,057 | 31,119 |
| parse | groq | openai/gpt-oss-120b | 53 | 109,843 | 55,449 |
| parse | groq | openai/gpt-oss-20b | 53 | 103,121 | 34,620 |
| parse | groq | qwen/qwen3.8-27b | 1 | 995 | 323 |
| parse | ollama | qwen2.5:7b | 3 | 4,112 | 1,703 |
| write | gemini | gemini-4-hydrogen | 2 | 8,132 | 2,483 |
| write | groq | openai/gpt-oss-120b | 57 | 142,730 | 51,389 |
| write | groq | qwen/qwen3.8-27b | 2 | 2,600 | 703 |
| write | ollama | qwen2.5:7b | 283 | 454,525 | 137,767 |

## Averages

- Total tokens: 1,759,404 (1,357,571 input, 401,833 output) over 713 model calls.
- Average tokens per request: 3,518.8; calls per request: 1.43.
- Estimated total cost: $0.00 actual; list-price equivalent $0.3074.
- Estimated cost per request: $0.00 actual; list-price equivalent $0.000615.

## All attempts today (client quota ledger)

The tables above count the calls whose outputs the submitted run uses. The client's own ledger (`code/cache/quota_usage.json`, every request it sent, including superseded writer passes, retries and refused requests) shows the full spend:

| provider | model | requests | tokens (estimated in + actual out) |
|---|---|---|---|
| gemini | gemini-4-hydrogen | 20 | 163,433 |
| groq | openai/gpt-oss-120b | 66 | 182,971 |
| groq | openai/gpt-oss-20b | 78 | 182,906 |
| groq | qwen/qwen3.8-27b | 37 | 70,825 |
| ollama | qwen2.5:7b | 545 | 1,139,785 |
| gemini | gemini-4-hydrogen | 3 | 14,373 |
| groq | openai/gpt-oss-120b | 51 | 182,748 |

The ledger covers the agent's client; the evaluator's judge calls are counted from `evaluation/judge_cache/`. OCR (`campaign_agent/ocr.py`, RapidOCR on CPU, 28 videos) makes no model-API calls and is not counted as tokens.

## Notes

- Batched calls (parse 5 cases, writer 1–5, clearance 1–3, media 5–6 assets, judge 10) are counted once.
- Reruns replay the prompt-hash cache in `code/cache/llm/` at $0; tokens above are the original live counts.
- Fallthrough attempts (429s, validation failures, unreachable providers): 407; their token use is included only when the provider returned a response (validation failures).
- The evaluator's deterministic checks use no model calls; its LLM judge is listed as its own step.
