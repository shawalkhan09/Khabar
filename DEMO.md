# Khabar demo guide

## Before you start (5 minutes)

1. Phone connected by USB, SMS Gateway app open, Local Server on.
2. In the platform-tools folder: `./adb forward tcp:8080 tcp:8080`
3. In the project folder, in the terminal you will keep open:
   ```
   export SMS_PASS='password from the gateway app'
   export GATEWAY_MODE=real
   export KHABAR_REAL='+92...:Keypad:matta:spotter,+92...:Friend A:khwazakhela:resident,+92...:Friend B:khwazakhela:resident'
   python3 app.py
   ```
4. Open http://localhost:8000/dashboard. The gateway chip should say connected. If it says not connected, the adb forward or the password is wrong.
5. Keypad phone and the two friends' phones switched on, with signal.

## Demo (about 3 minutes)

1. **Landing page** (10 s): show the problem and the tagline.
2. **Dashboard, no alert** (10 s): 32 fake people plus the real phones, all "Not alerted".
3. **Spotter report** (20 s): click **Trigger F3 Matta**, or text `F3 MATTA` from the keypad phone (it is the spotter). The banner says "Awaiting second confirmation".
4. **Sensor confirms** (20 s): in a second terminal run `python3 scripts/sensor_sim.py`. The banner turns to F3 and the alert goes out, nearest village first. Show the real phones receiving the SMS.
5. **Replies** (40 s): reply `1` from one friend, `2` from the other. The dashboard updates within about 3 seconds. Run `python3 scripts/auto_replies.py` so the fake residents reply too.
6. **Silent people** (30 s): wait a few seconds (the demo clock runs 10 times faster). The log shows retry, then neighbours asked, then "No reply".
7. **Help request** (20 s): show the `2` request, the assigned helper, and the log line.
8. **End the alert** (10 s): click **End alert**. The all-clear SMS arrives on the phones.

## If something goes wrong

- **Phone fails:** stop the app, run `GATEWAY_MODE=stub python3 app.py`. The whole demo still works on screen; use the pre-recorded clip of the phones.
- **Dashboard looks stuck:** click **Reset**.
- **Reset between takes:** `python3 scripts/seed_demo.py`.
