"""Browser end-to-end test: the virtual pad is visible through the Gamepad API.

A real Chromium/Chrome instance is started against a small local test page
that polls ``navigator.getGamepads()`` and POSTs every snapshot back to the
test's HTTP server.  No CDP/websocket dependency is needed.  The test is
skipped when no Chromium/Chrome binary is installed.

Flow: controller starts (capture OFF) -> Chromium opens the page -> F8
toggles capture ON (which also sends the brief right-stick "kick" Chromium
needs as a user gesture) -> the pad appears with ``mapping === "standard"``
and the keys/mouse drive the Gamepad API values -> F8 turns capture OFF and
the pad goes neutral while staying listed -> F9 quits and the pad disappears.
"""

from __future__ import annotations

import http.server
import json
import os
import shutil
import signal
import subprocess
import tempfile
import threading
import time
import unittest

from tests._support import (
    AppProcess,
    make_test_config,
    make_test_keyboard,
    make_test_mouse,
    move_mouse,
    key_down,
    key_up,
    tap_key,
    virtual_pad_paths,
    wait_for_pad_node,
    wait_until,
)

try:
    from evdev import ecodes
except ImportError:  # pragma: no cover
    ecodes = None


PAGE = b"""<!doctype html>
<html><head><meta charset="utf-8"><title>Virtual controller gamepad probe</title></head>
<body style="font-family:monospace;background:#111;color:#eee;padding:20px">
<h1>Virtual controller gamepad probe</h1><pre id="out">starting...</pre>
<script>
window.__events = [];
window.addEventListener('gamepadconnected', e => window.__events.push(
  {type: 'connected', id: e.gamepad.id, index: e.gamepad.index, mapping: e.gamepad.mapping}));
window.addEventListener('gamepaddisconnected', e => window.__events.push(
  {type: 'disconnected', id: e.gamepad.id, index: e.gamepad.index}));
function snapshot() {
  return Array.from(navigator.getGamepads()).filter(Boolean).map(g => ({
    id: g.id, index: g.index, connected: g.connected, mapping: g.mapping,
    axes: Array.from(g.axes, v => +v.toFixed(4)),
    buttons: Array.from(g.buttons, b => +b.value.toFixed(3)),
    pressed: Array.from(g.buttons, b => b.pressed),
  }));
}
async function send() {
  const payload = {t: performance.now(), pads: snapshot(), events: window.__events.slice()};
  const text = JSON.stringify(payload);
  document.getElementById('out').textContent = text;
  try {
    await fetch('/report', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: text});
  } catch (e) {}
}
setInterval(send, 30);
send();
</script></body></html>
"""

CHROMIUM_CANDIDATES = ("chromium-browser", "chromium", "google-chrome", "google-chrome-stable")


class _ReportState:
    def __init__(self):
        self.lock = threading.Lock()
        self.last = None  # (received_monotonic, payload)
        self.count = 0


def _make_handler(state: _ReportState):
    class Handler(http.server.BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *args):  # keep test output quiet
            pass

        def _reply(self, code: int, body: bytes, content_type="text/plain; charset=utf-8"):
            self.send_response(code)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if self.path in ("/", "/index.html"):
                self._reply(200, PAGE, "text/html; charset=utf-8")
            else:
                self._reply(404, b"not found")

        def do_POST(self):
            if self.path != "/report":
                self._reply(404, b"not found")
                return
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length)
            try:
                payload = json.loads(raw.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError):
                payload = None
            with state.lock:
                state.last = (time.monotonic(), payload)
                state.count += 1
            self._reply(200, b"ok")

    return Handler


def _is_standard_xbox_pad(pad) -> bool:
    pad_id = (pad.get("id") or "").lower()
    return (
        pad.get("mapping") == "standard"
        and pad.get("connected", False)
        and "x-box 360 pad" in pad_id
        and "standard gamepad" in pad_id
        and "045e" in pad_id
        and "028e" in pad_id
    )


def _find_pad(payload):
    for pad in payload.get("pads", []):
        if _is_standard_xbox_pad(pad):
            return pad
    return None


@unittest.skipIf(ecodes is None, "python-evdev is required for the browser integration test")
class BrowserGamepadIntegrationTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.chromium = None
        for candidate in CHROMIUM_CANDIDATES:
            path = shutil.which(candidate)
            if path:
                cls.chromium = path
                break
        if not cls.chromium:
            raise unittest.SkipTest("Chromium/Chrome is not installed")

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="vc-browser-")
        self.addCleanup(self._cleanup)
        self.state = _ReportState()
        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _make_handler(self.state))
        self.server.daemon_threads = True
        self.server_thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.server_thread.start()
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}/"

        self.config_path = os.path.join(self._tmp.name, "controller_config.json")
        make_test_config(
            self.config_path,
            browser={"kick_start_delay_ms": 300, "kick_ms": 60},
            mouse={"wheel_pulse_ms": 250, "decay": 6.0},
        )

        self.app = AppProcess(["--config", self.config_path, "--device", "vc test", "--no-notify"])
        mark = self.app.mark()
        self.pad_path = wait_for_pad_node(6.0)
        self.app.wait_for("Virtual Xbox 360 pad ready", 6.0, since=mark)

        mark = self.app.mark()
        self.kb = make_test_keyboard("VC Test Keyboard")
        self.mouse = make_test_mouse("VC Test Mouse")
        self.app.wait_for("[keyboard] using 'VC Test Keyboard'", 6.0, since=mark)
        self.app.wait_for("[mouse] using 'VC Test Mouse'", 6.0, since=mark)

        profile = os.path.join(self._tmp.name, "chromium-profile")
        headless = os.environ.get("VC_BROWSER_HEADLESS", "1") != "0"
        cmd = [
            self.chromium,
            "--user-data-dir=" + profile,
            "--no-first-run",
            "--no-default-browser-check",
            "--disable-background-networking",
            "--disable-sync",
            "--disable-extensions",
            "--mute-audio",
            "--window-size=1200,800",
            "--window-position=40,40",
        ]
        if headless:
            cmd += ["--headless=new", "--disable-gpu"]
        else:
            cmd += ["--ozone-platform=x11"]
        cmd.append(self.url)
        self.chrome = subprocess.Popen(
            cmd,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            stdin=subprocess.DEVNULL,
            start_new_session=True,
        )

    def _cleanup(self):
        if getattr(self, "chrome", None) is not None:
            self._stop_chromium()
        if getattr(self, "app", None) is not None:
            self.app.stop()
        for name in ("kb", "mouse"):
            ui = getattr(self, name, None)
            if ui is not None:
                try:
                    ui.close()
                except Exception:
                    pass
                setattr(self, name, None)
        if getattr(self, "server", None) is not None:
            self.server.shutdown()
            self.server.server_close()
        self._tmp.cleanup()

    def _stop_chromium(self):
        proc = self.chrome
        if proc is None:
            return
        if proc.poll() is None:
            try:
                os.killpg(os.getpgid(proc.pid), signal.SIGTERM)
            except (ProcessLookupError, PermissionError):
                pass
            try:
                proc.wait(timeout=4.0)
            except subprocess.TimeoutExpired:
                try:
                    os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
                except (ProcessLookupError, PermissionError):
                    pass
                try:
                    proc.wait(timeout=3.0)
                except subprocess.TimeoutExpired:
                    pass
        self.chrome = None

    # -- helpers -----------------------------------------------------------
    def wait_report(self, predicate, timeout=8.0, what="browser report"):
        deadline = time.monotonic() + timeout
        last = None
        while time.monotonic() < deadline:
            if self.chrome is not None and self.chrome.poll() is not None:
                raise AssertionError(f"Chromium exited early (code {self.chrome.returncode})")
            with self.state.lock:
                last = self.state.last
            if last is not None and isinstance(last[1], dict) and predicate(last[1]):
                return last[1]
            time.sleep(0.02)
        raise AssertionError(f"Timed out waiting for {what}; last report: {last}")

    def capture_on(self):
        mark = self.app.mark()
        tap_key(self.kb, ecodes.KEY_F8, hold=0.08)
        self.app.wait_for("[capture] ON", 4.0, since=mark)
        self.app.wait_for("[keyboard] grabbed 'VC Test Keyboard'", 4.0, since=mark)
        self.app.wait_for("[mouse] grabbed 'VC Test Mouse'", 4.0, since=mark)

    def capture_off(self):
        mark = self.app.mark()
        tap_key(self.kb, ecodes.KEY_F8, hold=0.08)
        self.app.wait_for("[capture] OFF", 4.0, since=mark)
        self.app.wait_for("[mouse] released 'VC Test Mouse'", 4.0, since=mark)

    # -- tests -------------------------------------------------------------
    def test_virtual_pad_is_standard_gamepad_in_chromium(self):
        # Page is up and reporting before we capture any input.  Give Chromium
        # a moment to enumerate the (still neutral) pad before the capture
        # kick fires -- exactly like a user opening xCloud and then pressing F8.
        self.wait_report(lambda p: isinstance(p.get("pads"), list), timeout=25.0, what="first page report")
        time.sleep(1.0)

        # Capture ON: the kick must make Chromium expose the pad.
        self.capture_on()
        payload = self.wait_report(
            lambda p: _find_pad(p) is not None and any(e.get("type") == "connected" for e in p.get("events", [])),
            timeout=8.0,
            what="standard-mapped Xbox 360 pad + gamepadconnected",
        )
        pad = _find_pad(payload)
        self.assertIsNotNone(pad)
        self.assertEqual(pad["mapping"], "standard")
        self.assertEqual(len(pad["axes"]), 4)
        self.assertEqual(len(pad["buttons"]), 17)
        self.assertIn("Microsoft X-Box 360 pad", pad["id"])
        self.assertIn("STANDARD GAMEPAD", pad["id"])
        self.assertIn("Vendor: 045e", pad["id"])
        self.assertIn("Product: 028e", pad["id"])
        connected = [e for e in payload["events"] if e.get("type") == "connected"]
        self.assertEqual(connected[-1]["mapping"], "standard")
        self.assertIn("X-Box 360 pad", connected[-1]["id"])

        # W -> left stick up = axes[1] negative
        key_down(self.kb, ecodes.KEY_W)
        self.wait_report(lambda p: (_find_pad(p) or {}).get("axes", [0, 0])[1] < -0.9, what="W -> axes[1] < -0.9")
        key_up(self.kb, ecodes.KEY_W)
        self.wait_report(lambda p: abs((_find_pad(p) or {}).get("axes", [0, 0])[1]) < 0.05, what="left stick Y released")

        # D -> left stick right = axes[0] positive
        key_down(self.kb, ecodes.KEY_D)
        self.wait_report(lambda p: (_find_pad(p) or {}).get("axes", [0, 0])[0] > 0.9, what="D -> axes[0] > 0.9")
        key_up(self.kb, ecodes.KEY_D)
        self.wait_report(lambda p: abs((_find_pad(p) or {}).get("axes", [0, 0])[0]) < 0.05, what="left stick X released")

        # Space -> A button (buttons[0])
        key_down(self.kb, ecodes.KEY_SPACE)
        self.wait_report(
            lambda p: (_find_pad(p) or {}).get("buttons", [0] * 17)[0] >= 0.9, what="Space -> A pressed"
        )
        key_up(self.kb, ecodes.KEY_SPACE)
        self.wait_report(lambda p: (_find_pad(p) or {}).get("buttons", [1] * 17)[0] < 0.05, what="A released")

        # Mouse motion -> right stick: axes[2] right, axes[3] down, then decay
        move_mouse(self.mouse, dx=80, dy=40)
        self.wait_report(
            lambda p: (_find_pad(p) or {}).get("axes", [0, 0, 0, 0])[2] > 0.1
            and (_find_pad(p) or {}).get("axes", [0, 0, 0, 0])[3] > 0.05,
            what="mouse motion -> right stick axes[2] > 0.1, axes[3] > 0.05",
        )
        self.wait_report(
            lambda p: abs((_find_pad(p) or {}).get("axes", [0, 0, 0, 0])[2]) < 0.05
            and abs((_find_pad(p) or {}).get("axes", [0, 0, 0, 0])[3]) < 0.05,
            timeout=4.0,
            what="right stick decayed back to centre",
        )

        # Mouse buttons -> triggers: LMB = RT (buttons[7]), RMB = LT (buttons[6])
        self.mouse.write(ecodes.EV_KEY, ecodes.BTN_LEFT, 1)
        self.mouse.syn()
        self.wait_report(lambda p: (_find_pad(p) or {}).get("buttons", [0] * 17)[7] >= 0.9, what="LMB -> RT")
        self.mouse.write(ecodes.EV_KEY, ecodes.BTN_LEFT, 0)
        self.mouse.syn()
        self.wait_report(lambda p: (_find_pad(p) or {}).get("buttons", [1] * 17)[7] < 0.05, what="RT released")
        self.mouse.write(ecodes.EV_KEY, ecodes.BTN_RIGHT, 1)
        self.mouse.syn()
        self.wait_report(lambda p: (_find_pad(p) or {}).get("buttons", [0] * 17)[6] >= 0.9, what="RMB -> LT")
        self.mouse.write(ecodes.EV_KEY, ecodes.BTN_RIGHT, 0)
        self.mouse.syn()
        self.wait_report(lambda p: (_find_pad(p) or {}).get("buttons", [1] * 17)[6] < 0.05, what="LT released")

        # Wheel up -> D-pad up = buttons[12]
        move_mouse(self.mouse, wheel=1)
        self.wait_report(lambda p: (_find_pad(p) or {}).get("buttons", [0] * 17)[12] >= 0.9, what="wheel up -> D-pad up")
        self.wait_report(lambda p: (_find_pad(p) or {}).get("buttons", [1] * 17)[12] < 0.05, timeout=2.5, what="D-pad up released")

        # Capture OFF: pad goes neutral but stays listed/connected in Chromium.
        self.capture_off()
        payload = self.wait_report(
            lambda p: _find_pad(p) is not None
            and all(abs(a) < 0.05 for a in _find_pad(p)["axes"])
            and all(b < 0.05 for b in _find_pad(p)["buttons"]),
            timeout=4.0,
            what="pad neutral after capture OFF (still listed)",
        )
        self.assertEqual(_find_pad(payload)["mapping"], "standard")

        # F9 quits: pad disappears and Chromium reports gamepaddisconnected.
        mark = self.app.mark()
        tap_key(self.kb, ecodes.KEY_F9, hold=0.08)
        rc = self.app.wait(6.0)
        self.assertEqual(rc, 0, self.app.output())
        self.app.wait_for("Virtual controller stopped.", 2.0, since=mark)
        wait_until(lambda: not virtual_pad_paths(), 3.0, "virtual pad removal")
        self.wait_report(
            lambda p: all(not _is_standard_xbox_pad(pad) for pad in p.get("pads", []))
            and any(e.get("type") == "disconnected" for e in p.get("events", [])),
            timeout=6.0,
            what="pad removed + gamepaddisconnected after quit",
        )


if __name__ == "__main__":
    unittest.main()
