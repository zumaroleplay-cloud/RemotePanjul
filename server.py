#!/usr/bin/env python3
"""
Laptop Remote - server di laptop.

Setup (sekali saja):
  pip install pyautogui pyperclip

Jalankan:
  python3 server.py

Lalu di laptop buka http://localhost:8765 dan pilih "Laptop ini".
Di HP (Android), buka http://IP_LAPTOP:8765/remote atau file remote.html.
Masukkan IP laptop dan PIN yang tampil di layar laptop. Kalau cocok, tersambung.

Catatan:
- macOS: kasih izin Accessibility ke Terminal (System Settings > Privacy & Security).
- Linux: butuh X11 (Wayland membatasi kontrol kursor).
"""
import json
import os
import secrets
import socket
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pyautogui
import pyperclip

HERE = os.path.dirname(os.path.abspath(__file__))

pyautogui.FAILSAFE = False  # pojok layar tidak menghentikan script
pyautogui.PAUSE = 0          # gerakan kursor mulus

PORT = 8765
PIN = str(secrets.randbelow(900000) + 100000)  # PIN acak tiap kali dijalankan
STATE = {"paired": False, "phone_ip": None}

MOD = "command" if sys.platform == "darwin" else "ctrl"
ALLOWED_KEYS = {
    "enter", "backspace", "esc", "tab", "up", "down", "left", "right",
    "space", "delete", "home", "end", "pageup", "pagedown",
}
MODIFIERS = {"ctrl", "shift", "alt", "command", "win"}


def local_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80))
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()


LOCAL_IP = local_ip()


def handle(action):
    t = action.get("type")

    if t == "move":
        pyautogui.moveRel(int(action["dx"]), int(action["dy"]))

    elif t == "click":
        clicks = 2 if action.get("double") else 1
        pyautogui.click(button=action.get("button", "left"), clicks=clicks)

    elif t == "scroll":
        pyautogui.scroll(-int(action["dy"]))

    elif t == "text":
        text = action.get("text", "")
        if text.isascii():
            pyautogui.write(text, interval=0)
        else:
            # Untuk karakter non-ASCII (huruf beraksen, emoji, dll.)
            pyperclip.copy(text)
            pyautogui.hotkey(MOD, "v")

    elif t == "key":
        k = action.get("key", "")
        if k in ALLOWED_KEYS:
            pyautogui.press(k)

    elif t == "hotkey":
        keys = []
        for k in action.get("keys", []):
            if k == "ctrl":
                keys.append(MOD)
            elif k in MODIFIERS or k in ALLOWED_KEYS or len(k) == 1:
                keys.append(k)
        if keys:
            pyautogui.hotkey(*keys)


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass  # biar terminal tidak penuh log

    def end_headers(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        super().end_headers()

    def do_OPTIONS(self):
        self.send_response(204)
        self.end_headers()

    def _send(self, code, body, ctype):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _json(self, code, obj):
        self._send(code, json.dumps(obj).encode("utf-8"), "application/json")

    def _file(self, name):
        with open(os.path.join(HERE, name), "rb") as f:
            self._send(200, f.read(), "text/html; charset=utf-8")

    def _body(self):
        length = int(self.headers.get("Content-Length", 0))
        return json.loads(self.rfile.read(length) or b"{}")

    def do_GET(self):
        if self.path in ("/", "/laptop"):
            return self._file("laptop.html")
        if self.path == "/remote":
            return self._file("remote.html")
        if self.path == "/api/info":
            return self._json(200, {"ip": LOCAL_IP, "port": PORT, "pin": PIN})
        if self.path == "/api/status":
            return self._json(200, STATE)
        self.send_error(404)

    def do_POST(self):
        try:
            data = self._body()
        except (ValueError, json.JSONDecodeError):
            return self._json(400, {"ok": False, "error": "bad json"})

        if self.path == "/api/pair":
            if data.get("pin") == PIN and str(data.get("ip", "")).strip() == LOCAL_IP:
                STATE["paired"] = True
                STATE["phone_ip"] = self.client_address[0]
                return self._json(200, {"ok": True})
            return self._json(403, {"ok": False, "error": "IP atau PIN tidak cocok"})

        if self.path == "/api/action":
            if data.get("pin") != PIN:
                return self._json(403, {"ok": False, "error": "PIN salah"})
            try:
                handle(data)
            except Exception as e:  # satu aksi gagal jangan mematikan server
                print("Error:", e)
            return self._json(200, {"ok": True})

        self.send_error(404)


if __name__ == "__main__":
    print("=" * 44)
    print(f"  Buka di laptop : http://localhost:{PORT}")
    print(f"  IP laptop      : {LOCAL_IP}")
    print(f"  PIN            : {PIN}")
    print("=" * 44)
    print("Tekan Ctrl+C untuk berhenti.")
    ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
