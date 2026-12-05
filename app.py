"""Khabar Flask app. Run:  python3 app.py   then open http://localhost:8000"""
from flask import Flask, jsonify, render_template, request

import config
import gateway
import logic
import scheduler
import state


def _ok(result=(True, "")):
    ok, err = result
    return jsonify({"ok": True}) if ok else (jsonify({"ok": False, "error": err}), 400)


def _body():
    data = request.get_json(silent=True)
    return data if isinstance(data, dict) else {}


def create_app(start_threads=True):
    app = Flask(__name__)

    @app.get("/")
    def index():
        return render_template("index.html")

    @app.get("/dashboard")
    def dashboard():
        return render_template("dashboard.html")

    @app.get("/api/status")
    def api_status():
        resp = jsonify(logic.build_status())
        resp.headers["Cache-Control"] = "no-store"
        return resp

    @app.get("/api/gateway/health")
    def api_health():
        return jsonify(gateway.get_health())

    @app.post("/api/alert/trigger")
    def api_trigger():
        b = _body()
        level = str(b.get("level", "")).upper()
        place = logic.find_place(b.get("place", ""))
        if level not in logic.LEVELS:
            return _ok((False, "level must be F1, F2 or F3"))
        if not place:
            return _ok((False, "unknown place"))
        return _ok(logic.report(level, place["name"], reporter="operator", label="Operator"))

    @app.post("/api/alert/force")
    def api_force():
        return _ok(logic.force())

    @app.post("/api/alert/end")
    def api_end():
        return _ok(logic.end_alert())

    @app.post("/api/sensor")
    def api_sensor():
        b = _body()
        try:
            station = str(b["station"])
            level = float(b["level_cm"])
            rise = float(b.get("rise_cm_per_10min", 0))
        except (KeyError, TypeError, ValueError):
            return _ok((False, "need station, level_cm and rise_cm_per_10min"))
        level = int(level) if level.is_integer() else level
        rise = int(rise) if rise.is_integer() else rise
        return _ok(logic.sensor(station, level, rise))

    @app.post("/api/simulate/reply")
    def api_sim():
        b = _body()
        phone, text = b.get("phone"), b.get("text")
        if not phone or text is None:
            return _ok((False, "need phone and text"))
        logic.handle_incoming(phone, str(text))
        return _ok()

    @app.post("/api/reset")
    def api_reset():
        logic.reset_all()
        return _ok()

    @app.post("/sms/incoming")
    def sms_incoming():
        b = _body()
        if not b.get("from") or b.get("text") is None:
            return _ok((False, "need from and text"))
        logic.handle_incoming(b["from"], str(b["text"]))
        return _ok()

    if start_threads:
        gateway.start(logic.handle_incoming)
        scheduler.start()
    return app


if __name__ == "__main__":
    print("Khabar backend. Gateway mode: %s" % config.GATEWAY_MODE)
    if config.GATEWAY_MODE == "real":
        if config.REAL_PHONES:
            print("Real SMS will go ONLY to:", ", ".join(state.mask(p) for p in sorted(config.REAL_PHONES)))
        else:
            print("WARNING: KHABAR_REAL is empty, so no real SMS will be sent to anyone.")
    create_app().run(host=config.HOST, port=config.PORT, debug=False, threaded=True)
