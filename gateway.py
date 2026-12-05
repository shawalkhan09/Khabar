"""The ONLY file that talks to the Android phone (SMS Gateway for Android, local server).

Safety rule: a real SMS is sent only to numbers in config.REAL_PHONES.
Every other number in the demo data is fake, so its message is only recorded in OUTBOX.
"""
import base64
import json
import queue
import threading
import time
import urllib.error
import urllib.request

import config
import state

OUTBOX = []                    # recent messages: {"time","phone","text","real"}
_Q = queue.Queue()
_LOCK = threading.Lock()
_STATUS = {"connected": config.GATEWAY_MODE != "real", "last_sent_at": None, "last_received_at": None}
_inflight = 0
_seen = set()
_baseline = False


def _request(method, path, body=None):
    token = base64.b64encode(("%s:%s" % (config.GATEWAY_USER, config.GATEWAY_PASS)).encode()).decode()
    data = json.dumps(body, ensure_ascii=False).encode("utf-8") if body is not None else None
    req = urllib.request.Request(config.GATEWAY_URL + path, data=data, method=method)
    req.add_header("Authorization", "Basic " + token)
    if data is not None:
        req.add_header("Content-Type", "application/json; charset=utf-8")
    with urllib.request.urlopen(req, timeout=10) as r:
        raw = r.read().decode("utf-8")
        return json.loads(raw) if raw else {}


def _set_connected(ok, why=""):
    with _LOCK:
        changed = _STATUS["connected"] != ok
        _STATUS["connected"] = ok
    if changed:
        if ok:
            state.add_log("system", "Gateway connected.")
        else:
            state.add_log("system", "Gateway not reachable. %s" % why)


def send(phone, text):
    """Queue one SMS. Returns immediately."""
    if len(text) > 160:
        text = text[:160]
    _Q.put((phone, text))


def process_queue_once():
    """Send everything waiting in the queue. Called by the worker thread (and by tests)."""
    global _inflight
    while True:
        try:
            phone, text = _Q.get_nowait()
        except queue.Empty:
            return
        _inflight = 1
        real = phone in config.REAL_PHONES
        OUTBOX.append({"time": state.now(), "phone": phone, "text": text, "real": real})
        del OUTBOX[:-200]
        if config.GATEWAY_MODE == "real" and real:
            try:
                _request("POST", "/message", {
                    "textMessage": {"text": text},
                    "phoneNumbers": [phone],
                    "simNumber": config.SIM_NUMBER,
                })
                _set_connected(True)
                _STATUS["last_sent_at"] = state.now()
            except Exception as e:  # network down, wrong password, phone locked...
                _set_connected(False, str(e)[:80])
            time.sleep(0.4)  # be gentle with the phone
        else:
            _STATUS["last_sent_at"] = state.now()
        _inflight = 0


def drain():
    """Test helper: send everything now, in this thread."""
    process_queue_once()


def poll_once(callback):
    """Read the phone's inbox and pass each NEW message to callback(phone, text)."""
    global _baseline
    if config.GATEWAY_MODE != "real":
        return
    try:
        inbox = _request("GET", "/inbox")
        _set_connected(True)
    except Exception as e:
        _set_connected(False, str(e)[:80])
        return
    if not _baseline:  # first read: remember what was already there, do not replay it
        for m in inbox:
            _seen.add(m.get("id"))
        _baseline = True
        return
    new = [m for m in inbox if m.get("id") not in _seen]
    new.sort(key=lambda m: m.get("createdAt", ""))
    for m in new:
        _seen.add(m.get("id"))
        sender = config.norm_phone(m.get("sender", ""))
        if not state.is_valid_phone(sender):  # e.g. "Telenor" promo messages
            continue
        _STATUS["last_received_at"] = state.now()
        try:
            callback(sender, m.get("contentPreview", ""))
        except Exception as e:
            state.add_log("system", "Error handling SMS: %s" % str(e)[:80])


def get_health():
    with _LOCK:
        st = dict(_STATUS)
    return {
        "mode": config.GATEWAY_MODE,
        "connected": st["connected"],
        "queue_length": _Q.qsize() + _inflight,
        "last_sent_at": state.iso(st["last_sent_at"]),
        "last_received_at": state.iso(st["last_received_at"]),
    }


def start(callback):
    def worker():
        while True:
            process_queue_once()
            time.sleep(0.2)

    def poller():
        while True:
            poll_once(callback)
            time.sleep(config.POLL_SECONDS)

    threading.Thread(target=worker, daemon=True).start()
    threading.Thread(target=poller, daemon=True).start()
