"""Small standard-library webhook receiver for post-call payloads.

Dry-run mode is the default: the server returns the normalised lead, the
score, and the GoHighLevel payloads it would send, without calling any
real API. Set DRY_RUN=false and provide real credentials in .env only
when you are ready to connect a real GoHighLevel account.

Run from the repository root:

    python3 -m app.main
"""

from __future__ import annotations

import json
import os
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from app.lead import process_payload

GHL_CONTACT_UPSERT_URL = "https://services.leadconnectorhq.com/contacts/upsert"


def load_env(path: str = ".env") -> None:
    """Load simple KEY=value pairs from .env if the file exists."""
    env_file = Path(path)
    if not env_file.exists():
        return
    for line in env_file.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip())


def send_to_gohighlevel(contact_payload: dict) -> dict:
    """Upsert the contact in GoHighLevel. Only called when not dry-run."""
    api_key = os.environ.get("GHL_API_KEY", "")
    if not api_key or api_key == "YOUR_GHL_API_KEY":
        raise RuntimeError("GHL_API_KEY is not configured")
    request = urllib.request.Request(
        GHL_CONTACT_UPSERT_URL,
        data=json.dumps(contact_payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "Version": "2021-07-28",
        },
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=20) as response:
        return json.loads(response.read().decode("utf-8"))


class WebhookHandler(BaseHTTPRequestHandler):
    def do_POST(self) -> None:  # noqa: N802 (stdlib naming)
        if self.path != "/webhook":
            self._send_json(404, {"error": "Not found. POST to /webhook"})
            return
        try:
            length = int(self.headers.get("Content-Length", 0))
            payload = json.loads(self.rfile.read(length) or b"{}")
            result = process_payload(
                payload,
                location_id=os.environ.get("GHL_LOCATION_ID", "YOUR_GHL_LOCATION_ID"),
                pipeline_id=os.environ.get("GHL_PIPELINE_ID", "YOUR_GHL_PIPELINE_ID"),
                pipeline_stage_id=os.environ.get(
                    "GHL_PIPELINE_STAGE_ID", "YOUR_GHL_PIPELINE_STAGE_ID"
                ),
            )
        except (ValueError, json.JSONDecodeError) as error:
            self._send_json(400, {"error": str(error)})
            return

        dry_run = os.environ.get("DRY_RUN", "true").lower() != "false"
        result["dry_run"] = dry_run
        if not dry_run:
            try:
                result["gohighlevel_response"] = send_to_gohighlevel(
                    result["gohighlevel"]["contact"]
                )
            except Exception as error:  # report, do not crash the server
                self._send_json(502, {"error": f"GoHighLevel request failed: {error}"})
                return
        self._send_json(200, result)

    def _send_json(self, status: int, body: dict) -> None:
        data = json.dumps(body, indent=2).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, format: str, *args) -> None:
        print(f"{self.address_string()} - {format % args}")


def main() -> None:
    load_env()
    port = int(os.environ.get("PORT", "8080"))
    server = HTTPServer(("0.0.0.0", port), WebhookHandler)
    mode = "dry-run" if os.environ.get("DRY_RUN", "true").lower() != "false" else "live"
    print(f"Listening on http://localhost:{port}/webhook ({mode} mode)")
    server.serve_forever()


if __name__ == "__main__":
    main()
