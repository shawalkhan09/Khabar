# Khabar

**Paani se pehle khabar.** (News before the water.)

A flash-flood early-warning relay that works over plain SMS. No internet and no app are needed on the phones that receive the alert, and it works on any keypad phone.

Team: **subtle** · Track: **Jugaad 2.0** (theme: "Innovation Through Constraints")

---

## The problem

When a river in a mountain valley rises, the villages downstream have only minutes to react. Warning systems usually assume a smartphone, mobile data and an app. In the valleys, data is weak or gone, many people use basic keypad phones, and nobody installs an app they have never heard of.

SMS is the one channel that works on every phone and does not need data.

## Who it is for

- **Families in flood-prone villages**, including people who only own a keypad phone.
- **Upstream spotters** (people who live near the river and can see it rising).
- **Cluster leads** (a trusted person in each village, such as an imam or a volunteer) and **volunteers** who check on neighbours.
- **Tourists**, who can text `JOIN SWAT` to get alerts for 72 hours.

## The constraints we designed around

| Constraint | How Khabar handles it |
|---|---|
| No internet for the person receiving the alert | Normal SMS. No app, no data. |
| Basic keypad phones | Short Roman Urdu messages, 160 characters or less, plain characters only. |
| Almost no budget | One ordinary Android phone with a SIM, connected to a laptop. No paid SMS service. |
| People cannot read long instructions | One-key replies: `1` = safe, `2` = need help. |
| Villages nearer the river have less time | The alert goes to the nearest village first and says how many minutes the water needs to reach each village. |

## How it works

1. **A spotter texts a code**, for example `F3 MATTA` (F1 = watch, F2 = warning, F3 = danger).
2. **Khabar checks the report** so one mistaken text cannot cause a panic. F1 goes to spotters only. F2 and F3 are broadcast when two spotters agree within 10 minutes, or one spotter agrees with a river sensor reading. Otherwise the alert waits as "pending" and the operator can force it.
3. **Everyone downstream gets an SMS**, nearest village first, with the level and the minutes left.
4. **Everyone replies `1` (safe) or `2` (need help).**
5. **If someone stays silent**, Khabar sends a retry, then asks up to two safe neighbours and the cluster lead to check on them, then shows the person on the dashboard as "No reply".
6. **Help requests** (`2`, or `2 3` for three people) go to the cluster lead and to safe neighbours.
7. A neighbour who has checked on someone replies `OK <name>` and the dashboard updates.
8. **The operator ends the alert** and everyone gets an all-clear SMS.

A live web dashboard shows the alert, the countdown for each village, every person's status, and an event log. It refreshes every 3 seconds.

```
 Spotter / sensor / operator
          |
   Khabar backend (Flask, on a laptop)  <---->  Web dashboard
          |  USB cable (no Wi-Fi or internet needed)
          v
 Android phone running "SMS Gateway for Android" (open source)
          |  normal mobile-network SMS
          v
 People's phones  --- replies (1, 2, OK name) --->  back to the gateway phone
```

## What we tested

Tested on 5 December 2026 with a real gateway phone and real SIMs.

| Test | Result |
|---|---|
| English SMS to a keypad phone | Arrived in 8.4 s, text correct |
| Time for the gateway to hand a message to the network | 1.4 s |
| Urdu and Pashto SMS | Display correctly on a keypad phone, including Pashto-only letters |
| Long Urdu SMS (about 120 characters) | Full text readable, right order |
| Reply `1` from the keypad phone | Received by the gateway |
| Replies typed in different ways (`4`, ` 1`, `Ok`, `Haan 1`) | All received exactly as typed |
| Alert sent while the phone was switched off | Arrived within 1 minute of switching on |
| One alert to 3 numbers | All arrived at almost the same time |
| Forward from the keypad phone to a third phone | Arrived in a few seconds |
| Delivery report, Telenor SIM | "Delivered" in 8.3 s (1 test) |
| Delivery report, Jazz SIM | Stayed at "Sent" (2 tests) |
| Backend logic tests (`tests/test_flow.py`) | 144 checks pass in stub mode |
| Real-phone code path against a fake phone (`tests/test_gateway.py`) | Pass |

The gateway phone had no internet during these tests, and sending still worked, because SMS uses the SIM's mobile network.

## Run it

**You need:** Python 3, an Android phone with a SIM, a USB cable, and Android `platform-tools` (adb).

### Without a phone (stub mode, safe)

```
pip3 install flask
python3 app.py
```

Open http://localhost:8000 (landing page) and http://localhost:8000/dashboard. Nothing is sent to any phone in stub mode.

Demo helpers (run each in its own terminal while the app is running):

```
python3 scripts/seed_demo.py       # reset to a clean start
python3 scripts/sensor_sim.py      # river sensor at Matta rises above the danger line
python3 scripts/auto_replies.py    # fake residents reply, so the dashboard moves on its own
```

### With the real phone

1. On the phone: turn on Developer options and USB debugging, install **SMS Gateway for Android**, allow its permissions, and turn on **Local Server**.
2. Connect the phone and link the port (in the platform-tools folder):
   ```
   ./adb forward tcp:8080 tcp:8080
   ```
3. Start Khabar in real mode. `KHABAR_REAL` lists the only numbers that will ever receive a real SMS, as `number:name:cluster:role`:
   ```
   export SMS_PASS='password shown in the gateway app'
   export GATEWAY_MODE=real
   export KHABAR_REAL='+92300XXXXXXX:Keypad:matta:spotter,+92301XXXXXXX:Friend:khwazakhela:resident'
   python3 app.py
   ```

Every other person in the demo data is fake, so their messages appear on the dashboard but are never sent. Real replies are read from the phone's inbox every 2 seconds.

## Honest limits

- **The residents, leads and arrival times in the demo are made up.** Real arrival times would come from the district.
- **The river sensor is simulated** by `scripts/sensor_sim.py`. Reading from a real sensor is the next step.
- **Not tested at scale.** The real SMS test used up to 3 phones at once, not hundreds. Android and carriers may limit bulk sending.
- **If the mobile network is down, SMS is down too.** Khabar cannot help in that case.
- **Delivery reports vary by network.** Telenor returned "Delivered" in our test; Jazz did not.
- **Replies must be exactly `1`, `2`, `2 <number>` or `OK <name>`.** Capital letters and extra spaces are ignored. Anything else gets a short help message.
- **The gateway phone needs power, signal and SIM balance** for the whole time.
- **State is kept in memory.** Restarting the app resets the demo.

## Team

**subtle**

## Links

- GitHub: TODO
- Deployed project: TODO
- Demo video: TODO
