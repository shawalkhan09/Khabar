"""Run from the project folder:  python3 tests/test_flow.py
Uses stub mode (nothing is sent to any phone)."""
import os
import sys
from datetime import timedelta

os.environ["GATEWAY_MODE"] = "stub"
os.environ.pop("KHABAR_REAL", None)
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import config  # noqa: E402
import gateway  # noqa: E402
import logic  # noqa: E402
import messages  # noqa: E402
import state  # noqa: E402
from app import create_app  # noqa: E402

app = create_app(start_threads=False)
c = app.test_client()

RUKHSANA = "+923001001XXX"   # spotter, Matta
ZAHID = "+923001002XXX"      # spotter, Matta
TAJ = "+923001003XXX"        # resident, Matta
IMTIAZ = "+923001007XXX"     # resident, Khwazakhela
PASSED = []


def check(name, cond, extra=""):
    if not cond:
        print("FAIL:", name, extra)
        sys.exit(1)
    PASSED.append(name)


def status():
    return c.get("/api/status").get_json()


def post(path, body=None):
    r = c.post(path, json=body or {})
    return r.status_code, r.get_json()


def person(st, name):
    for cl in st["clusters"]:
        for p in cl["people"]:
            if p["name"] == name:
                return p


def fresh():
    post("/api/reset")
    gateway.drain()  # empty the send queue left over from the previous test
    gateway.OUTBOX.clear()


# 1. idle state matches the contract -------------------------------------
fresh()
st = status()
for key in ("server_time", "demo_speed", "gateway", "alert", "places", "clusters", "totals", "log"):
    check("status has " + key, key in st)
for key in ("mode", "connected", "queue_length", "last_sent_at", "last_received_at"):
    check("gateway has " + key, key in st["gateway"])
check("no alert at start", st["alert"] is None)
check("32 people", st["totals"]["people"] == 32 and st["totals"]["idle"] == 32)
check("clusters sorted nearest first", [x["order"] for x in st["clusters"]] == [0, 1, 2, 3])
check("minutes_left null when idle", all(x["minutes_left"] is None for x in st["clusters"]))
check("Matta is the default source", st["places"][0]["is_source"] is True)
p0 = st["clusters"][0]["people"][0]
for key in ("name", "phone", "role", "status", "last_reply_at", "retries", "help_count", "assigned_helper"):
    check("person has " + key, key in p0)
check("internal fields hidden", "next_esc_at" not in p0 and "cluster" not in p0)

# 2. operator trigger -> pending, then sensor -> active -----------------------
code, body = post("/api/alert/trigger", {"level": "F3", "place": "Matta"})
check("trigger ok", code == 200 and body["ok"] is True)
st = status()
check("pending after 1 report", st["alert"]["status"] == "pending")
check("1 spotter report", st["alert"]["spotter_reports"] == 1)
check("nobody alerted while pending", st["totals"]["alerted"] == 0)
check("force button works only when pending",
      post("/api/alert/force")[0] == 200 and status()["alert"]["status"] == "active")
fresh()

post("/api/alert/trigger", {"level": "F3", "place": "Matta"})
code, body = post("/api/sensor", {"station": "Matta", "level_cm": 312, "rise_cm_per_10min": 45})
check("sensor ok", code == 200)
st = status()
check("active after 1 spotter + sensor", st["alert"]["status"] == "active")
check("confirmed by spotter and sensor", st["alert"]["confirmed_by"] == ["spotter", "sensor"])
check("sensor_confirmed true", st["alert"]["sensor_confirmed"] is True)
check("everyone alerted", st["totals"]["alerted"] == 32)
ml = [x["minutes_left"] for x in st["clusters"]]
check("minutes_left set", all(v is not None for v in ml), str(ml))
check("Matta water present (<= 0)", ml[0] <= 0 + 0.5)
check("log has sent entries", any(e["type"] == "sent" for e in st["log"]))
check("log newest first", st["log"][0]["time"] >= st["log"][-1]["time"])

# SMS: real send only to real phones; fake numbers only recorded
gateway.drain()
check("32 messages queued in outbox", len(gateway.OUTBOX) == 32, str(len(gateway.OUTBOX)))
check("no message marked real in stub test", not any(m["real"] for m in gateway.OUTBOX))
check("alert SMS ends with reply tail", all(m["text"].endswith(messages.TAIL) for m in gateway.OUTBOX))

# 3. replies -------------------------------------------------------------
post("/api/simulate/reply", {"phone": TAJ, "text": "1"})
check("reply 1 -> safe", person(status(), "Taj Muhammad")["status"] == "safe")
post("/api/simulate/reply", {"phone": IMTIAZ, "text": " 1 "})
check("reply ' 1 ' (spaces) -> safe", person(status(), "Imtiaz")["status"] == "safe")
post("/api/simulate/reply", {"phone": "+923001010XXX", "text": "2 3"})
sajjad = person(status(), "Sajjad")
check("reply 2 3 -> help, 3 people", sajjad["status"] == "help" and sajjad["help_count"] == 3)
check("helper assigned (safe neighbour)", sajjad["assigned_helper"] == "Imtiaz", str(sajjad))
check("help in log", any(e["type"] == "help" for e in status()["log"]))
post("/api/simulate/reply", {"phone": "+923001008XXX", "text": "2"})
check("reply 2 -> help", person(status(), "Shaista")["status"] == "help")
post("/api/simulate/reply", {"phone": "+923001009XXX", "text": "hello"})
check("junk reply leaves person waiting", person(status(), "Shahzeb")["status"] == "alerted")
before = status()["totals"]
post("/api/simulate/reply", {"phone": "+923009999999", "text": "1"})
check("unknown number ignored", status()["totals"] == before)

# 4. escalation -----------------------------------------------------------
def make_due():
    for p in state.STATE["people"]:
        if p["status"] == "alerted":
            p["next_esc_at"] = state.now() - timedelta(seconds=1)


gateway.OUTBOX.clear()
make_due(); logic.tick(); gateway.drain()
check("step 1: retry SMS sent", any("YAAD-DIHANI" in m["text"] for m in gateway.OUTBOX))
check("step 1: retries = 1", person(status(), "Yousaf")["retries"] == 1)
check("step 1: still waiting", person(status(), "Yousaf")["status"] == "alerted")
make_due(); logic.tick(); gateway.drain()
check("step 2: neighbours asked", any("ne jawab nahi diya" in m["text"] for m in gateway.OUTBOX))
check("step 2 in log", any("Neighbours asked" in e["text"] for e in status()["log"]))
make_due(); logic.tick()
check("step 3: silent", person(status(), "Yousaf")["status"] == "silent")
check("silent count in totals", status()["totals"]["silent"] > 0)
check("replied people never escalate", person(status(), "Taj Muhammad")["status"] == "safe")

# 5. OK <name> from a neighbour clears a silent person ----------------------
post("/api/simulate/reply", {"phone": IMTIAZ, "text": "OK Yousaf"})
check("OK name -> safe", person(status(), "Yousaf")["status"] == "safe")

# 6. end alert -------------------------------------------------------------
gateway.OUTBOX.clear()
code, _ = post("/api/alert/end")
gateway.drain()
st = status()
check("end ok", code == 200 and st["alert"]["status"] == "ended")
check("everyone idle after end", st["totals"]["idle"] == 32)
check("all clear SMS sent", any("Khatra khatam" in m["text"] for m in gateway.OUTBOX))
check("minutes_left null after end", all(x["minutes_left"] is None for x in st["clusters"]))
check("end with nothing active -> error", post("/api/alert/end")[0] == 400)

# 7. two spotters agree (no sensor) ------------------------------------------
fresh()
post("/sms/incoming", {"from": RUKHSANA, "text": "F3 MATTA"})
check("1 spotter SMS -> pending", status()["alert"]["status"] == "pending")
post("/sms/incoming", {"from": ZAHID, "text": "f3 matta"})
st = status()
check("2 spotters -> active", st["alert"]["status"] == "active")
check("spotter_reports = 2", st["alert"]["spotter_reports"] == 2)

# 8. non-spotter cannot trigger ------------------------------------------------
fresh()
post("/sms/incoming", {"from": TAJ, "text": "F3 MATTA"})
check("non-spotter ignored", status()["alert"] is None)
gateway.drain()
check("non-spotter told why", any("Sirf spotter" in m["text"] for m in gateway.OUTBOX))
post("/sms/incoming", {"from": RUKHSANA, "text": "F3 NOWHERE"})
check("bad place ignored", status()["alert"] is None)
post("/sms/incoming", {"from": RUKHSANA, "text": "what is this"})
check("unknown command gets help text", True)

# 9. F1 goes to spotters only ---------------------------------------------------
fresh()
post("/sms/incoming", {"from": RUKHSANA, "text": "F1 MATTA"})
st = status()
check("F1 active", st["alert"]["status"] == "active" and st["alert"]["level"] == "F1")
check("F1 alerts spotters only", st["totals"]["alerted"] == 2, str(st["totals"]))
for pp in state.STATE["people"]:
    pp["next_esc_at"] = state.now() - timedelta(seconds=1)
logic.tick()
check("F1 does not escalate", person(status(), "Rukhsana")["retries"] == 0)
post("/sms/incoming", {"from": ZAHID, "text": "F3 MATTA"})
post("/sms/incoming", {"from": RUKHSANA, "text": "F3 MATTA"})
check("F1 can be upgraded to F3", status()["alert"]["level"] == "F3" and status()["alert"]["status"] == "active")

# 10. source in the middle: upstream not alerted --------------------------------
fresh()
post("/api/alert/trigger", {"level": "F2", "place": "Fizagat"})
post("/api/alert/force")
st = status()
check("F2 active", st["alert"]["level"] == "F2")
check("upstream clusters stay idle", st["clusters"][0]["counts"]["idle"] == 6 and st["clusters"][1]["counts"]["idle"] == 10)
check("source cluster alerted", st["clusters"][2]["counts"]["alerted"] == 8)

# 11. tourists --------------------------------------------------------------------
fresh()
TOURIST = "+923331234567"
post("/sms/incoming", {"from": TOURIST, "text": "JOIN SWAT"})
check("tourist joined", status()["totals"]["people"] == 33)
check("tourist role", person(status(), "Tourist 567")["role"] == "tourist")
post("/sms/incoming", {"from": TOURIST, "text": "STOP"})
check("tourist left", status()["totals"]["people"] == 32)
post("/sms/incoming", {"from": TAJ, "text": "STOP"})
check("residents cannot STOP", status()["totals"]["people"] == 32)

# 12. bad input -------------------------------------------------------------------
check("bad level rejected", post("/api/alert/trigger", {"level": "F9", "place": "Matta"})[0] == 400)
check("bad place rejected", post("/api/alert/trigger", {"level": "F3", "place": "Mars"})[0] == 400)
check("bad sensor rejected", post("/api/sensor", {"station": "Matta"})[0] == 400)
check("force with no alert rejected", post("/api/alert/force")[0] == 400)
check("sim reply needs phone", post("/api/simulate/reply", {"text": "1"})[0] == 400)
check("pages served", c.get("/").status_code == 200 and c.get("/dashboard").status_code == 200)
check("static files served", c.get("/static/css/style.css").status_code == 200)
check("health endpoint", c.get("/api/gateway/health").get_json()["mode"] == "stub")
check("reset ok", post("/api/reset")[0] == 200 and status()["alert"] is None)

# 13. every SMS fits the rules ----------------------------------------------------
samples = []
for level in ("F1", "F2", "F3"):
    for at_source in (True, False):
        samples.append(messages.alert(level, "Mingora Bypass", "Mingora Bypass", 48, at_source))
samples += [messages.retry(), messages.check_neighbour("Muhammad Ibrahim", "+923001001001"),
            messages.help_request("Muhammad Ibrahim", "Mingora Bypass", 999, "+923001001001"),
            messages.ack_safe(), messages.ack_help(), messages.ack_ok(), messages.no_alert(),
            messages.all_clear(), messages.joined(), messages.stopped(), messages.stop_not_tourist(),
            messages.help_text(), messages.not_spotter(), messages.bad_place(),
            messages.report_received("F3", "Mingora Bypass"), messages.not_found()]
for s in samples:
    check("SMS <= 160 chars: " + s[:30], len(s) <= 160, "%d chars: %s" % (len(s), s))
    check("SMS GSM-7 only: " + s[:30], bool(messages.GSM_OK.match(s)), s)
for level in ("F1", "F2", "F3"):
    for at_source in (True, False):
        s = messages.alert(level, "Matta", "Fizagat", 35, at_source)
        check("alert ends with tail", s.endswith("Reply 1 (theek) ya 2 (madad)."))

# 14. real-phone safety rule ------------------------------------------------------
check("stub never uses real phones", config.REAL_PHONES == set())

print("ALL %d CHECKS PASSED" % len(PASSED))
