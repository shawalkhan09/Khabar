"""Khabar backend settings. Everything can be overridden with environment variables."""
import os
import re
from datetime import timedelta, timezone

# Asia/Karachi (UTC+05:00, no daylight saving)
TZ = timezone(timedelta(hours=5))

# "stub" = nothing is sent to the phone (safe default). "real" = use the Android phone.
GATEWAY_MODE = os.environ.get("GATEWAY_MODE", "stub").strip().lower()
GATEWAY_URL = os.environ.get("GATEWAY_URL", "http://localhost:8080")
GATEWAY_USER = os.environ.get("SMS_USER", "sms")
GATEWAY_PASS = os.environ.get("SMS_PASS", "")
SIM_NUMBER = int(os.environ.get("SIM_NUMBER", "1"))  # 1 = Telenor (gave delivery reports)
POLL_SECONDS = float(os.environ.get("POLL_SECONDS", "2"))

HOST = os.environ.get("KHABAR_HOST", "127.0.0.1")
PORT = int(os.environ.get("PORT", "8000"))

# Demo clock: 10 means 10 demo minutes pass every real minute.
DEMO_SPEED = float(os.environ.get("KHABAR_DEMO_SPEED", "10"))

SPOTTER_WINDOW_MIN = 10      # two spotters must agree within this many minutes
SENSOR_WINDOW_MIN = 15       # a sensor reading counts for this long
SENSOR_DANGER_CM = 310       # level at or above this counts as danger
SENSOR_RISE_CM_PER_10MIN = 40  # rise at or above this counts as danger
TOURIST_HOURS = 72
MAX_LOG = 50


def norm_phone(p):
    """Turn 0300..., 92300..., +92300... into +92300... . Leaves other text alone."""
    p = re.sub(r"[\s\-()]", "", str(p or ""))
    if p.startswith("00"):
        p = "+" + p[2:]
    elif p.startswith("0"):
        p = "+92" + p[1:]
    elif p.startswith("92"):
        p = "+" + p
    return p


def _parse_real_people():
    """KHABAR_REAL="+923xx:Name:cluster:role,+923yy:Name2:cluster:role"
    Only these numbers ever get a real SMS. Everyone else in the demo data is fake."""
    out = []
    for item in os.environ.get("KHABAR_REAL", "").split(","):
        item = item.strip()
        if not item:
            continue
        parts = [x.strip() for x in item.split(":")]
        phone = norm_phone(parts[0])
        name = parts[1] if len(parts) > 1 and parts[1] else "Test phone"
        cluster = parts[2] if len(parts) > 2 and parts[2] else "khwazakhela"
        role = parts[3] if len(parts) > 3 and parts[3] else "resident"
        out.append((phone, name, cluster, role))
    return out


REAL_PEOPLE = _parse_real_people()
REAL_PHONES = {p[0] for p in REAL_PEOPLE}
