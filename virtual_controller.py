#!/usr/bin/env python3
"""virtual_controller.py -- keyboard + mouse -> virtual Xbox 360 pad (Linux).

This is the completed Linux copy of ``main.py``.  ``main.py`` itself is left
untouched.  The original building blocks are kept (and completed):

* ``inputdevicefinder``    -- discovers keyboards/mice and refreshes metadata.json
* ``InputDeviceListener``  -- ``keyboard()`` / ``mouse()`` monitor loops
* ``xboxemulator``         -- drives the virtual Xbox 360 pad (vgamepad/uinput)
* ``tq`` / ``tw``          -- keyboard and mouse worker threads

What it does
------------
* Translates keyboard + mouse input into a virtual Xbox 360 pad
  (``Microsoft X-Box 360 pad``, vendor 045e, product 028e, uinput).  Chromium
  and Firefox expose it through the Gamepad API with ``mapping === "standard"``,
  which is what Xbox Cloud Gaming (xbox.com/play) requires.
* Bindings live in ``controller_config.json`` (generated with defaults on
  first run) and can be edited by hand or with ``remap.py``.
* Starts with capture OFF: your keyboard and mouse behave normally.  Press the
  capture hotkey (default F8) to grab all keyboards and mice exclusively and
  feed them to the virtual pad.  While capture is ON the pad is neutral unless
  you press something, and the capturing program is the only receiver of your
  input.  Press the hotkey again to release, or the quit hotkey (default F9)
  to stop the program.  Both hotkeys also work while capture is OFF.
* ``EVIOCGRAB`` is released and the pad is reset/removed on exit or signals.

Run ``python virtual_controller.py --help`` for the default mapping and
options, and ``python remap.py list`` / ``python remap.py --help`` to inspect
and change bindings.
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import select
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass, replace

lazy import evdev
lazy import threading

from vc_core import (
    CONFIG_FILENAME,
    ConfigError,
    ControllerState,
    NEUTRAL_PAD,
    PadState,
    load_or_create_config,
)
from vc_keys import (
    CODE_TO_TOKEN,
    MOUSE_BUTTON_TOKENS,
    TokenError,
    classify_device,
    is_virtual_pad,
    resolve_token,
    token_display,
)

PROGRAM_NAME = "Virtual Controller"
VERSION = "1.0.0"

# Paths are anchored next to this script so the program works from any cwd.
datapath = os.path.dirname(os.path.abspath(__file__))
metadata_path = os.path.join(datapath, "metadata.json")
CONFIG_PATH = os.path.join(datapath, CONFIG_FILENAME)

try:
    with open(metadata_path, "r", encoding="utf-8") as file:
        OS = json.load(file).get("os")
except (OSError, json.JSONDecodeError, AttributeError):
    OS = None
if not OS:
    OS = platform.system()
    try:
        with open(metadata_path, "w", encoding="utf-8") as file:
            json.dump({"os": OS}, file, indent=4)
    except OSError:
        pass


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------


def _atomic_write_json(path, data) -> None:
    """Write ``data`` as JSON to ``path`` atomically (write + rename)."""
    directory = os.path.dirname(os.path.abspath(path)) or "."
    fd, tmp_path = tempfile.mkstemp(prefix=".tmp-", suffix=".json", dir=directory)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(data, handle, indent=4)
            handle.write("\n")
        os.replace(tmp_path, path)
        tmp_path = None
    finally:
        if tmp_path is not None:
            try:
                os.unlink(tmp_path)
            except OSError:
                pass


# ---------------------------------------------------------------------------
# Device discovery (completed version of main.py's inputdevicefinder)
# ---------------------------------------------------------------------------


def inputdevicefinder(os_name: str):
    """Scan input devices, refresh ``metadata.json`` and return what was found.

    Devices are recognised by their capabilities, never by stale event numbers
    from ``metadata.json`` and not by a name having to contain "keyboard" or
    "mouse" (wireless receivers often hide that).  The first keyboard and the
    first mouse are also written to the legacy ``keyboard_path`` /
    ``mouse_name`` ... fields of ``metadata.json`` for continuity.

    Returns ``{"keyboards": [(path, name), ...], "mice": [(path, name), ...]}``.
    """
    found = {"keyboards": [], "mice": []}
    lower = os_name.lower()
    if lower != "linux":
        if lower == "windows":
            pass
        else:
            print("OS not supported yet!")
            sys.exit(1)
        return found

    try:
        with open(metadata_path, "r", encoding="utf-8") as file:
            current_data = json.load(file)
        if not isinstance(current_data, dict):
            current_data = {}
    except (OSError, json.JSONDecodeError):
        current_data = {}
    current_data.setdefault("os", "Linux")

    try:
        paths = sorted(evdev.list_devices())
    except OSError as exc:
        print(f"Could not list input devices: {exc}")
        paths = []

    for path in paths:
        try:
            device = evdev.InputDevice(path, readonly=True)
        except OSError:
            continue
        try:
            kind = classify_device(device)
            name = device.name or ""
        except OSError:
            continue
        finally:
            device.close()
        if kind == "keyboard":
            found["keyboards"].append((path, name))
            print(f"Keyboard found! ({name}):- {path}")
        elif kind == "mouse":
            found["mice"].append((path, name))
            print(f"Mouse found! ({name}):- {path}")

    if found["keyboards"]:
        current_data["keyboard_path"], current_data["keyboard_name"] = found["keyboards"][0]
    else:
        print("No keyboard found!")
    if found["mice"]:
        current_data["mouse_path"], current_data["mouse_name"] = found["mice"][0]
    else:
        print("No mouse found!")

    current_data["devices"] = {
        "keyboards": [{"path": path, "name": name} for path, name in found["keyboards"]],
        "mice": [{"path": path, "name": name} for path, name in found["mice"]],
    }
    try:
        _atomic_write_json(metadata_path, current_data)
    except OSError as exc:
        print(f"Warning: could not update {metadata_path}: {exc}", file=sys.stderr)
    return found


# ---------------------------------------------------------------------------
# Shared runtime state
# ---------------------------------------------------------------------------


class VirtualControllerApp:
    """State shared by the monitor threads, the pad loop and the main thread."""

    def __init__(self, config: dict, device_filters=None, notifications: bool = True, quiet: bool = False):
        self.config = config
        self.state = ControllerState(config)
        self.device_filters = [f.lower() for f in (device_filters or []) if f]
        self.notifications = bool(notifications)
        self.quiet = bool(quiet)
        self.stop_event = threading.Event()
        self._lock = threading.Lock()
        self._capture = False
        self._kick_until = 0.0
        self.exit_code = 0
        self.gamepad = None

    # -- logging / notifications ------------------------------------------
    def log(self, message: str) -> None:
        if not self.quiet:
            print(message, flush=True)

    def _notify(self, message: str) -> None:
        if not self.notifications:
            return
        notify_send = shutil.which("notify-send")
        if not notify_send:
            return
        try:
            subprocess.Popen(
                [notify_send, "-a", PROGRAM_NAME, "-t", "1200", PROGRAM_NAME, message],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        except OSError:
            pass

    # -- device filtering --------------------------------------------------
    def device_allowed(self, name: str) -> bool:
        if not self.device_filters:
            return True
        lower = (name or "").lower()
        return any(part in lower for part in self.device_filters)

    # -- capture / kick / quit --------------------------------------------
    @property
    def capture(self) -> bool:
        with self._lock:
            return self._capture

    def set_capture(self, on: bool) -> None:
        on = bool(on)
        with self._lock:
            if on == self._capture:
                return
            self._capture = on
            toggle = self.config["hotkeys"]["toggle_capture"]
            quit_key = self.config["hotkeys"]["quit"]
        # Drop any held keys/pulses/mouse motion from the previous mode so
        # nothing can stay stuck across a capture change.
        self.state.reset_inputs()
        if on:
            # Chromium only exposes a pad after seeing an axis move > 0.5 or a
            # button press ("user gesture"); kick the right stick briefly.
            self.request_kick("capture")
        if on:
            self.log(
                f"[capture] ON - keyboard/mouse captured; press {token_display(toggle)} to release, "
                f"{token_display(quit_key)} to quit"
            )
        else:
            self.log("[capture] OFF - keyboard/mouse released")
        self._notify("Capture ON - input is going to the virtual pad" if on else "Capture OFF")

    def kick_active(self, now: float | None = None) -> bool:
        if now is None:
            now = time.monotonic()
        with self._lock:
            return now < self._kick_until

    def request_kick(self, source: str = "capture") -> None:
        """Schedule a brief >0.5 right-stick pulse so Chromium lists the pad."""
        browser = self.config["browser"]
        if source == "capture" and not browser["kick_on_capture"]:
            return
        if source == "start" and not browser["kick_on_start"]:
            return
        # source == "discovery" is controlled by browser.kick_interval_ms.
        duration = browser["kick_ms"] / 1000.0
        with self._lock:
            now = time.monotonic()
            self._kick_until = max(self._kick_until, now + duration)

    def request_quit(self) -> None:
        self.stop_event.set()

    def fail(self, message: str) -> None:
        print(f"Error: {message}", file=sys.stderr, flush=True)
        self.exit_code = 1
        self.stop_event.set()


# ---------------------------------------------------------------------------
# Input device monitor threads (completed InputDeviceListener from main.py)
# ---------------------------------------------------------------------------


@dataclass
class _OpenDevice:
    kind: str
    path: str
    dev: object
    name: str
    grabbed: bool = False
    grab_warned: bool = False


class InputDeviceListener:
    """Monitors keyboards (``keyboard``) and mice (``mouse``) in worker threads.

    Each loop owns its own set of evdev devices, rescans periodically so
    hot-plugged devices are picked up, grabs them with ``EVIOCGRAB`` while
    capture is ON (and releases them when it is OFF or on shutdown), and feeds
    events into ``app.state``.  ``metadata.json`` is refreshed whenever the
    set of devices changes.
    """

    RESCAN_INTERVAL = 1.0
    SELECT_TIMEOUT = 0.03

    def __init__(self, app=None):
        self.filename = metadata_path
        self.app = app
        self._meta_lock = threading.Lock()

    # -- public thread entry points (keep main.py's method names) ----------
    def mouse(self):
        self._monitor("mouse")

    def keyboard(self):
        self._monitor("keyboard")

    # -- monitor loop ------------------------------------------------------
    def _monitor(self, kind: str) -> None:
        app = self.app
        opened: dict[str, _OpenDevice] = {}
        next_scan = 0.0
        try:
            while not app.stop_event.is_set():
                now = time.monotonic()
                if now >= next_scan:
                    try:
                        self._scan(kind, opened)
                    except Exception as exc:  # keep monitoring even if a scan hiccups
                        app.log(f"[{kind}] scan failed: {exc}")
                    next_scan = now + self.RESCAN_INTERVAL

                self._sync_grabs(kind, opened)

                if not opened:
                    app.stop_event.wait(self.SELECT_TIMEOUT)
                    continue

                fd_to_entry = {entry.dev.fd: entry for entry in opened.values()}
                try:
                    readable, _, _ = select.select(list(fd_to_entry), [], [], self.SELECT_TIMEOUT)
                except (OSError, ValueError):
                    readable = []

                for fd in readable:
                    entry = fd_to_entry.get(fd)
                    if entry is None or opened.get(entry.path) is not entry:
                        continue
                    if not self._drain(kind, entry):
                        self._drop(opened, entry.path, reason="device error")
                        if not app.device_filters:
                            self._write_metadata(kind, opened)
        finally:
            for path in list(opened):
                self._drop(opened, path, reason="shutdown")

    def _scan(self, kind: str, opened: dict) -> bool:
        app = self.app
        try:
            paths = set(evdev.list_devices())
        except OSError:
            paths = set()
        changed = False

        # Drop devices whose event node vanished.
        for path in [p for p in opened if p not in paths]:
            self._drop(opened, path, reason="unplugged")
            changed = True

        for path in sorted(paths):
            if path in opened:
                continue
            try:
                dev = evdev.InputDevice(path, readonly=True)
            except OSError:
                continue
            try:
                if is_virtual_pad(dev):
                    dev.close()
                    continue
                if not app.device_allowed(dev.name):
                    dev.close()
                    continue
                dev_kind = classify_device(dev)
            except OSError:
                dev.close()
                continue
            if dev_kind != kind:
                dev.close()
                continue
            try:
                os.set_blocking(dev.fd, False)
            except OSError:
                pass
            opened[path] = _OpenDevice(kind=kind, path=path, dev=dev, name=dev.name or "")
            changed = True
            app.log(f"[{kind}] using {dev.name!r} ({path})")

        if changed and not app.device_filters:
            self._write_metadata(kind, opened)
        return changed

    def _drop(self, opened: dict, path: str, reason: str = "", log: bool = True) -> None:
        entry = opened.pop(path, None)
        if entry is None:
            return
        if log:
            self.app.log(f"[{entry.kind}] dropped {entry.name!r} ({path}): {reason}")
        try:
            if entry.grabbed:
                entry.dev.ungrab()
        except OSError:
            pass
        finally:
            entry.grabbed = False
        try:
            entry.dev.close()
        except OSError:
            pass

    def _sync_grabs(self, kind: str, opened: dict) -> None:
        app = self.app
        capture = app.capture
        for entry in opened.values():
            if capture and not entry.grabbed:
                try:
                    entry.dev.grab()
                except OSError as exc:
                    if not entry.grab_warned:
                        entry.grab_warned = True
                        app.log(
                            f"[{kind}] could not grab {entry.name!r} ({entry.path}): {exc} "
                            "- another program may already be capturing it"
                        )
                    continue
                entry.grabbed = True
                entry.grab_warned = False
                app.log(f"[{kind}] grabbed {entry.name!r} ({entry.path})")
            elif not capture and entry.grabbed:
                try:
                    entry.dev.ungrab()
                except OSError:
                    pass
                entry.grabbed = False
                entry.grab_warned = False
                app.log(f"[{kind}] released {entry.name!r} ({entry.path})")

    def _drain(self, kind: str, entry: _OpenDevice) -> bool:
        """Read and dispatch all pending events; False if the device died."""
        dev = entry.dev
        while True:
            try:
                event = dev.read_one()
            except BlockingIOError:
                return True
            except OSError as exc:
                self.app.log(f"[{kind}] lost {entry.name!r} ({entry.path}): {exc}")
                return False
            if event is None:
                return True
            try:
                self._handle_event(kind, entry, event)
            except Exception as exc:  # never let one bad event kill the monitor
                self.app.log(f"[{kind}] event error: {exc}")

    def _handle_event(self, kind: str, entry: _OpenDevice, event) -> None:
        app = self.app
        ecodes = evdev.ecodes

        if event.type == ecodes.EV_KEY:
            token = CODE_TO_TOKEN.get(event.code)
            if token is None:
                return
            if event.value == 2:
                return  # kernel autorepeat: ignore, only real press/release edges
            if kind == "keyboard":
                if not token.startswith("KEY_"):
                    return
            elif token not in MOUSE_BUTTON_TOKENS:
                return
            down = event.value != 0

            if token in app.state.hotkey_tokens:
                result = app.state.handle_key(token, down)
                if result == "toggle_capture":
                    app.set_capture(not app.capture)
                elif result == "quit":
                    app.request_quit()
                return

            if not app.capture:
                return
            app.state.handle_key(token, down)
            return

        if kind == "mouse" and event.type == ecodes.EV_REL:
            if not app.capture:
                return
            if event.code == ecodes.REL_X:
                app.state.handle_motion(event.value, 0)
            elif event.code == ecodes.REL_Y:
                app.state.handle_motion(0, event.value)
            elif event.code == ecodes.REL_WHEEL and event.value != 0:
                pulse = app.config["mouse"]["wheel_pulse_ms"] / 1000.0
                app.state.handle_wheel("up" if event.value > 0 else "down", pulse)

    def _write_metadata(self, kind: str, opened: dict) -> None:
        """Refresh the per-kind device list in metadata.json."""
        entries = [
            {"path": entry.path, "name": entry.name}
            for entry in sorted(opened.values(), key=lambda item: item.path)
        ]
        list_key = "keyboards" if kind == "keyboard" else "mice"
        path_key = "keyboard_path" if kind == "keyboard" else "mouse_path"
        name_key = "keyboard_name" if kind == "keyboard" else "mouse_name"
        with self._meta_lock:
            try:
                with open(self.filename, "r", encoding="utf-8") as handle:
                    data = json.load(handle)
                if not isinstance(data, dict):
                    data = {}
            except (OSError, json.JSONDecodeError):
                data = {}
            data.setdefault("os", "Linux")
            data[list_key] = entries
            if entries:
                data[path_key] = entries[0]["path"]
                data[name_key] = entries[0]["name"]
            devices = data.get("devices")
            if not isinstance(devices, dict):
                devices = {}
            devices[list_key] = entries
            data["devices"] = devices
            try:
                _atomic_write_json(self.filename, data)
            except OSError:
                pass


# ---------------------------------------------------------------------------
# Virtual Xbox 360 pad loop (completed xboxemulator from main.py)
# ---------------------------------------------------------------------------

XUSB_BUTTON_MAP = {
    "a": "XUSB_GAMEPAD_A",
    "b": "XUSB_GAMEPAD_B",
    "x": "XUSB_GAMEPAD_X",
    "y": "XUSB_GAMEPAD_Y",
    "lb": "XUSB_GAMEPAD_LEFT_SHOULDER",
    "rb": "XUSB_GAMEPAD_RIGHT_SHOULDER",
    "back": "XUSB_GAMEPAD_BACK",
    "start": "XUSB_GAMEPAD_START",
    "guide": "XUSB_GAMEPAD_GUIDE",
    "l3": "XUSB_GAMEPAD_LEFT_THUMB",
    "r3": "XUSB_GAMEPAD_RIGHT_THUMB",
    "dpad_up": "XUSB_GAMEPAD_DPAD_UP",
    "dpad_down": "XUSB_GAMEPAD_DPAD_DOWN",
    "dpad_left": "XUSB_GAMEPAD_DPAD_LEFT",
    "dpad_right": "XUSB_GAMEPAD_DPAD_RIGHT",
}


def send_pad_state(gamepad, xusb, state: PadState) -> None:
    """Push one ``PadState`` snapshot to a vgamepad VX360Gamepad and emit it."""
    for action, attr in XUSB_BUTTON_MAP.items():
        button = getattr(xusb, attr)
        if action in state.buttons:
            gamepad.press_button(button)
        else:
            gamepad.release_button(button)
    gamepad.left_joystick_float(state.lx, state.ly)
    gamepad.right_joystick_float(state.rx, state.ry)
    gamepad.left_trigger_float(state.lt)
    gamepad.right_trigger_float(state.rt)
    gamepad.update()


def xboxemulator(app: VirtualControllerApp):
    """Pad loop: creates the virtual pad and pushes state changes at 125 Hz."""
    try:
        import vgamepad
    except Exception as exc:  # pragma: no cover - dependency is installed in .venv
        app.fail(f"vgamepad is not available: {exc}")
        return

    try:
        gamepad = vgamepad.VX360Gamepad()
    except Exception as exc:
        app.fail(
            f"could not create the virtual Xbox 360 pad ({exc}). "
            "Make sure /dev/uinput exists and is writable by your user (e.g. udev rule or ACL), "
            "and that the uinput kernel module is loaded."
        )
        return

    xusb = vgamepad.api.XUSB_BUTTON
    app.gamepad = gamepad
    app.log("Virtual Xbox 360 pad ready: Microsoft X-Box 360 pad (uinput, vendor 045e product 028e).")

    browser = app.config["browser"]
    strength = browser["kick_strength"]
    period = 1.0 / 125.0
    last_sent = None
    last_tick = time.monotonic()
    start_kick_at = last_tick + browser["kick_start_delay_ms"] / 1000.0
    start_kick_sent = False
    kick_interval = browser["kick_interval_ms"] / 1000.0
    next_idle_kick = start_kick_at + kick_interval

    try:
        while not app.stop_event.is_set():
            now = time.monotonic()
            if not start_kick_sent and now >= start_kick_at:
                # Delayed a little so a browser that is already running has
                # seen the pad at rest (axis unmasked) before the pulse.
                start_kick_sent = True
                if not app.capture:
                    app.request_kick("start")

            # Firefox (and Chromium) only list a Linux gamepad after receiving
            # an input event while/after the browser page starts -- an idle
            # pad already running when the browser opens stays invisible.
            # While capture is OFF, repeat the discovery kick periodically so
            # a newly opened browser/xCloud tab finds the pad automatically.
            if not app.capture and kick_interval > 0.0 and now >= next_idle_kick:
                app.request_kick("discovery")
                next_idle_kick = now + kick_interval

            app.state.tick(now - last_tick)
            last_tick = now

            frame = app.state.pad_state() if app.capture else NEUTRAL_PAD
            if app.kick_active(now) and frame.rx < strength:
                # Brief right-stick twitch (> 0.5) so Chromium's gamepad
                # provider counts it as a user gesture and lists the pad.
                frame = replace(frame, rx=strength)

            if frame != last_sent:
                send_pad_state(gamepad, xusb, frame)
                last_sent = frame

            app.stop_event.wait(period)
    except Exception as exc:
        app.fail(f"virtual pad loop failed: {exc}")
    finally:
        try:
            gamepad.reset()
            send_pad_state(gamepad, xusb, NEUTRAL_PAD)
        except Exception:
            pass
        app.gamepad = None
        # vgamepad's __del__ can raise at interpreter shutdown; release now.
        try:
            gamepad._release_devices()
        except Exception:
            pass


# ---------------------------------------------------------------------------
# Command line entry point
# ---------------------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="virtual_controller.py",
        description="Keyboard + mouse -> virtual Xbox 360 gamepad for Linux "
        "(works with Xbox Cloud Gaming in the browser).",
        epilog=(
            "Default hotkeys:\n"
            "  F8  toggle capture (grab/release keyboard + mouse exclusively)\n"
            "  F9  quit (releases grabs, resets/removes the virtual pad)\n"
            "  Both hotkeys also work while capture is OFF. Capture starts OFF.\n"
            "\n"
            "Default bindings (remap with remap.py or by editing controller_config.json):\n"
            "  Left stick   W A S D                    Right stick  mouse movement\n"
            "  A/B/X/Y      Space, Left Shift, E, Q    LB/RB        R, F\n"
            "  LT/RT        Right mouse, Left mouse    L3/R3        V, C or middle mouse\n"
            "  Back/Start   Tab, Esc or Enter          Guide        G\n"
            "  D-pad        Arrow keys; mouse wheel up/down = D-pad up/down\n"
            "\n"
            "  python remap.py list                 show the current mapping\n"
            "  python remap.py set a j enter        bind A to J or Enter\n"
            "  python remap.py keys mouse           list accepted input names\n"
            "Restart virtual_controller.py after changing bindings.\n"
            "\n"
            "Examples:\n"
            "  python virtual_controller.py\n"
            "  python virtual_controller.py --config /path/to/controller_config.json\n"
            "  python virtual_controller.py --list-devices\n"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--config", default=CONFIG_PATH, metavar="PATH", help="configuration file (default: %(default)s)")
    parser.add_argument(
        "--device",
        action="append",
        default=None,
        metavar="SUBSTR",
        help="only use devices whose name contains SUBSTR (case-insensitive; repeatable)",
    )
    parser.add_argument("--list-devices", action="store_true", help="list detected keyboards/mice and exit")
    parser.add_argument("--print-config", action="store_true", help="print the effective configuration and exit")
    parser.add_argument("--no-notify", action="store_true", help="do not send desktop notifications on capture changes")
    parser.add_argument("--version", action="version", version=f"%(prog)s {VERSION}")
    return parser


def _install_signal_handlers(app: VirtualControllerApp) -> None:
    def handler(signum, frame):
        app.request_quit()

    for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
        try:
            signal.signal(sig, handler)
        except (ValueError, OSError):
            pass


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)

    if args.list_devices:
        inputdevicefinder("linux")
        return 0

    try:
        config, created = load_or_create_config(args.config, resolve_token)
    except ConfigError as exc:
        print(f"Configuration error: {exc}", file=sys.stderr)
        return 2
    except OSError as exc:
        print(f"Configuration error: cannot write {args.config}: {exc}", file=sys.stderr)
        return 2

    if created:
        print(f"Created default configuration: {args.config}")
    if args.print_config:
        print(json.dumps(config, indent=4))
        return 0

    if platform.system().lower() != "linux":
        print(
            f"This virtual controller only supports Linux (detected OS: {platform.system()}).",
            file=sys.stderr,
        )
        return 1

    app = VirtualControllerApp(
        config,
        device_filters=args.device,
        notifications=config["notifications"] and not args.no_notify,
    )
    _install_signal_handlers(app)

    toggle_key = token_display(config["hotkeys"]["toggle_capture"])
    quit_key = token_display(config["hotkeys"]["quit"])
    print(f"Virtual Controller {VERSION} - keyboard + mouse -> virtual Xbox 360 pad")
    print(f"Config: {args.config}")
    inputdevicefinder("linux")
    print(f"Capture is OFF. Press {toggle_key} to toggle capture, {quit_key} to quit.")

    listener = InputDeviceListener(app)
    tq = threading.Thread(target=listener.keyboard, name="keyboard-listener", daemon=True)
    tw = threading.Thread(target=listener.mouse, name="mouse-listener", daemon=True)
    tp = threading.Thread(target=xboxemulator, args=(app,), name="pad-emulator", daemon=True)

    tq.start()
    tw.start()
    tp.start()

    try:
        while not app.stop_event.wait(0.2):
            pass
    except KeyboardInterrupt:
        app.request_quit()
    finally:
        app.request_quit()
        for thread in (tq, tw, tp):
            thread.join(timeout=3.0)
            if thread.is_alive():
                print(f"Warning: {thread.name} did not stop within 3 seconds.", file=sys.stderr)

    print("Virtual controller stopped.")
    return app.exit_code


if __name__ == "__main__":
    sys.exit(main())
