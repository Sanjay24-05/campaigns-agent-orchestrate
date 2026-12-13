"""One tiny JSON-schema call per provider/model. Prints OK/fail, latency, tokens. Never prints keys."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from campaign_agent import llm

SCHEMA = {"type": "object", "properties": {"answer": {"type": "integer"}, "word": {"type": "string"}},
          "required": ["answer", "word"], "additionalProperties": False}
MSG = [{"role": "system", "content": "Reply with JSON only."},
       {"role": "user", "content": 'Return {"answer": 2+3, "word": "ok"} as JSON.'}]
targets = [("groq", "openai/gpt-oss-20b"), ("groq", "qwen/qwen3.8-27b"), ("groq", "openai/gpt-oss-120b"),
           ("github", "openai/gpt-4o-mini"), ("gemini", "gemini-4-hydrogen"), ("ollama", "qwen2.5:7b")]
only = sys.argv[1:] or None
print("| provider | model | result | latency ms | tokens in/out |\n|---|---|---|---|---|")
for p, m in targets:
    if only and p not in only:
        continue
    try:
        r = llm.call_one(p, m, MSG, SCHEMA, max_tokens=300, use_cache=False)
        ok = isinstance(r.data, dict) and r.data.get("answer") == 5
        print(f"| {p} | {m} | {'OK' if ok else 'BAD ' + r.text[:60]!r} | {r.latency_ms} | {r.tokens_in}/{r.tokens_out} |")
    except Exception as e:
        print(f"| {p} | {m} | FAIL {type(e).__name__}: {str(e)[:120]} | - | - |")
