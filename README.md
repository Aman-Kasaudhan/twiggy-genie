# Twiggy Genie
    pip install -r requirements.txt
    export LLM_API_KEY=...      # Groq by default; set LLM_BASE_URL / LLM_MODEL for another
    python app.py               # web: http://localhost:8000  MCP: /mcp
    pytest                      # guardrail tests
    python eval.py              # all 40 intents (set IN_PRICE, OUT_PRICE per 1M tokens for cost)

Test token:

    curl -X POST localhost:8000/api/eval/token -d '{"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":500}'

MCP Inspector: `npx @modelcontextprotocol/inspector`, Streamable HTTP, URL `http://localhost:8000/mcp`, header `Authorization: Bearer <token>`.

New features: `suggest_meals` (safe combos within budget, preferring past restaurants), voice input, Hinglish.

Settings: `ENFORCE_HOURS=1` also applies opening hours (IST); `STEP_SECONDS` sets simulator speed; `PORT`, `DB`.

## Eval results
Not run yet. Paste the output of `python eval.py` here.
