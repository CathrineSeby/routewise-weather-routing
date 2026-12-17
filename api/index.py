import json
import os
from http.server import BaseHTTPRequestHandler
from datetime import datetime, timezone
from routing.views import live_routes

class handler(BaseHTTPRequestHandler):
    def _send(self, status, payload):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Access-Control-Allow-Origin", os.getenv("CORS_ALLOWED_ORIGINS", "*"))
        self.send_header("Access-Control-Allow-Methods", "POST, GET, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self):
        self._send(204, {})

    def do_GET(self):
        if self.path.rstrip("/") == "/api/health":
            self._send(200, {"ok": True, "service": "routewise-api"})
        else:
            self._send(404, {"error": "Not found"})

    def do_POST(self):
        if self.path.rstrip("/") != "/api/routes/analyze":
            self._send(404, {"error": "Not found"})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            payload = json.loads(self.rfile.read(length) or b"{}")
            origin = payload.get("origin", "").strip()
            destination = payload.get("destination", "").strip()
            if not origin or not destination:
                raise ValueError("origin and destination are required")
            load = float(payload.get("load_weight_lb", 0))
            interval = int(payload.get("interval_miles", 25))
            departure = datetime.fromisoformat(payload.get("departure_at", "").replace("Z", "+00:00")) if payload.get("departure_at") else datetime.now(timezone.utc)
            if departure.tzinfo is None:
                departure = departure.replace(tzinfo=timezone.utc)
            self._send(200, live_routes(origin, destination, departure, load, interval))
        except (ValueError, TypeError, json.JSONDecodeError) as error:
            self._send(400, {"error": str(error) or "Invalid request"})
        except Exception as error:
            self._send(502, {"error": f"Routing provider unavailable: {error}"})
