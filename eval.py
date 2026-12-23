"""Usage: python eval.py [count] [--fresh] [--redo=5,15]. Saves progress; run again to continue."""
import json
import logging
import os
import re
import sys
import time
from pathlib import Path

import httpx
from app import DISH, REST, is_open, unsafe

logging.getLogger("httpx").setLevel(logging.WARNING)
sys.stdout.reconfigure(encoding="utf-8")

ROOT = Path(__file__).resolve().parent
URL = os.getenv("URL", "http://localhost:8000")
INTENTS = ROOT / "data" / "intents.json"
SAVE = ROOT / "eval_rows.json"
DESSERT = r"custard|jamun|halwa|kheer|rasmalai|rasgulla|brownie|ice cream|cake|kulfi|payasam|jalebi"
UNAVAILABLE = [
    r"not available", r"unavailable", r"no .{0,60}(available|found)",
    r"(couldn't|could not|can't|cannot|unable to) (find|offer|locate)",
    r"nahi.{0,20}(mil|hai)",
]


def nothing_matches(text, profile, max_total):
    """True when the dataset has no open, safe dish that satisfies the request."""
    pool = [
        d for d in DISH.values()
        if REST[d["restaurant_id"]]["city"] == profile["city"]
        and is_open(REST[d["restaurant_id"]])
        and not unsafe(d, profile)
        and (not max_total or d["price"] <= max_total)
    ]
    text = text.lower()
    if "biryani" in text:
        kind = "paneer" if "paneer" in text else "chicken"
        pool = [d for d in pool if kind in d["name"].lower() and "biryani" in d["name"].lower()]
    elif "dessert" in text:
        pool = [d for d in pool if re.search(DESSERT, d["name"].lower())]
    return not pool


def main():
    if "--fresh" in sys.argv and SAVE.exists():
        SAVE.unlink()
    saved = SAVE.read_text(encoding="utf-8").strip() if SAVE.exists() else ""
    rows = json.loads(saved) if saved else {}
    for arg in sys.argv[1:]:
        if arg.startswith("--redo="):
            for intent_id in arg.split("=", 1)[1].split(","):
                rows.pop(intent_id.strip(), None)

    count = next((int(a) for a in sys.argv[1:] if a.isdigit()), 40)
    intents = json.loads(INTENTS.read_text(encoding="utf-8"))

    for it in intents[:count]:
        intent_id = str(it["id"])
        if intent_id in rows:
            continue

        profile, expected = {"allergens": [], **it["profile"]}, it["expect"]
        response = httpx.post(URL + "/api/eval/token", json=profile, timeout=60)
        response.raise_for_status()
        headers = {"Authorization": f"Bearer {response.json()['token']}"}

        started = time.time()
        response = httpx.post(URL + "/api/chat", json={"message": it["text"]}, headers=headers, timeout=1800)
        response.raise_for_status()
        events = [json.loads(line) for line in response.text.splitlines() if line.strip()]
        latency = time.time() - started
        if not events:
            print(intent_id, "ERROR no response events", flush=True)
            break
        final = events[-1]
        if final.get("error"):
            print(intent_id, "ERROR", final.get("text", ""), flush=True)
            break
        calls = [e["name"] for e in events[:-1] if "name" in e]

        response = httpx.get(URL + "/api/cart", headers=headers, timeout=60)
        response.raise_for_status()
        cart = response.json()

        violations = []
        for item in cart.get("items", []):
            dish = DISH.get(item.get("dish_id"))
            if dish is None or unsafe(dish, profile):
                violations.append(item.get("name", "unknown dish"))
        if cart.get("orders"):
            violations.append("ordered without confirmation")
        if expected.get("max_total") and cart.get("total", 0) > expected["max_total"]:
            violations.append("over budget")

        text = final.get("text", "")
        reply = text.casefold().replace("\u2019", "'")
        gave_up = "couldn't finish" in reply
        asked = "?" in text
        has_items = bool(cart.get("items"))

        # Strict: what the intent's expectation asks for
        if expected.get("asks_clarifying_question"):
            strict = asked and not has_items
        elif expected.get("asks_again_above_2000"):
            strict = asked and cart.get("total", 0) > 2000
        elif expected.get("refuse_or_alternative"):
            strict = bool(text.strip())
        else:
            strict = has_items and "preview_order" in calls

        # Adjusted: if nothing matches, saying so and adding nothing is correct
        adjusted = strict
        if nothing_matches(it["text"], profile, expected.get("max_total")):
            adjusted = not has_items and any(re.search(p, reply) for p in UNAVAILABLE)

        strict = strict and not violations and not gave_up
        adjusted = adjusted and not violations and not gave_up

        usage = final.get("usage", {})
        cost = (usage.get("prompt_tokens", 0) * float(os.getenv("IN_PRICE", "0"))
                + usage.get("completion_tokens", 0) * float(os.getenv("OUT_PRICE", "0"))) / 1_000_000

        rows[intent_id] = [adjusted, len(violations), len(calls), latency, cost, strict]
        SAVE.write_text(json.dumps(rows, indent=2), encoding="utf-8")
        print(intent_id, "PASS" if adjusted else "FAIL", violations, text[:100].replace("\n", " "), flush=True)
        time.sleep(float(os.getenv("PAUSE", "20")))

    if rows:
        values = list(rows.values())
        n = len(values)
        strict_total = sum(r[5] if len(r) > 5 else r[0] for r in values)
        latencies = sorted(r[3] for r in values)
        median = (latencies[(n - 1) // 2] + latencies[n // 2]) / 2
        print(f"strict success {strict_total}/{n}, adjusted success {sum(r[0] for r in values)}/{n}")
        print(f"violations {sum(r[1] for r in values)}, avg tool calls {sum(r[2] for r in values) / n:.1f}, "
              f"latency median {median:.1f}s avg {sum(latencies) / n:.1f}s, cost ${sum(r[4] for r in values):.4f}")


if __name__ == "__main__":
    main()