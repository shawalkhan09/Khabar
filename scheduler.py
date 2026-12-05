"""Runs the escalation clock: calls logic.tick() once a second."""
import threading
import time

import logic
import state


def start():
    def loop():
        while True:
            try:
                logic.tick()
            except Exception as e:
                state.add_log("system", "Scheduler error: %s" % str(e)[:80])
            time.sleep(1)

    threading.Thread(target=loop, daemon=True).start()
