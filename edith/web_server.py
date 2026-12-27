"""Local web interface that serves DOT and forwards questions to Edith."""
import json
import os
import tempfile
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from chat_core import ChatBackendError, LLM_MODEL, ask_ollama, new_history
from desktop_actions import DesktopActionError, handle_desktop_command
from voice_input import transcribe_file

HOST = "127.0.0.1"
PORT = int(os.environ.get("EDITH_DOT_PORT", "8765"))
DOT_FILE = Path(__file__).resolve().parent.parent / "DOT.html"
NEURO_FILE = Path(r"C:\Nischal-AllFiles\neuro\neuro-lab.html")
CHAT_HISTORY = new_history()
CHAT_LOCK = threading.Lock()
ACTION_LOCK = threading.Lock()
MAX_VOICE_BYTES = 12 * 1024 * 1024


class EdithDotHandler(BaseHTTPRequestHandler):
    server_version = "EdithDOT/1.0"

    def log_message(self, format_string, *args):
        print("[DOT] " + format_string % args)

    def send_json(self, status, data):
        body = json.dumps(data).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        route = urlsplit(self.path).path
        if route in ("/", "/index.html"):
            if not DOT_FILE.is_file():
                self.send_error(404, "DOT.html was not found beside the Edith folder.")
                return
            body = DOT_FILE.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("Permissions-Policy", "microphone=(self)")
            self.end_headers()
            self.wfile.write(body)
            return
        if route in ("/neuro/", "/neuro/index.html"):
            if not NEURO_FILE.is_file():
                self.send_error(404, "The NeuroViz project file was not found.")
                return
            body = NEURO_FILE.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)
            return
        if route == "/health":
            self.send_json(200, {"ok": True})
            return
        self.send_error(404, "Not found")

    def require_local_origin(self):
        origin = urlsplit(self.headers.get("Origin", ""))
        allowed_hosts = {HOST, "localhost"}
        if (
            origin.scheme != "http"
            or (origin.hostname or "").lower() not in allowed_hosts
            or origin.port != PORT
        ):
            self.send_json(403, {"error": "This local assistant only accepts requests from DOT."})
            return False
        return True

    def _content_length(self, maximum):
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            self.send_json(400, {"error": "Invalid request length."})
            return None
        if length <= 0 or length > maximum:
            self.send_json(413, {"error": "The request is empty or too large."})
            return None
        return length

    def transcribe_voice(self):
        if not self.require_local_origin():
            return
        length = self._content_length(MAX_VOICE_BYTES)
        if length is None:
            return

        media_type = self.headers.get("Content-Type", "").split(";", 1)[0].strip().lower()
        suffixes = {
            "audio/webm": ".webm",
            "audio/ogg": ".ogg",
            "audio/mp4": ".m4a",
            "audio/wav": ".wav",
            "audio/x-wav": ".wav",
        }
        suffix = suffixes.get(media_type)
        if suffix is None:
            self.send_json(415, {"error": "The browser sent an unsupported audio format."})
            return

        temp_path = None
        try:
            audio = self.rfile.read(length)
            if len(audio) != length:
                self.send_json(400, {"error": "The audio upload was incomplete."})
                return
            with tempfile.NamedTemporaryFile(prefix="edith_", suffix=suffix, delete=False) as temp_file:
                temp_file.write(audio)
                temp_path = temp_file.name
            transcript = transcribe_file(temp_path)
            if not transcript:
                self.send_json(422, {"error": "I could not hear any words. Try recording again."})
                return
            self.send_json(200, {"transcript": transcript})
        except Exception as error:
            print("[Edith] Local transcription failed: {}".format(error))
            self.send_json(503, {"error": "Local transcription failed: {}".format(error)})
        finally:
            if temp_path:
                try:
                    os.unlink(temp_path)
                except OSError:
                    pass

    def handle_voice_turn(self):
        if not self.require_local_origin():
            return
        length = self._content_length(12000)
        if length is None:
            return
        try:
            request_data = json.loads(self.rfile.read(length).decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            self.send_json(400, {"error": "The voice request was not valid JSON."})
            return
        text = request_data.get("text") if isinstance(request_data, dict) else None
        if not isinstance(text, str) or not text.strip():
            self.send_json(400, {"error": "I did not receive a question."})
            return
        text = text.strip()
        if len(text) > 4000:
            self.send_json(413, {"error": "Please keep voice requests under 4,000 characters."})
            return

        try:
            with ACTION_LOCK:
                action = handle_desktop_command(text)
        except DesktopActionError as error:
            self.send_json(400, {"error": str(error)})
            return
        except Exception as error:
            print("[Edith] Desktop action failed: {}".format(error))
            self.send_json(500, {"error": "Edith could not complete that desktop action."})
            return
        if action is not None:
            self.send_json(200, action)
            return

        try:
            with CHAT_LOCK:
                answer = ask_ollama(text, CHAT_HISTORY)
        except ChatBackendError as error:
            print("[Edith] Ollama request failed: {}".format(error))
            self.send_json(
                503,
                {"error": "Edith could not reach Ollama. Start Ollama and make sure the {} model is available.".format(LLM_MODEL)},
            )
            return
        except Exception as error:
            print("[Edith] Unexpected voice chat error: {}".format(error))
            self.send_json(500, {"error": "Edith hit an unexpected error."})
            return

        self.send_json(200, {"kind": "chat", "reply": answer})

    def do_POST(self):
        route = urlsplit(self.path).path
        if route == "/api/transcribe":
            self.transcribe_voice()
            return
        if route == "/api/voice-turn":
            self.handle_voice_turn()
            return
        if route != "/api/ask":
            self.send_error(404, "Not found")
            return

        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            self.send_json(400, {"error": "Invalid request length."})
            return
        if length <= 0 or length > 16000:
            self.send_json(413, {"error": "Please send a shorter question."})
            return

        try:
            request_data = json.loads(self.rfile.read(length).decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            self.send_json(400, {"error": "The question was not valid JSON."})
            return

        question = request_data.get("question") if isinstance(request_data, dict) else None
        if not isinstance(question, str) or not question.strip():
            self.send_json(400, {"error": "Enter a question for Edith."})
            return
        question = question.strip()
        if len(question) > 4000:
            self.send_json(413, {"error": "Please keep questions under 4,000 characters."})
            return

        try:
            with CHAT_LOCK:
                answer = ask_ollama(question, CHAT_HISTORY)
        except ChatBackendError as error:
            print("[Edith] Ollama request failed: {}".format(error))
            self.send_json(
                503,
                {
                    "error": (
                        "Edith could not reach Ollama. Start Ollama and make sure the {} model is available.".format(LLM_MODEL)
                    )
                },
            )
            return
        except Exception as error:
            print("[Edith] Unexpected chat error: {}".format(error))
            self.send_json(500, {"error": "Edith hit an unexpected error."})
            return

        self.send_json(200, {"answer": answer})


def main():
    if not DOT_FILE.is_file():
        raise SystemExit(
            "DOT.html was not found. Keep DOT.html on the Desktop beside the edith folder."
        )

    try:
        server = ThreadingHTTPServer((HOST, PORT), EdithDotHandler)
    except OSError as error:
        raise SystemExit(
            "Edith + DOT could not start on port {}: {}".format(PORT, error)
        ) from error

    address = "http://{}:{}/".format(HOST, PORT)
    print("Edith + DOT is ready at {}".format(address))
    print("Keep this window open while using DOT. Press Ctrl+C to stop.")
    threading.Timer(0.8, lambda: webbrowser.open(address)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping Edith + DOT.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
