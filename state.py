"""In-memory state (no database). All access goes through LOCK."""
import re
import threading
from datetime import datetime

import config
from seed_data import CLUSTERS, PLACES

LOCK = threading.RLock()
STATE = {}


def now():
    return datetime.now(config.TZ)


def iso(dt):
    return dt.isoformat(timespec="seconds") if dt else None


def is_valid_phone(p):
    return bool(re.fullmatch(r"\+\d{10,15}", p or ""))


def mask(phone):
    """+923001234567 -> +92300XXXXX67 (for the public log)."""
    if is_valid_phone(phone):
        return phone[:6] + "X" * (len(phone) - 8) + phone[-2:]
    return str(phone)


def places():
    return sorted(PLACES, key=lambda p: p["order"])


def clusters():
    return sorted(CLUSTERS, key=lambda c: c["order"])


def cluster(cid):
    for c in CLUSTERS:
        if c["id"] == cid:
            return c
    return None


def new_person(name, phone, role, cluster_id):
    return {
        "name": name, "phone": phone, "role": role, "cluster": cluster_id,
        "status": "idle", "last_reply_at": None, "retries": 0,
        "help_count": None, "assigned_helper": None,
        # internal bookkeeping (never sent to the dashboard)
        "alert_sent_at": None, "esc_step": 0, "next_esc_at": None,
        "rel_arrival": 0, "tourist_until": None,
    }


def reset_person(p):
    p.update({"status": "idle", "last_reply_at": None, "retries": 0,
              "help_count": None, "assigned_helper": None,
              "alert_sent_at": None, "esc_step": 0, "next_esc_at": None, "rel_arrival": 0})


def reset():
    with LOCK:
        people = []
        for c in CLUSTERS:
            for p in c["people"]:
                people.append(new_person(p["name"], p["phone"], p["role"], c["id"]))
        known = {p["phone"] for p in people}
        for phone, name, cluster_id, role in config.REAL_PEOPLE:
            if phone not in known and cluster(cluster_id):
                people.append(new_person(name, phone, role, cluster_id))
        STATE.clear()
        STATE.update({"people": people, "alert": None, "log": [],
                      "sensor": None, "alert_counter": 0})


def add_log(kind, text):
    with LOCK:
        STATE["log"].insert(0, {"time": now(), "type": kind, "text": text})
        del STATE["log"][config.MAX_LOG:]


def by_phone(phone):
    for p in STATE["people"]:
        if p["phone"] == phone:
            return p
    return None


def find_person(text):
    """Find a person by phone number or by name (exact, then starts-with)."""
    t = text.strip()
    ph = config.norm_phone(t)
    for p in STATE["people"]:
        if p["phone"] == ph:
            return p
    low = t.lower()
    for p in STATE["people"]:
        if p["name"].lower() == low:
            return p
    for p in STATE["people"]:
        if low and p["name"].lower().startswith(low):
            return p
    return None


reset()
