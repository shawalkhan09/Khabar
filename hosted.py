"""Hosted demo entry point (for a public link):
    gunicorn hosted:app --workers 1 --threads 4

Stub gateway (nothing is ever sent to a phone) plus fake residents who reply on their own,
so a judge can open the dashboard, click Trigger / Force broadcast and watch it move.
Must run with ONE worker, because the state is kept in memory."""
import os
import random
import threading
import time

os.environ.setdefault("GATEWAY_MODE", "stub")

import logic  # noqa: E402
import state  # noqa: E402
from app import create_app  # noqa: E402

app = create_app(start_threads=True)


def _autoreply():
    plan = {}  # phone -> (reply text or None, time to reply)
    while True:
        todo = []
        try:
            with state.LOCK:
                a = state.STATE["alert"]
                if not (a and a["status"] == "active"):
                    plan.clear()
                else:
                    now = time.time()
                    for p in state.STATE["people"]:
                        if "XXX" not in p["phone"] or p["status"] != "alerted":
                            continue
                        if p["phone"] not in plan:
                            r = random.random()
                            plan[p["phone"]] = ("1" if r < 0.70 else ("2" if r < 0.78 else None),
                                                now + random.uniform(2, 12))
                        text, when = plan[p["phone"]]
                        if text and now >= when:
                            todo.append((p["phone"], text))
                            plan[p["phone"]] = (None, 0)
            for phone, text in todo:
                logic.handle_incoming(phone, text)
        except Exception as e:
            state.add_log("system", "Auto-reply error: %s" % str(e)[:80])
        time.sleep(1)


threading.Thread(target=_autoreply, daemon=True).start()
