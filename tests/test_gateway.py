"""Checks the REAL gateway code path against a fake phone server (no real phone needed).
Run from the project folder:  python3 tests/test_gateway.py"""
import base64
import json
import os
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

KEYPAD = "+923001110001"
FRIEND = "+923001110002"
PASSWORD = "secret"

POSTS = []     # what the "phone" was asked to send
INBOX = [{"id": "old1", "sender": FRIEND, "contentPreview": "1", "createdAt": "2026-12-05T01:00:00.000+05:00",
          "type": "SMS", "recipient": "+923498443009", "simNumber": 1, "attachments": []}]
AUTH_OK = []


class FakePhone(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _auth(self):
        want = "Basic " + base64.b64encode(("sms:%s" % PASSWORD).encode()).decode()
        ok = self.headers.get("Authorization") == want
        AUTH_OK.append(ok)
        return ok

    def _send(self, code, obj):
        raw = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        if not self._auth():
            return self._send(401, {})
        if self.path == "/inbox":
            return self._send(200, list(reversed(INBOX)))
        self._send(404, {})

    def do_POST(self):
        if not self._auth():
            return self._send(401, {})
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))).decode("utf-8"))
        POSTS.append(body)
        self._send(202, {"id": "x", "state": "Pending"})


server = HTTPServer(("127.0.0.1", 0), FakePhone)
threading.Thread(target=server.serve_forever, daemon=True).start()

os.environ.update({
    "GATEWAY_MODE": "real", "GATEWAY_URL": "http://127.0.0.1:%d" % server.server_port,
    "SMS_PASS": PASSWORD, "POLL_SECONDS": "0.2",
    "KHABAR_REAL": "%s:Keypad:matta:spotter,%s:Friend:khwazakhela:resident" % (KEYPAD, FRIEND),
})
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import config  # noqa: E402
import gateway  # noqa: E402
import state  # noqa: E402
from app import create_app  # noqa: E402

app = create_app(start_threads=True)
c = app.test_client()


def wait(cond, secs=5):
    end = time.time() + secs
    while time.time() < end:
        if cond():
            return True
        time.sleep(0.1)
    return False


def check(name, cond):
    if not cond:
        print("FAIL:", name)
        sys.exit(1)
    print("ok  ", name)


def status():
    return c.get("/api/status").get_json()


def inbox_add(sender, text, i):
    INBOX.append({"id": "m%d" % i, "sender": sender, "contentPreview": text,
                  "createdAt": "2026-12-05T10:00:%02d.000+05:00" % i, "type": "SMS",
                  "recipient": "+923498443009", "simNumber": 1, "attachments": []})


check("real phones added to the demo data", status()["totals"]["people"] == 34)
check("gateway connects", wait(lambda: status()["gateway"]["connected"] is True))
time.sleep(0.6)
check("old inbox message is not replayed", status()["log"] == [] or all("old" not in e["text"] for e in status()["log"]))
check("password was accepted", all(AUTH_OK))

# the real spotter texts F3 MATTA -> pending (1 spotter), phone gets an acknowledgement SMS
inbox_add(KEYPAD, "F3 MATTA", 1)
inbox_add("Telenor", "You have received 10,000 SMS...", 2)  # carrier message: must be ignored
check("spotter SMS read from inbox", wait(lambda: status()["alert"] and status()["alert"]["status"] == "pending"))
check("acknowledgement sent to the real spotter", wait(lambda: any(p["phoneNumbers"] == [KEYPAD] for p in POSTS)))
check("carrier message ignored", all("Telenor" not in e["text"] for e in status()["log"]))

# sensor confirms -> broadcast
c.post("/api/sensor", json={"station": "Matta", "level_cm": 312, "rise_cm_per_10min": 45})
check("alert active", status()["alert"]["status"] == "active")
check("both real phones got the alert", wait(lambda: sum(1 for p in POSTS if "KHATRA" in p["textMessage"]["text"]) == 2))
time.sleep(1.0)
targets = {p["phoneNumbers"][0] for p in POSTS}
check("ONLY real phones were sent real SMS", targets <= {KEYPAD, FRIEND})
check("SIM 1 used", all(p["simNumber"] == 1 for p in POSTS))
check("one number per request", all(len(p["phoneNumbers"]) == 1 for p in POSTS))

# real friend replies 1 through the inbox
inbox_add(FRIEND, "1", 3)
check("reply 1 read from inbox", wait(lambda: any(
    p["name"] == "Friend" and p["status"] == "safe"
    for cl in status()["clusters"] for p in cl["people"])))
inbox_add(KEYPAD, "2 4", 4)
check("reply 2 4 read from inbox", wait(lambda: any(
    p["name"] == "Keypad" and p["status"] == "help" and p["help_count"] == 4
    for cl in status()["clusters"] for p in cl["people"])))
check("last_received_at set", status()["gateway"]["last_received_at"] is not None)
check("last_sent_at set", status()["gateway"]["last_sent_at"] is not None)

# phone goes away -> dashboard shows not connected
server.shutdown()
server.server_close()
check("gateway shows disconnected when phone is gone", wait(lambda: status()["gateway"]["connected"] is False, 8))
print("REAL GATEWAY PATH OK")
