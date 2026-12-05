"""Make the FAKE residents reply, so the dashboard moves on its own during the demo.
    python3 scripts/auto_replies.py
Real phones are never touched: only numbers that contain XXX (fake data) are replied for.
About 70% reply 1, 8% reply 2, the rest stay silent and get escalated."""
import random
import time

import _api

random.seed()
plan = {}   # phone -> (reply text or None, time to reply)
print("Watching for alerts. Press Ctrl+C to stop.")
while True:
    try:
        st = _api.get("/api/status")
    except Exception as e:
        print("Backend not reachable:", e)
        time.sleep(3)
        continue
    now = time.time()
    if not st["alert"] or st["alert"]["status"] != "active":
        plan.clear()
    else:
        for c in st["clusters"]:
            for p in c["people"]:
                if "XXX" not in p["phone"] or p["status"] != "alerted":
                    continue
                if p["phone"] not in plan:
                    r = random.random()
                    text = "1" if r < 0.70 else ("2" if r < 0.78 else None)
                    plan[p["phone"]] = (text, now + random.uniform(2, 12))
                text, when = plan[p["phone"]]
                if text and now >= when:
                    _api.post("/api/simulate/reply", {"phone": p["phone"], "text": text})
                    plan[p["phone"]] = (None, 0)
                    print(p["name"], "replied", text)
    time.sleep(1)
