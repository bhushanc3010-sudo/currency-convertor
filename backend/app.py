# backend/app.py
import os
import time
import json
import requests
from flask import Flask, jsonify, request, send_from_directory
from flask_cors import CORS

APP_ROOT = os.path.dirname(os.path.abspath(__file__))
LOCAL_RATES_FILE = os.path.join(APP_ROOT, "rates.json")
API_URL_BASE = "https://api.exchangerate.host/latest"
DEFAULT_BASE = "USD"
# Provide ~32 currencies by default; frontend can request others if added
DEFAULT_CURRENCIES = [
    "USD","EUR","GBP","JPY","INR","AUD","CAD","CHF","CNY","HKD","SGD","NZD",
    "SEK","NOK","DKK","BRL","ZAR","MXN","RUB","TRY","KRW","IDR","MYR","THB",
    "PHP","VND","ILS","ARS","CLP","EGP","PLN","CZK"
]

# ---- Serve frontend from Flask ----
# frontend-vanilla should be placed as sibling of backend, e.g. ../frontend-vanilla
FRONTEND_DIR = os.path.abspath(os.path.join(APP_ROOT, "..", "frontend-vanilla"))
# If folder doesn't exist, we'll keep static_folder=None but server will still run APIs.
if os.path.isdir(FRONTEND_DIR):
    app = Flask(__name__, static_folder=FRONTEND_DIR, static_url_path="")
else:
    # fallback: no static serving if frontend folder not found
    app = Flask(__name__, static_folder=None)
CORS(app)  # allow cross-origin requests for development

class CurrencyError(Exception):
    pass


def fetch_live_rates(base=DEFAULT_BASE, symbols=None, timeout=8):
    params = {"base": base}
    if symbols:
        params["symbols"] = ",".join(symbols)
    try:
        r = requests.get(API_URL_BASE, params=params, timeout=timeout)
        r.raise_for_status()
        data = r.json()
        if "rates" not in data:
            raise CurrencyError("API response missing 'rates'")
        return {
            "base": data.get("base", base),
            "date": data.get("date", time.strftime("%Y-%m-%d")),
            "rates": data["rates"],
            "fetched_at": int(time.time())
        }
    except requests.RequestException as exc:
        raise CurrencyError(f"Network/API error: {exc}")
    except ValueError:
        raise CurrencyError("Failed to parse API response")


def load_local_rates(path=LOCAL_RATES_FILE):
    if not os.path.exists(path):
        raise CurrencyError("Local rates file not found")
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        if "rates" not in data:
            raise CurrencyError("Invalid local rates format")
        return data
    except Exception as e:
        raise CurrencyError(f"Failed to read local rates: {e}")


def save_local_rates(data, path=LOCAL_RATES_FILE):
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
    except Exception as e:
        raise CurrencyError(f"Failed to save local rates: {e}")


def ensure_local_exists():
    """
    Ensure a local rates.json exists. If missing, try to fetch live rates;
    if that fails, create a minimal fallback file (base -> 1.0).
    """
    if os.path.exists(LOCAL_RATES_FILE):
        return
    try:
        data = fetch_live_rates(symbols=DEFAULT_CURRENCIES)
        save_local_rates(data)
        print("Created local rates.json from live API.")
    except CurrencyError:
        # create minimal fallback with base=USD
        minimal = {
            "base": DEFAULT_BASE,
            "date": time.strftime("%Y-%m-%d"),
            "rates": {DEFAULT_BASE: 1.0},
            "fetched_at": int(time.time())
        }
        save_local_rates(minimal)
        print("Created minimal local rates.json.")


def convert_amount(amount, from_curr, to_curr, rates_data):
    rates = rates_data.get("rates", {})
    base = rates_data.get("base", DEFAULT_BASE)
    from_curr = from_curr.upper()
    to_curr = to_curr.upper()

    if from_curr == to_curr:
        return float(amount)

    try:
        # If base == from -> direct multiply
        if base == from_curr:
            rate_to = rates[to_curr]
            return float(amount) * float(rate_to)
        # If base == to -> divide
        if base == to_curr:
            rate_from = rates[from_curr]
            return float(amount) / float(rate_from)
        # convert via base
        rate_from = rates[from_curr]
        rate_to = rates[to_curr]
        amount_in_base = float(amount) / float(rate_from)
        return amount_in_base * float(rate_to)
    except KeyError as e:
        raise CurrencyError(f"Currency not supported: {e}")
    except Exception as e:
        raise CurrencyError(f"Conversion failed: {e}")

# ---------- Static frontend serving route ----------
# This returns static files from frontend-vanilla. If a path isn't found, it returns index.html (SPA-friendly).
if app.static_folder:
    @app.route("/", defaults={"path": ""})
    @app.route("/<path:path>")
    def serve_frontend(path):
        full_path = os.path.join(app.static_folder, path)
        if path != "" and os.path.exists(full_path):
            return send_from_directory(app.static_folder, path)
        # fallback to index.html
        index_file = os.path.join(app.static_folder, "index.html")
        if os.path.exists(index_file):
            return send_from_directory(app.static_folder, "index.html")
        # if no frontend present, return helpful message
        return jsonify({"ok": False, "error": "Frontend not found. Place frontend-vanilla folder as sibling to backend."}), 404

# ---------- API endpoints ----------
@app.route("/api/rates", methods=["GET"])
def api_rates():
    """Return rates. Try live fetch, fall back to local."""
    try:
        # try live first
        try:
            live = fetch_live_rates(symbols=DEFAULT_CURRENCIES)
            # update local file
            save_local_rates(live)
            source = "live"
            data = live
        except CurrencyError:
            data = load_local_rates()
            source = "local"
        response = {"ok": True, "source": source, "data": data}
        return jsonify(response)
    except CurrencyError as e:
        return jsonify({"ok": False, "error": str(e)}), 500


@app.route("/api/update-local", methods=["POST"])
def api_update_local():
    """Force update local rates.json from API."""
    try:
        live = fetch_live_rates(symbols=DEFAULT_CURRENCIES)
        save_local_rates(live)
        return jsonify({"ok": True, "message": "local updated", "fetched_at": live.get("fetched_at")})
    except CurrencyError as e:
        return jsonify({"ok": False, "error": str(e)}), 500


@app.route("/api/convert", methods=["POST"])
def api_convert():
    """
    JSON body:
    { "amount": 123.45, "from": "USD", "to": "INR", "prefer_live": true/false (optional) }
    """
    payload = request.get_json(force=True, silent=True)
    if not payload:
        return jsonify({"ok": False, "error": "Invalid JSON body"}), 400

    amount = payload.get("amount")
    from_curr = payload.get("from")
    to_curr = payload.get("to")
    prefer_live = payload.get("prefer_live", True)

    if amount is None or from_curr is None or to_curr is None:
        return jsonify({"ok": False, "error": "Provide amount, from and to fields"}), 400

    try:
        # choose rates source
        rates_data = None
        if prefer_live:
            try:
                live = fetch_live_rates(symbols=DEFAULT_CURRENCIES)
                save_local_rates(live)  # refresh local cache
                rates_data = live
                source = "live"
            except CurrencyError:
                rates_data = load_local_rates()
                source = "local"
        else:
            rates_data = load_local_rates()
            source = "local"

        result = convert_amount(amount, from_curr, to_curr, rates_data)
        return jsonify({
            "ok": True,
            "amount": amount,
            "from": from_curr.upper(),
            "to": to_curr.upper(),
            "result": float(result),
            "source": source,
            "rates_meta": {"base": rates_data.get("base"), "date": rates_data.get("date"), "fetched_at": rates_data.get("fetched_at")}
        })
    except CurrencyError as e:
        return jsonify({"ok": False, "error": str(e)}), 400


@app.route("/api/supported", methods=["GET"])
def api_supported():
    try:
        data = load_local_rates()
        return jsonify({"ok": True, "supported": sorted(list(data.get("rates", {}).keys()))})
    except CurrencyError as e:
        return jsonify({"ok": False, "error": str(e)}), 500


if __name__ == "__main__":
    # Ensure local rates exist before starting server (Flask 3 compatibility)
    print("Initializing local rates (if missing)...")
    ensure_local_exists()

    # Run Flask (development) on port 5000 so it serves frontend on same origin
    app.run(host="0.0.0.0", port=5000, debug=True)
