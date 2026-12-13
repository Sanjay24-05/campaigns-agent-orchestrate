# Token usage and cost report

Run: final full-dataset run · requests: 500

All calls ran on free tiers (Groq, Gemini) or locally (Ollama): **actual cost $0.00**.
The list-price-equivalent column uses public pay-as-you-go prices for reference only.

## Per model

| provider | model | calls | input tokens | output tokens | total tokens | list-price equiv. USD |
|---|---|---|---|---|---|---|
| gemini | gemini-4-hydrogen | 12 | 111,292 | 27,819 | 139,111 | 0.0223 |
| groq | openai/gpt-oss-120b | 67 | 132,614 | 67,003 | 199,617 | 0.0701 |
| groq | openai/gpt-oss-20b | 81 | 136,233 | 50,710 | 186,943 | 0.0390 |
| groq | qwen/qwen3.8-27b | 5 | 6,381 | 2,592 | 8,973 | 0.0034 |
| ollama | qwen2.5:7b | 56 | 135,177 | 46,263 | 181,440 | 0.0000 |
| **total** | | **221** | **521,697** | **194,387** | **716,084** | **0.1348** |

## Per pipeline step

| step | provider | model | calls | input | output |
|---|---|---|---|---|---|
| clearance | groq | openai/gpt-oss-120b | 9 | 13,374 | 7,692 |
| clearance | groq | openai/gpt-oss-20b | 9 | 16,051 | 6,766 |
| labels | groq | openai/gpt-oss-20b | 19 | 17,061 | 9,324 |
| media | gemini | gemini-4-hydrogen | 12 | 111,292 | 27,819 |
| parse | groq | openai/gpt-oss-120b | 53 | 109,843 | 55,449 |
| parse | groq | openai/gpt-oss-20b | 53 | 103,121 | 34,620 |
| parse | groq | qwen/qwen3.8-27b | 1 | 995 | 323 |
| parse | ollama | qwen2.5:7b | 3 | 4,112 | 1,703 |
| write | groq | openai/gpt-oss-120b | 5 | 9,397 | 3,862 |
| write | groq | qwen/qwen3.8-27b | 4 | 5,386 | 2,269 |
| write | ollama | qwen2.5:7b | 53 | 131,065 | 44,560 |

## Averages

- Total tokens: 716,084 (521,697 input, 194,387 output) over 221 model calls.
- Average tokens per request: 1,432.2; calls per request: 0.44.
- Estimated total cost: $0.00 actual; list-price equivalent $0.1348.
- Estimated cost per request: $0.00 actual; list-price equivalent $0.000270.

## Notes

- Batched calls (parse 5 cases, writer 5, clearance 3, media 5–6 assets, judge 10) are counted once.
- Reruns replay the prompt-hash cache in `code/cache/llm/` at $0; tokens above are the original live counts.
- Fallthrough attempts (429s, validation failures, unreachable providers): 247; their token use is included only when the provider returned a response (validation failures).
- The evaluator's deterministic checks use no model calls; its LLM judge is listed as its own step.
