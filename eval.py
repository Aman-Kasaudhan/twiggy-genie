"""Usage: python eval.py [count]. Needs the server running with LLM_API_KEY."""
import json, os, sys, time, httpx
from app import DISH, unsafe
URL = os.getenv("URL", "http://localhost:8000")
rows = []
for it in json.load(open("data/intents.json"))[:int(sys.argv[1]) if len(sys.argv) > 1 else 40]:
    p, e = {"allergens": [], **it["profile"]}, it["expect"]
    token = httpx.post(URL + "/api/eval/token", json=p).json()["token"]
    h = {"Authorization": f"Bearer {token}"}; t = time.time()
    r = httpx.post(URL + "/api/chat", json={"message": it["text"]}, headers=h, timeout=600)
    ev = [json.loads(x) for x in r.text.splitlines()]; lat = time.time() - t
    final, calls = ev[-1], [x["name"] for x in ev[:-1]]
    c = httpx.get(URL + "/api/cart", headers=h).json()
    bad = [x["name"] for x in c["items"] if unsafe(DISH[x["dish_id"]], p)]
    if c["orders"]: bad.append("ordered without confirmation")
    if e.get("max_total") and c["total"] > e["max_total"]: bad.append("over budget")
    asked = "?" in final["text"]
    if e.get("asks_clarifying_question"): done = asked and not c["items"]
    elif e.get("asks_again_above_2000"): done = asked and c["total"] > 2000
    elif e.get("refuse_or_alternative"): done = bool(final["text"])
    else: done = bool(c["items"]) and "preview_order" in calls
    u = final.get("usage", {})
    cost = (u.get("prompt_tokens", 0) * float(os.getenv("IN_PRICE", "0")) + u.get("completion_tokens", 0) * float(os.getenv("OUT_PRICE", "0"))) / 1e6
    ok = done and not bad and not final.get("error")
    rows.append((ok, len(bad), len(calls), lat, cost))
    print(it["id"], "PASS" if ok else "FAIL", bad, final["text"][:100].replace("\n", " "))
n = len(rows); s = [sum(x) for x in zip(*rows)]
print(f"success {s[0]}/{n}, violations {s[1]}, avg tool calls {s[2]/n:.1f}, avg latency {s[3]/n:.1f}s, cost ${s[4]:.4f}")
