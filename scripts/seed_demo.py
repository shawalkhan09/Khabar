"""Put the demo back to a clean start:  python3 scripts/seed_demo.py"""
import _api

print(_api.post("/api/reset"))
st = _api.get("/api/status")
print("People:", st["totals"]["people"], "| Alert:", st["alert"])
