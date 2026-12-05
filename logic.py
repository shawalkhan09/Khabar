"""Khabar rules: spotter verification, broadcast, replies, escalation, help, tourists."""
import re
from datetime import timedelta

import config
import gateway
import messages
import state
from state import LOCK, STATE, add_log, now

LEVELS = ("F1", "F2", "F3")
CMD = re.compile(r"^\s*(F[123])\s+(.+?)\s*$", re.I)


# ---------------------------------------------------------------- helpers
def find_place(text):
    t = (text or "").strip().lower()
    if not t:
        return None
    first = t.split()[0]
    for p in state.places():
        name = p["name"].lower()
        if t == name or first == name.split()[0]:
            return p
    return None


def _sms(phone, text):
    gateway.send(phone, text)


def _who(person, phone):
    return person["name"] if person else state.mask(phone)


def _cname(person):
    return state.cluster(person["cluster"])["name"]


def _is_spotter(phone):
    p = state.by_phone(phone)
    return bool(p and p["role"] == "spotter")


def _neighbours(person, limit=2):
    pool = [p for p in STATE["people"]
            if p["cluster"] == person["cluster"] and p is not person and p["status"] == "safe"]
    pool.sort(key=lambda p: 0 if p["role"] in ("volunteer", "lead") else 1)
    return pool[:limit]


def _interval(person):
    minutes = max(2.0, person["rel_arrival"] / 8.0) / max(config.DEMO_SPEED, 0.1)
    return timedelta(minutes=minutes)


def _sensor_confirmed(t):
    s = STATE["sensor"]
    return bool(s and s["above"] and t - s["time"] <= timedelta(minutes=config.SENSOR_WINDOW_MIN))


def _source_cluster(alert):
    for c in state.clusters():
        if c["name"] == alert["source_place"]:
            return c
    return state.clusters()[0]


# ---------------------------------------------------------------- incoming SMS
def handle_incoming(phone, text):
    phone = config.norm_phone(phone)
    text = (text or "").strip()
    with LOCK:
        person = state.by_phone(phone)
        add_log("received", "SMS from %s: %s" % (_who(person, phone), text[:60]))
        up = text.upper()
        m = CMD.match(text)
        if m:
            return _spotter_sms(phone, person, m.group(1).upper(), m.group(2))
        if up == "1":
            return _reply_safe(phone, person)
        if up == "2":
            return _reply_help(phone, person, 1)
        m = re.match(r"^2\s+(\d{1,3})$", up)
        if m:
            return _reply_help(phone, person, max(1, int(m.group(1))))
        m = re.match(r"^OK\s+(.+)$", text, re.I)
        if m:
            return _reply_ok(phone, person, m.group(1))
        if up == "JOIN SWAT":
            return _join(phone, person)
        if up == "STOP":
            return _stop(phone, person)
        _sms(phone, messages.help_text())


def _spotter_sms(phone, person, level, place_text):
    if not _is_spotter(phone):
        _sms(phone, messages.not_spotter())
        add_log("system", "%s tried to send %s but is not a spotter." % (_who(person, phone), level))
        return
    place = find_place(place_text)
    if not place:
        _sms(phone, messages.bad_place())
        return
    report(level, place["name"], reporter=phone, label=person["name"])


def _reply_safe(phone, person):
    if not person:
        add_log("system", "Reply 1 from unknown number %s ignored." % state.mask(phone))
        return
    a = STATE["alert"]
    if not a or a["status"] != "active" or person["status"] == "idle":
        _sms(phone, messages.no_alert())
        return
    person["status"] = "safe"
    person["last_reply_at"] = now()
    person["next_esc_at"] = None
    person["help_count"] = None
    add_log("reply", "%s (%s): SAFE" % (person["name"], _cname(person)))
    _sms(phone, messages.ack_safe())


def _reply_help(phone, person, count):
    if not person:
        add_log("system", "Reply 2 from unknown number %s ignored." % state.mask(phone))
        return
    a = STATE["alert"]
    if not a or a["status"] != "active" or person["status"] == "idle":
        _sms(phone, messages.no_alert())
        return
    person["status"] = "help"
    person["last_reply_at"] = now()
    person["next_esc_at"] = None
    person["help_count"] = count
    helpers = _neighbours(person)
    person["assigned_helper"] = helpers[0]["name"] if helpers else None
    c = state.cluster(person["cluster"])
    msg = messages.help_request(person["name"], c["name"], count, person["phone"])
    _sms(c["lead"]["phone"], msg)
    for h in helpers:
        _sms(h["phone"], msg)
    add_log("help", "Help request from %s (%s), %d %s. %s" % (
        person["name"], c["name"], count, "person" if count == 1 else "people",
        ("Assigned to %s." % helpers[0]["name"]) if helpers else "Unassigned."))
    _sms(phone, messages.ack_help())


def _reply_ok(phone, person, target_text):
    target = state.find_person(target_text)
    if not target:
        _sms(phone, messages.not_found())
        return
    checker = _who(person, phone)
    if target["status"] in ("silent", "alerted"):
        target["status"] = "safe"
        target["last_reply_at"] = now()
        target["next_esc_at"] = None
        add_log("reply", "%s checked on %s (%s): SAFE" % (checker, target["name"], _cname(target)))
    else:
        add_log("reply", "%s reached %s (%s)." % (checker, target["name"], _cname(target)))
    _sms(phone, messages.ack_ok())


def _join(phone, person):
    if person:
        _sms(phone, messages.joined())
        return
    p = state.new_person("Tourist " + phone[-3:], phone, "tourist", "khwazakhela")
    p["tourist_until"] = now() + timedelta(hours=config.TOURIST_HOURS)
    STATE["people"].append(p)
    add_log("system", "%s joined for 72 hours (Khwazakhela)." % p["name"])
    _sms(phone, messages.joined())


def _stop(phone, person):
    if person and person["role"] == "tourist":
        STATE["people"].remove(person)
        add_log("system", "%s left." % person["name"])
        _sms(phone, messages.stopped())
    else:
        _sms(phone, messages.stop_not_tourist())


# ---------------------------------------------------------------- alerts
def report(level, place_name, reporter, label="operator"):
    """A spotter SMS or the operator's Trigger button. Returns (ok, message)."""
    with LOCK:
        t = now()
        a = STATE["alert"]
        if level not in LEVELS:
            return False, "Level must be F1, F2 or F3"
        if a and a["status"] == "active":
            upgrade = a["level"] == "F1" and level != "F1"
            if not upgrade:
                add_log("system", "%s %s ignored. An alert is already active." % (level, place_name))
                return False, "An alert is already active"
        if a is None or a["status"] in ("ended", "none") or a["status"] == "active":
            STATE["alert_counter"] += 1
            a = {"id": "a%d" % STATE["alert_counter"], "level": level, "status": "pending",
                 "source_place": place_name, "created_at": t, "broadcast_at": None,
                 "confirmed_by": [], "reports": [], "sensor_confirmed": False}
            STATE["alert"] = a
        a["source_place"] = place_name
        if LEVELS.index(level) > LEVELS.index(a["level"]):
            a["level"] = level
        window = timedelta(minutes=config.SPOTTER_WINDOW_MIN)
        a["reports"] = [r for r in a["reports"] if t - r["time"] <= window]
        if not any(r["reporter"] == reporter for r in a["reports"]):
            a["reports"].append({"reporter": reporter, "time": t})
        add_log("received", "%s report: %s %s" % (label, level, place_name))

        if level == "F1":
            a["status"] = "active"
            a["confirmed_by"] = ["spotter"]
            _send_f1(a)
            return True, "F1 sent to spotters"

        sensor_ok = _sensor_confirmed(t)
        a["sensor_confirmed"] = sensor_ok
        distinct = len({r["reporter"] for r in a["reports"]})
        if distinct >= 2 or (distinct >= 1 and sensor_ok):
            _broadcast(a, ["spotter"] + (["sensor"] if sensor_ok else []))
            return True, "Broadcast sent"
        a["status"] = "pending"
        add_log("system", "%s %s reported by %d spotter. Waiting for a second spotter or a sensor rise." % (
            level, place_name, distinct))
        if state.is_valid_phone(reporter):
            _sms(reporter, messages.report_received(level, place_name))
        return True, "Pending confirmation"


def _send_f1(a):
    t = now()
    spotters = [p for p in STATE["people"] if p["role"] == "spotter"]
    for p in STATE["people"]:
        state.reset_person(p)
    for p in spotters:
        p["status"] = "alerted"
        p["alert_sent_at"] = t
        _sms(p["phone"], messages.alert("F1", a["source_place"], _cname(p), 0, True))
    add_log("sent", "F1 watch sent to %d spotters." % len(spotters))


def _broadcast(a, confirmed_by):
    t = now()
    a["status"] = "active"
    a["created_at"] = t
    a["broadcast_at"] = t
    a["confirmed_by"] = confirmed_by
    for p in STATE["people"]:
        state.reset_person(p)
    src = _source_cluster(a)
    add_log("system", "Broadcast released. Level %s, source %s." % (a["level"], a["source_place"]))
    for c in state.clusters():
        if c["order"] < src["order"]:
            continue  # upstream of the source: the water is not coming to them
        rel = max(0, c["arrival_minutes"] - src["arrival_minutes"])
        count = 0
        for p in STATE["people"]:
            if p["cluster"] != c["id"]:
                continue
            if p["tourist_until"] and p["tourist_until"] < t:
                continue
            p["status"] = "alerted"
            p["alert_sent_at"] = t
            p["rel_arrival"] = rel
            p["esc_step"] = 0
            p["next_esc_at"] = t + _interval(p)
            _sms(p["phone"], messages.alert(a["level"], a["source_place"], c["name"], rel, rel == 0))
            count += 1
        add_log("sent", "Alert sent to %s, %d people. %s" % (
            c["name"], count, "Water present." if rel == 0 else "~%d min." % rel))


def force():
    with LOCK:
        a = STATE["alert"]
        if not a or a["status"] != "pending":
            return False, "No pending alert to force"
        _broadcast(a, ["operator"])
        return True, ""


def end_alert():
    with LOCK:
        a = STATE["alert"]
        if not a or a["status"] not in ("active", "pending"):
            return False, "No alert to end"
        if a["status"] == "active":
            for p in STATE["people"]:
                if p["alert_sent_at"]:
                    _sms(p["phone"], messages.all_clear())
        for p in STATE["people"]:
            state.reset_person(p)
        a["status"] = "ended"
        add_log("system", "All clear sent. Everyone reset to not alerted.")
        return True, ""


def sensor(station, level_cm, rise):
    with LOCK:
        t = now()
        above = level_cm >= config.SENSOR_DANGER_CM or rise >= config.SENSOR_RISE_CM_PER_10MIN
        STATE["sensor"] = {"station": station, "level_cm": level_cm, "rise": rise,
                           "time": t, "above": above}
        if level_cm >= config.SENSOR_DANGER_CM:
            note = "Above danger %d." % config.SENSOR_DANGER_CM
        elif above:
            note = "Rise above threshold."
        else:
            note = "Below threshold."
        add_log("received", "Sensor %s: %s cm, rise %s cm/10min. %s" % (station, level_cm, rise, note))
        a = STATE["alert"]
        if a and a["status"] == "pending":
            a["sensor_confirmed"] = above
            if above and a["reports"] and a["level"] != "F1":
                _broadcast(a, ["spotter", "sensor"])
        return True, ""


def reset_all():
    with LOCK:
        state.reset()
        add_log("system", "Demo state reset.")


# ---------------------------------------------------------------- escalation
def tick():
    """Called every second. Retry, then neighbours, then mark silent."""
    with LOCK:
        a = STATE["alert"]
        if not a or a["status"] != "active" or a["level"] == "F1":
            return
        t = now()
        for p in STATE["people"]:
            if p["status"] == "alerted" and p["next_esc_at"] and t >= p["next_esc_at"]:
                _escalate(p, t)


def _escalate(p, t):
    p["esc_step"] += 1
    c = state.cluster(p["cluster"])
    if p["esc_step"] == 1:
        p["retries"] = 1
        p["next_esc_at"] = t + _interval(p)
        _sms(p["phone"], messages.retry())
        add_log("escalation", "Retry SMS sent to %s (%s). Attempt 2." % (p["name"], c["name"]))
    elif p["esc_step"] == 2:
        p["retries"] = 2
        p["next_esc_at"] = t + _interval(p)
        msg = messages.check_neighbour(p["name"], p["phone"])
        _sms(c["lead"]["phone"], msg)
        for n in _neighbours(p):
            _sms(n["phone"], msg)
        add_log("escalation", "No reply from %s (%s). Neighbours asked to check." % (p["name"], c["name"]))
    else:
        p["status"] = "silent"
        p["next_esc_at"] = None
        add_log("escalation", "%s (%s) still silent. Check in person." % (p["name"], c["name"]))


# ---------------------------------------------------------------- status for the dashboard
def build_status():
    with LOCK:
        t = now()
        a = STATE["alert"]
        live = bool(a and a["status"] == "active")
        src = _source_cluster(a) if a else state.clusters()[0]
        elapsed = ((t - a["broadcast_at"]).total_seconds() / 60.0 * config.DEMO_SPEED) if live and a["broadcast_at"] else 0

        def rel_of(arrival):
            return arrival - src["arrival_minutes"]

        out_places = []
        for p in state.places():
            rel = rel_of(p["arrival_minutes"])
            out_places.append({"name": p["name"], "order": p["order"],
                               "arrival_minutes": rel if rel >= 0 else None,
                               "is_source": p["name"] == src["name"]})

        totals = {"people": 0, "idle": 0, "alerted": 0, "safe": 0, "help": 0, "silent": 0}
        out_clusters = []
        for c in state.clusters():
            counts = {"idle": 0, "alerted": 0, "safe": 0, "help": 0, "silent": 0}
            people = []
            for p in STATE["people"]:
                if p["cluster"] != c["id"]:
                    continue
                counts[p["status"]] += 1
                totals[p["status"]] += 1
                totals["people"] += 1
                people.append({"name": p["name"], "phone": p["phone"], "role": p["role"],
                               "status": p["status"], "last_reply_at": state.iso(p["last_reply_at"]),
                               "retries": p["retries"], "help_count": p["help_count"],
                               "assigned_helper": p["assigned_helper"]})
            rel = rel_of(c["arrival_minutes"])
            minutes_left = round(rel - elapsed, 1) if live and rel >= 0 else None
            out_clusters.append({"id": c["id"], "name": c["name"], "order": c["order"],
                                 "arrival_minutes": rel if rel >= 0 else None,
                                 "minutes_left": minutes_left, "lead": c["lead"],
                                 "counts": counts, "people": people})

        out_alert = None
        if a:
            out_alert = {"id": a["id"], "level": a["level"], "status": a["status"],
                         "source_place": a["source_place"], "created_at": state.iso(a["created_at"]),
                         "confirmed_by": a["confirmed_by"],
                         "spotter_reports": len({r["reporter"] for r in a["reports"]}),
                         "sensor_confirmed": a["sensor_confirmed"]}

        speed = config.DEMO_SPEED
        return {
            "server_time": state.iso(t),
            "demo_speed": int(speed) if float(speed).is_integer() else speed,
            "gateway": gateway.get_health(),
            "alert": out_alert,
            "places": out_places,
            "clusters": out_clusters,
            "totals": totals,
            "log": [{"time": state.iso(e["time"]), "type": e["type"], "text": e["text"]}
                    for e in STATE["log"][:config.MAX_LOG]],
        }
