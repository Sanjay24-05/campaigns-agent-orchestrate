# Token usage and cost report

Run: final full-dataset run · requests: 500

All calls ran on free tiers (Groq, Gemini) or locally (Ollama): **actual cost $0.00**.
The list-price-equivalent column uses public pay-as-you-go prices for reference only.

## Per model

| provider | model | calls | input tokens | output tokens | total tokens | list-price equiv. USD |
|---|---|---|---|---|---|---|
| gemini | gemini-4-hydrogen | 13 | 132,057 | 31,119 | 163,176 | 0.0257 |
| groq | openai/gpt-oss-120b | 68 | 132,661 | 65,175 | 197,836 | 0.0688 |
| groq | openai/gpt-oss-20b | 81 | 136,233 | 50,710 | 186,943 | 0.0390 |
| groq | qwen/qwen3.8-27b | 21 | 39,288 | 7,299 | 46,587 | 0.0157 |
| ollama | qwen2.5:7b | 307 | 561,904 | 177,923 | 739,827 | 0.0000 |
| **total** | | **490** | **1,002,143** | **332,226** | **1,334,369** | **0.1491** |

## Per pipeline step

| step | provider | model | calls | input | output |
|---|---|---|---|---|---|
| clearance | groq | openai/gpt-oss-120b | 9 | 13,767 | 6,745 |
| clearance | groq | openai/gpt-oss-20b | 9 | 16,051 | 6,766 |
| clearance | groq | qwen/qwen3.8-27b | 14 | 19,536 | 2,636 |
| clearance | ollama | qwen2.5:7b | 4 | 8,639 | 816 |
| judge (evaluator) | groq | qwen/qwen3.8-27b | 4 | 15,830 | 2,990 |
| labels | groq | openai/gpt-oss-20b | 19 | 17,061 | 9,324 |
| media | gemini | gemini-4-hydrogen | 13 | 132,057 | 31,119 |
| parse | groq | openai/gpt-oss-120b | 53 | 109,843 | 55,449 |
| parse | groq | openai/gpt-oss-20b | 53 | 103,121 | 34,620 |
| parse | groq | qwen/qwen3.8-27b | 1 | 995 | 323 |
| parse | ollama | qwen2.5:7b | 3 | 4,112 | 1,703 |
| write | groq | openai/gpt-oss-120b | 6 | 9,051 | 2,981 |
| write | groq | qwen/qwen3.8-27b | 2 | 2,927 | 1,350 |
| write | ollama | qwen2.5:7b | 300 | 549,153 | 175,404 |

## Averages

- Total tokens: 1,334,369 (1,002,143 input, 332,226 output) over 490 model calls.
- Average tokens per request: 2,668.7; calls per request: 0.98.
- Estimated total cost: $0.00 actual; list-price equivalent $0.1491.
- Estimated cost per request: $0.00 actual; list-price equivalent $0.000298.

## All attempts today (client quota ledger)

The tables above count the calls whose outputs the submitted run uses. The client's own ledger (`code/cache/quota_usage.json`, every request it sent, including superseded writer passes, retries and refused requests) shows the full spend:

| provider | model | requests | tokens (estimated in + actual out) |
|---|---|---|---|
| gemini | gemini-4-hydrogen | 20 | 163,433 |
| groq | openai/gpt-oss-120b | 65 | 181,173 |
| groq | openai/gpt-oss-20b | 78 | 182,906 |
| groq | qwen/qwen3.8-27b | 35 | 67,166 |
| ollama | qwen2.5:7b | 346 | 837,877 |

The ledger covers the agent's client; the evaluator's judge calls are counted from `evaluation/judge_cache/`. OCR (`campaign_agent/ocr.py`, RapidOCR on CPU, 28 videos) makes no model-API calls and is not counted as tokens.

## Notes

- Batched calls (parse 5 cases, writer 1–5, clearance 1–3, media 5–6 assets, judge 10) are counted once.
- Reruns replay the prompt-hash cache in `code/cache/llm/` at $0; tokens above are the original live counts.
- Fallthrough attempts (429s, validation failures, unreachable providers): 433; their token use is included only when the provider returned a response (validation failures).
- The evaluator's deterministic checks use no model calls; its LLM judge is listed as its own step.
