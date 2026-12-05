# Khabar — Shared Contract

This file is the single source of truth for BOTH teammates
(the backend developer and the frontend developer). Nobody changes this file
without telling the other person. If code and this file disagree, this file wins.

---

## 1. Project in one paragraph

Khabar is a flash-flood early-warning relay that works over plain SMS: no
internet, no app, any keypad phone. Upstream spotters text a code ("F3 MATTA").
Everyone downstream gets an SMS with the level and minutes until the water
arrives, nearest village first. Everyone must reply 1 (safe) or 2 (help).
Silent people get a retry, then neighbours are asked to check on them, then they
appear on the dashboard. Help requests go to the cluster lead and safe
neighbours. Tourists text "JOIN SWAT" for 72 hours of alerts. A live web
dashboard shows everything. Tagline: "Paani se pehle khabar."

Hackathon: Jugaad 2.0, theme "Innovation Through Constraints". Team "subtle".

---

## 2. Repo and folder structure (exact)

```
khabar-chain/
  CONTRACT.md            <- this file
  README.md
  DEMO.md
  requirements.txt       <- flask (+ requests if gateway needs it)
  app.py                 <- BACKEND owner
  config.py              <- BACKEND owner
  state.py               <- BACKEND owner
  logic.py               <- BACKEND owner
  messages.py            <- BACKEND owner
  gateway.py             <- BACKEND owner
  scheduler.py           <- BACKEND owner
  scripts/               <- BACKEND owner (seed_demo.py, sensor_sim.py, auto_replies.py)
  tests/                 <- BACKEND owner
  templates/
    index.html           <- FRONTEND owner (landing)
    dashboard.html       <- FRONTEND owner
  static/
    css/style.css        <- FRONTEND owner
    js/dashboard.js      <- FRONTEND owner
    js/landing.js        <- FRONTEND owner (optional)
    mock/status.json     <- FRONTEND owner (copy of section 5 example, for working without backend)
```

Rule: each person only edits the files they own. Shared files: CONTRACT.md, README.md.

Git: backend works on branch `backend`, frontend on branch `frontend`. Merge both
into `main` at the end. Because owned files never overlap, merging is clean.

---

## 3. Fixed tech stack (do not change)

- Backend: Python 3 + Flask, in-memory state (Python dicts). No database required.
- Frontend: plain HTML + CSS + vanilla JS, served by Flask (Jinja templates for
  `index.html` and `dashboard.html`, static CSS/JS). No React, no npm, no build step,
  no CSS frameworks, no JS libraries.
- Dashboard polls `GET /api/status` every 3 seconds.
- Runs on one laptop. No cloud, no internet at demo time.
- SMS goes through an Android phone with a SIM, connected by USB. Only `gateway.py`
  talks to the phone.

Flask routes for pages:
- `GET /` -> `templates/index.html`
- `GET /dashboard` -> `templates/dashboard.html`

---

## 4. Enums (exact strings, used everywhere)

- Flood level: `"F1"` (watch), `"F2"` (warning), `"F3"` (danger), or `null` (no alert)
- Alert status: `"none"`, `"pending"` (waiting for confirmation), `"active"`, `"ended"`
- Person status: `"idle"` (not alerted), `"alerted"` (sent, waiting), `"safe"`, `"help"`, `"silent"` (escalated, check in person)
- Person role: `"resident"`, `"lead"`, `"spotter"`, `"tourist"`, `"volunteer"`
- Log type: `"received"`, `"sent"`, `"reply"`, `"escalation"`, `"help"`, `"system"`
- Gateway mode: `"real"`, `"stub"`

Dashboard labels for person status (always show the text, never colour alone):
- idle -> "Not alerted"
- alerted -> "Waiting"
- safe -> "Safe"
- help -> "Needs help"
- silent -> "No reply"

---

## 5. API (exact shapes)

All JSON. Times are ISO 8601 strings in local time (Asia/Karachi). Phones in E.164 (+92...).

### GET /api/status  (the dashboard reads ONLY this)

```json
{
  "server_time": "2026-12-05T10:42:10+05:00",
  "demo_speed": 10,
  "gateway": {
    "mode": "real",
    "connected": true,
    "queue_length": 3,
    "last_sent_at": "2026-12-05T10:42:05+05:00",
    "last_received_at": "2026-12-05T10:41:58+05:00"
  },
  "alert": {
    "id": "a1",
    "level": "F3",
    "status": "active",
    "source_place": "Matta",
    "created_at": "2026-12-05T10:30:00+05:00",
    "confirmed_by": ["spotter", "sensor"],
    "spotter_reports": 1,
    "sensor_confirmed": true
  },
  "places": [
    { "name": "Matta", "order": 0, "arrival_minutes": 0, "is_source": true }
  ],
  "clusters": [
    {
      "id": "khwazakhela",
      "name": "Khwazakhela",
      "order": 1,
      "arrival_minutes": 20,
      "minutes_left": 8.2,
      "lead": { "name": "Imam Sahib", "phone": "+92300XXXXXXX" },
      "counts": { "idle": 0, "alerted": 3, "safe": 14, "help": 1, "silent": 2 },
      "people": [
        {
          "name": "Ayesha",
          "phone": "+92300XXXXXXX",
          "role": "resident",
          "status": "safe",
          "last_reply_at": "2026-12-05T10:33:12+05:00",
          "retries": 0,
          "help_count": null,
          "assigned_helper": null
        }
      ]
    }
  ],
  "totals": { "people": 32, "idle": 0, "alerted": 6, "safe": 20, "help": 2, "silent": 4 },
  "log": [
    { "time": "2026-12-05T10:33:12+05:00", "type": "reply", "text": "Ayesha (Khwazakhela): SAFE" }
  ]
}
```

Rules:
- When there is no alert: `"alert": null`, every `minutes_left` is `null`, all people `"idle"`.
- `clusters` is always sorted by `order` (nearest first).
- `minutes_left` can go negative (water has arrived): frontend shows "Arrived".
- `log` is newest first, max 50 entries.
- Frontend must not crash if a field is missing or null.

### Operator endpoints (POST, JSON body, return `{"ok": true}` or `{"ok": false, "error": "..."}`)

| Endpoint | Body | Effect |
| --- | --- | --- |
| `POST /api/alert/trigger` | `{"level":"F3","place":"Matta"}` | Same as a spotter SMS |
| `POST /api/alert/force` | `{}` | Broadcast a pending alert now |
| `POST /api/alert/end` | `{}` | All-clear SMS, reset statuses |
| `POST /api/sensor` | `{"station":"Matta","level_cm":310,"rise_cm_per_10min":45}` | Sensor reading |
| `POST /api/simulate/reply` | `{"phone":"+92...","text":"1"}` | Pretend an SMS arrived |
| `POST /api/reset` | `{}` | Reset demo state |

### Gateway webhook (backend only)

`POST /sms/incoming` with `{"from":"+92...","text":"F3 MATTA"}`

### Gateway health

`GET /api/gateway/health` -> same object as `status.gateway`.

---

## 6. SMS rules (backend)

- Roman Urdu, max 160 characters, GSM-7 only (no Urdu script, no emoji).
- Every alert ends with: `Reply 1 (theek) ya 2 (madad).`
- Commands accepted: `F1|F2|F3 <PLACE>`, `1`, `2`, `2 <number>`, `OK <name or phone>`, `JOIN SWAT`, `STOP`. Anything else gets a short help reply.

Verification: F1 goes to spotters only. F2/F3 broadcast when 2 spotters agree
within 10 minutes, or 1 spotter + sensor rise above threshold. Otherwise
status `"pending"` and operator can force.

Escalation per silent person: interval = max(2 min, arrival_minutes / 8),
divided by `demo_speed`. Step 1 retry SMS, step 2 SMS up to 2 safe neighbours +
cluster lead, step 3 status `"silent"`.

---

## 7. Design tokens (frontend)

Use these as CSS variables in `static/css/style.css`. No other colours.

```css
:root {
  --bg: #FBFCFD;
  --surface: #FFFFFF;
  --ink: #0E2235;          /* text, primary buttons */
  --ink-2: #5C6B72;        /* secondary text */
  --link: #1A6CA3;         /* links, highlights on light bg */
  --water: #5BB4E5;        /* the water / brand sky blue; never put white text on it */
  --water-deep: #0E2235;   /* deep water band */
  --line: #E3EAF0;         /* 1px hairlines */

  --safe: #3F7A5C;   --safe-bg: #EAF1EC;
  --help: #A8402E;   --help-bg: #F7E9E6;
  --silent: #B08D57; --silent-bg: #F2ECDE; --silent-text: #6B5530;
  --idle: #8C9499;   --idle-bg: #EEF1F3;
  --waiting: #1A6CA3; --waiting-bg: #E6F0F8;

  --level-f1: #B08D57; --level-f2: #C2410C; --level-f3: #A8402E;

  --font-ui: 'Inter', system-ui, sans-serif;
  --font-num: 'JetBrains Mono', ui-monospace, monospace;
  --radius: 6px;
}
```

Google Fonts link (only this one):
`https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&family=JetBrains+Mono:wght@500&display=swap`

Type scale: 64 / 40 / 24 / 16 / 13 px only.

Hard rules (this is what keeps it from looking hand designed):
- No gradients, glows, drop shadows, blur, emoji, purple.
- No coloured left-border cards. No icon in every card.
- 1px hairlines; radius 6px max (pill shape only for the level badge and primary button).
- Left-aligned headlines. Lots of white space.
- Status colours only for status. Every status also has a text label.
- Text contrast at least 4.5:1. Never white text on `--water`.

Visual references:
- setform.surf: live animated water gauge with a ruler scale and a red danger line.
- serifhealth.com: two-line headline with the second line in another colour; product UI in a tinted panel; simple horizontal bars.
- lithuania.travel: calm public-service layout, map with numbered markers.

---

## 8. Demo data (backend seeds, frontend mock mirrors it)

| Place | Order | Arrival after Matta alert |
| --- | --- | --- |
| Matta (spotter source) | 0 | 0 min |
| Khwazakhela | 1 | 20 min |
| Fizagat | 2 | 35 min |
| Mingora Bypass | 3 | 48 min |

Arrival times are demo estimates. Real values would come from the district.
About 30 fake residents + 2 real test phones (in Khwazakhela).

---

## 9. Definition of done

- Spotter SMS from a real phone triggers alerts to real phones.
- Real phone replying 1 or 2 changes the dashboard within 3 seconds.
- Silent people escalate visibly in the log.
- Dashboard works with `GATEWAY_MODE = "stub"` if the phone fails.
- Landing page and dashboard follow section 7 exactly.
