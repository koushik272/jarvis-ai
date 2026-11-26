"""
JarvisAI - Localhost Web Server
Serves the JARVIS Holographic Web HUD locally on http://localhost:8000
and connects browser voice input directly to local desktop automation (Playwright/Chrome).
"""

from __future__ import annotations

import json
import logging
import mimetypes
import os
import sys
import threading
import urllib.parse
import webbrowser
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Optional

# Ensure project root is in sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.assistant import JarvisAssistant
from app.settings import AppConfig

logger = logging.getLogger("JarvisAI.WebServer")


class JarvisLocalHTTPHandler(SimpleHTTPRequestHandler):
    """Handles static files from public/ and dispatches /api/command to local JarvisAssistant."""

    assistant: Optional[JarvisAssistant] = None
    public_dir: Path = PROJECT_ROOT / "public"

    def __init__(self, *args, **kwargs):
        # Set directory to public/ for static file serving
        super().__init__(*args, directory=str(self.public_dir), **kwargs)

    def _send_cors_headers(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization")

    def do_OPTIONS(self):
        self.send_response(200)
        self._send_cors_headers()
        self.end_headers()

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)

        # API health check
        if parsed.path in ("/api/health", "/api/status"):
            self.send_response(200)
            self._send_cors_headers()
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            data = {
                "status": "online",
                "mode": "localhost_automation",
                "sleeping": self.assistant.is_sleeping() if self.assistant else False,
            }
            self.wfile.write(json.dumps(data).encode("utf-8"))
            return

        # Serve index.html for root path
        if parsed.path in ("/", ""):
            self.path = "/index.html"

        return super().do_GET()

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)

        if parsed.path in ("/api/command", "/api/index"):
            content_length = int(self.headers.get("Content-Length", 0))
            raw_body = self.rfile.read(content_length) if content_length > 0 else b"{}"

            try:
                body = json.loads(raw_body.decode("utf-8"))
            except Exception:
                body = {}

            command_text = body.get("command") or body.get("query") or body.get("text") or ""
            logger.info(f"Localhost command received: {command_text}")

            response_data = {
                "success": False,
                "response": "No command received.",
                "spoken_response": "I didn't catch that, Sir.",
                "action": "none",
            }

            if self.assistant and command_text.strip():
                try:
                    result = self.assistant.process_message(command_text.strip())
                    response_data = {
                        "success": result.success,
                        "response": result.text,
                        "spoken_response": result.spoken_text or result.text,
                        "action": result.action,
                    }
                except Exception as e:
                    logger.error(f"Error processing command on localhost: {e}")
                    response_data = {
                        "success": False,
                        "response": f"Execution error: {e}",
                        "spoken_response": "An error occurred while executing that command, Sir.",
                        "action": "error",
                    }

            self.send_response(200)
            self._send_cors_headers()
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps(response_data).encode("utf-8"))
            return

        self.send_error(404, "Endpoint not found")


class JarvisWebServer:
    """Manages the lifecycle of the localhost Jarvis web server."""

    def __init__(self, host: str = "127.0.0.1", port: int = 3000):
        self.host = host
        self.port = port
        self.config = AppConfig.load()
        self.assistant = JarvisAssistant(config=self.config)
        self.server: Optional[ThreadingHTTPServer] = None
        self._thread: Optional[threading.Thread] = None

    def start(self, open_browser: bool = True):
        JarvisLocalHTTPHandler.assistant = self.assistant
        self.server = ThreadingHTTPServer((self.host, self.port), JarvisLocalHTTPHandler)
        url = f"http://localhost:{self.port}"
        print("=" * 65)
        print("⚡ JARVIS LOCALHOST CONTROLLER ONLINE")
        print(f"👉 Local Web HUD: {url}")
        print("🎤 Speech & Browser Automation: ACTIVE")
        print("=" * 65)
        print("Speak into your browser microphone or type commands.")
        print("Commands will directly control your local browser and computer!")
        print("Press Ctrl+C to stop the server.\n")

        if open_browser:
            # Open the localhost HUD in default browser
            threading.Timer(1.2, lambda: webbrowser.open(url)).start()

        try:
            self.server.serve_forever()
        except KeyboardInterrupt:
            print("\nShutting down JARVIS localhost server...")
            self.stop()

    def stop(self):
        if self.server:
            self.server.shutdown()
            self.server.server_close()
        if self.assistant:
            self.assistant.shutdown()


def main():
    import argparse

    parser = argparse.ArgumentParser(description="Run JARVIS Localhost Automation Web Server")
    parser.add_argument("--port", type=int, default=3000, help="Port to run on (default: 3000)")
    parser.add_argument("--no-browser", action="store_true", help="Do not open browser automatically")
    args = parser.parse_args()

    server = JarvisWebServer(port=args.port)
    server.start(open_browser=not args.no_browser)


if __name__ == "__main__":
    main()
