# Token usage and cost report

Run: final full-dataset run · requests: 500

All calls ran on free tiers (Groq, Gemini) or locally (Ollama): **actual cost $0.00**.
The list-price-equivalent column uses public pay-as-you-go prices for reference only.

## Per model

| provider | model | calls | input tokens | output tokens | total tokens | list-price equiv. USD |
|---|---|---|---|---|---|---|
| groq | openai/gpt-oss-120b | 19 | 40,605 | 20,938 | 61,543 | 0.0218 |
| groq | openai/gpt-oss-20b | 38 | 52,572 | 21,732 | 74,304 | 0.0161 |
| **total** | | **57** | **93,177** | **42,670** | **135,847** | **0.0379** |

## Per pipeline step

| step | provider | model | calls | input | output |
|---|---|---|---|---|---|
| labels | groq | openai/gpt-oss-20b | 19 | 17,061 | 9,324 |
| parse | groq | openai/gpt-oss-120b | 18 | 37,686 | 19,559 |
| parse | groq | openai/gpt-oss-20b | 19 | 35,511 | 12,408 |
| write | groq | openai/gpt-oss-120b | 1 | 2,919 | 1,379 |

## Averages

- Total tokens: 135,847 (93,177 input, 42,670 output) over 57 model calls.
- Average tokens per request: 271.7; calls per request: 0.11.
- Estimated total cost: $0.00 actual; list-price equivalent $0.0379.
- Estimated cost per request: $0.00 actual; list-price equivalent $0.000076.

## Notes

- Batched calls (parse 5 cases, writer 5, clearance 3, media 5–6 assets, judge 10) are counted once.
- Reruns replay the prompt-hash cache in `code/cache/llm/` at $0; tokens above are the original live counts.
- Fallthrough attempts (429s, validation failures, unreachable providers): 125; their token use is included only when the provider returned a response (validation failures).
- The evaluator's deterministic checks use no model calls; its LLM judge is listed as its own step.
