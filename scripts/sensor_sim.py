"""Pretend the river sensor at Matta is rising:  python3 scripts/sensor_sim.py
The last reading is above the danger line, so a pending spotter report becomes a broadcast."""
import time

import _api

READINGS = [(210, 10), (245, 20), (280, 30), (312, 45)]
for level, rise in READINGS:
    print("Matta", level, "cm, rise", rise, _api.post(
        "/api/sensor", {"station": "Matta", "level_cm": level, "rise_cm_per_10min": rise}))
    time.sleep(2)
