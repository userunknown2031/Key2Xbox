import platform
import json
import os
import sys
import time
import math
import copy
import queue
import threading
import subprocess
import tkinter as tk
import tkinter.font as tkfont
from tkinter import ttk, simpledialog
lazy import evdev
lazy import ctypes
lazy import vgamepad as vg
lazy from pynput import keyboard as pkb, mouse as pmouse


DEFAULT_PROFILE = {
    "toggle_key": "F8",
    "quit_key": "F9",
    "walk_key": "ALT_L",
    "buttons": {
        "SPACE":   "XUSB_GAMEPAD_A",
        "E":       "XUSB_GAMEPAD_B",
        "R":       "XUSB_GAMEPAD_X",
        "Q":       "XUSB_GAMEPAD_Y",
        "SHIFT_L": "XUSB_GAMEPAD_LEFT_SHOULDER",
        "TAB":     "XUSB_GAMEPAD_RIGHT_SHOULDER",
        "ENTER":   "XUSB_GAMEPAD_START",
        "M":       "XUSB_GAMEPAD_BACK",
        "HOME":    "XUSB_GAMEPAD_GUIDE",
        "C":       "XUSB_GAMEPAD_LEFT_THUMB",
        "V":       "XUSB_GAMEPAD_RIGHT_THUMB",
        "UP":      "XUSB_GAMEPAD_DPAD_UP",
        "DOWN":    "XUSB_GAMEPAD_DPAD_DOWN",
        "LEFT":    "XUSB_GAMEPAD_DPAD_LEFT",
        "RIGHT":   "XUSB_GAMEPAD_DPAD_RIGHT",
    },
    "triggers": {
        "MOUSE_RIGHT": "LT",
        "MOUSE_LEFT":  "RT",
    },
    "left_stick": {
        "up":    "W",
        "down":  "S",
        "left":  "A",
        "right": "D",
    },
    "right_stick": {
        "sensitivity": 0.05,
        "sens_x": 1.0,
        "sens_y": 1.0,
        "deadzone": 0.12,
        "curve": 1.15,
        "smoothing": 0.35,
        "auto_center_delay": 0.04,
        "invert_x": False,
        "invert_y": False,
    },
    "settings": {
        "diagonal_norm": True,
        "walk_speed": 0.45,
        "lock_devices": True,
        "alerts": True,
    },
}

LINUX_ALIASES = {
    "KEY_LEFTSHIFT":  "SHIFT_L",
    "KEY_RIGHTSHIFT": "SHIFT_R",
    "KEY_LEFTCTRL":   "CTRL_L",
    "KEY_RIGHTCTRL":  "CTRL_R",
    "KEY_LEFTALT":    "ALT_L",
    "KEY_RIGHTALT":   "ALT_R",
    "KEY_CAPSLOCK":   "CAPS_LOCK",
    "KEY_PAGEUP":     "PAGE_UP",
    "KEY_PAGEDOWN":   "PAGE_DOWN",
    "BTN_LEFT":       "MOUSE_LEFT",
    "BTN_RIGHT":      "MOUSE_RIGHT",
    "BTN_MIDDLE":     "MOUSE_MIDDLE",
    "BTN_SIDE":       "MOUSE_SIDE",
    "BTN_EXTRA":      "MOUSE_EXTRA",
}

WIN_VK_MAP = {
    0x08: "BACKSPACE",
    0x09: "TAB",
    0x0D: "ENTER",
    0x10: "SHIFT_L",
    0x11: "CTRL_L",
    0x12: "ALT_L",
    0x14: "CAPS_LOCK",
    0x1B: "ESC",
    0x20: "SPACE",
    0x21: "PAGE_UP",
    0x22: "PAGE_DOWN",
    0x23: "END",
    0x24: "HOME",
    0x25: "LEFT",
    0x26: "UP",
    0x27: "RIGHT",
    0x28: "DOWN",
    0x2D: "INSERT",
    0x2E: "DELETE",
    0xA0: "SHIFT_L",
    0xA1: "SHIFT_R",
    0xA2: "CTRL_L",
    0xA3: "CTRL_R",
    0xA4: "ALT_L",
    0xA5: "ALT_R",
    0xBA: "SEMICOLON",
    0xBB: "EQUAL",
    0xBC: "COMMA",
    0xBD: "MINUS",
    0xBE: "DOT",
    0xBF: "SLASH",
    0xC0: "GRAVE",
    0xDB: "LEFTBRACE",
    0xDC: "BACKSLASH",
    0xDD: "RIGHTBRACE",
    0xDE: "APOSTROPHE",
}

SHORT_LABELS = {
    "MOUSE_LEFT":   "LMB",
    "MOUSE_RIGHT":  "RMB",
    "MOUSE_MIDDLE": "MMB",
    "MOUSE_SIDE":   "M4",
    "MOUSE_EXTRA":  "M5",
    "SHIFT_L":      "L-SHFT",
    "SHIFT_R":      "R-SHFT",
    "CTRL_L":       "L-CTRL",
    "CTRL_R":       "R-CTRL",
    "ALT_L":        "L-ALT",
    "ALT_R":        "R-ALT",
    "SPACE":        "SPC",
    "ENTER":        "ENT",
    "BACKSPACE":    "BKSP",
    "CAPS_LOCK":    "CAPS",
    "PAGE_UP":      "PGUP",
    "PAGE_DOWN":    "PGDN",
    "ESCAPE":       "ESC",
}

CONTROL_DISPLAY_NAMES = [
    ("trigger", "LT", "Left Trigger (LT)"),
    ("trigger", "RT", "Right Trigger (RT)"),
    ("button", "XUSB_GAMEPAD_LEFT_SHOULDER", "Left Bumper (LB)"),
    ("button", "XUSB_GAMEPAD_RIGHT_SHOULDER", "Right Bumper (RB)"),
    ("button", "XUSB_GAMEPAD_A", "A Button"),
    ("button", "XUSB_GAMEPAD_B", "B Button"),
    ("button", "XUSB_GAMEPAD_X", "X Button"),
    ("button", "XUSB_GAMEPAD_Y", "Y Button"),
    ("button", "XUSB_GAMEPAD_BACK", "Back / View"),
    ("button", "XUSB_GAMEPAD_GUIDE", "Xbox Guide"),
    ("button", "XUSB_GAMEPAD_START", "Start / Menu"),
    ("button", "XUSB_GAMEPAD_LEFT_THUMB", "Left Stick Click (L3)"),
    ("button", "XUSB_GAMEPAD_RIGHT_THUMB", "Right Stick Click (R3)"),
    ("button", "XUSB_GAMEPAD_DPAD_UP", "D-Pad Up"),
    ("button", "XUSB_GAMEPAD_DPAD_DOWN", "D-Pad Down"),
    ("button", "XUSB_GAMEPAD_DPAD_LEFT", "D-Pad Left"),
    ("button", "XUSB_GAMEPAD_DPAD_RIGHT", "D-Pad Right"),
    ("left_stick", "up", "Left Stick Up"),
    ("left_stick", "down", "Left Stick Down"),
    ("left_stick", "left", "Left Stick Left"),
    ("left_stick", "right", "Left Stick Right"),
]


def clean_linux_key(code: str) -> str:
    code = str(code).upper()
    if code in LINUX_ALIASES:
        return LINUX_ALIASES[code]
    return code.removeprefix("KEY_")


def clean_windows_vk(vk: int) -> str | None:
    if vk in WIN_VK_MAP:
        return WIN_VK_MAP[vk]
    if 0x41 <= vk <= 0x5A or 0x30 <= vk <= 0x39:
        return chr(vk)
    if 0x70 <= vk <= 0x7B:
        return f"F{vk - 0x6F}"
    if 0x60 <= vk <= 0x69:
        return f"KP{vk - 0x60}"
    return None


def short_key(code: str | None) -> str:
    if not code:
        return "---"
    return SHORT_LABELS.get(code, code[:7])


def normalize_profile(raw: dict) -> dict:
    prof = copy.deepcopy(DEFAULT_PROFILE)
    if not isinstance(raw, dict):
        return prof

    for k in ("toggle_key", "quit_key", "walk_key"):
        if k in raw:
            prof[k] = clean_linux_key(raw[k]) if raw[k] else ""

    if isinstance(raw.get("buttons"), dict):
        prof["buttons"] = {clean_linux_key(k): v for k, v in raw["buttons"].items() if k}
    if isinstance(raw.get("triggers"), dict):
        prof["triggers"] = {clean_linux_key(k): v for k, v in raw["triggers"].items() if k}
    if isinstance(raw.get("left_stick"), dict):
        for d in ("up", "down", "left", "right"):
            if d in raw["left_stick"]:
                val = raw["left_stick"][d]
                prof["left_stick"][d] = clean_linux_key(val) if val else ""
    if isinstance(raw.get("right_stick"), dict):
        for k, v in raw["right_stick"].items():
            if k in prof["right_stick"]:
                prof["right_stick"][k] = v
    if isinstance(raw.get("settings"), dict):
        for k, v in raw["settings"].items():
            if k in prof["settings"]:
                prof["settings"][k] = v

    return prof


def setup_windows_dpi():
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


def center_windows_cursor():
    class POINT(ctypes.Structure):
        _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]

    w = ctypes.windll.user32.GetSystemMetrics(0)
    h = ctypes.windll.user32.GetSystemMetrics(1)
    ctypes.windll.user32.SetCursorPos(w // 2, h // 2)

    pt = POINT()
    ctypes.windll.user32.GetCursorPos(ctypes.byref(pt))
    return pt.x, pt.y


datapath = '.'
metadata_path = os.path.join(datapath, "metadata1.json")
config_path = os.path.join(datapath, "config.json")

OS = platform.system()
if os.path.exists(metadata_path):
    with open(metadata_path, "r") as file:
        meta = json.load(file)
    if meta.get('os') != OS:
        meta['os'] = OS
        with open(metadata_path, "w") as file:
            json.dump(meta, file, indent=4)
else:
    with open(metadata_path, "w") as file:
        json.dump({'os': OS}, file, indent=4)


def write_config(data: dict):
    """Write to a temp file first, so a crash can't leave config.json half written."""
    path = os.path.realpath(config_path)
    tmp = f"{path}.tmp"
    with open(tmp, "w") as file:
        json.dump(data, file, indent=4)
        file.flush()
        os.fsync(file.fileno())
    if os.path.exists(path):
        # Keep the old owner and mode (matters when running under sudo).
        info = os.stat(path)
        os.chmod(tmp, info.st_mode)
        if hasattr(os, "chown"):
            try:
                os.chown(tmp, info.st_uid, info.st_gid)
            except OSError:
                pass
    os.replace(tmp, path)


def load_store() -> dict:
    data = {}
    if os.path.exists(config_path):
        try:
            with open(config_path, "r") as file:
                data = json.load(file)
            if not isinstance(data, dict):
                raise ValueError("top level is not a JSON object")
        except ValueError as err:
            backup = f"{config_path}.broken-{time.strftime('%Y%m%d-%H%M%S')}"
            os.replace(config_path, backup)
            print(f"Could not read {config_path} ({err}). Saved it as {backup}; using defaults.")
            data = {}

    if "profiles" in data and isinstance(data["profiles"], dict) and data["profiles"]:
        profiles = {name: normalize_profile(p) for name, p in data["profiles"].items()}
        active = data.get("active_profile", next(iter(profiles)))
        if active not in profiles:
            active = next(iter(profiles))
        store = {"active_profile": active, "profiles": profiles}
    else:
        store = {
            "active_profile": "Default",
            "profiles": {"Default": normalize_profile(data)},
        }

    write_config(store)
    return store


config_lock = threading.Lock()
store = load_store()


def get_active_profile() -> dict:
    return store["profiles"][store["active_profile"]]


def save_store():
    write_config(store)


def send_alert(title: str, message: str):
    if not get_active_profile()["settings"].get("alerts", True):
        return

    def _notify():
        try:
            if OS.lower() == "linux":
                cmd = [
                    "notify-send",
                    "-t", "2000",
                    "-h", "string:x-canonical-private-synchronous:xboxemu",
                    title,
                    message,
                ]
                sudo_user = os.environ.get("SUDO_USER")
                sudo_uid = os.environ.get("SUDO_UID")
                if os.geteuid() == 0 and sudo_user and sudo_uid:
                    subprocess.run(
                        [
                            "sudo", "-u", sudo_user,
                            "env", f"DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/{sudo_uid}/bus",
                            *cmd,
                        ],
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                    )
                else:
                    subprocess.run(
                        cmd,
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                    )
            elif OS.lower() == "windows":
                safe_title = title.replace("'", "''")
                safe_msg = message.replace("'", "''")
                ps_script = (
                    "Add-Type -AssemblyName System.Windows.Forms; "
                    "Add-Type -AssemblyName System.Drawing; "
                    "$n = New-Object System.Windows.Forms.NotifyIcon; "
                    "$n.Icon = [System.Drawing.SystemIcons]::Information; "
                    "$n.Visible = $true; "
                    f"$n.ShowBalloonTip(2000, '{safe_title}', '{safe_msg}', [System.Windows.Forms.ToolTipIcon]::Info); "
                    "Start-Sleep -Milliseconds 2200; "
                    "$n.Dispose()"
                )
                subprocess.run(
                    ["powershell", "-WindowStyle", "Hidden", "-NoProfile", "-Command", ps_script],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )
        except Exception:
            pass

    threading.Thread(target=_notify, daemon=True).start()


def inputdevicefinder(os_name: str):
    if os_name.lower() == "linux":
        devices = [evdev.InputDevice(path) for path in evdev.list_devices()]
        keyboard_found = False
        mouse_found = False
        fallback_mouse = None

        with open(metadata_path, "r") as file:
            current_data = json.load(file)

        for device in devices:
            name_low = device.name.lower()
            if 'keyboard' in name_low:
                keyboard_found = True
                current_data["keyboard_path"] = device.path
                current_data["keyboard_name"] = device.name
            elif 'mouse' in name_low and 'wireless' in name_low:
                mouse_found = True
                current_data["mouse_path"] = device.path
                current_data["mouse_name"] = device.name
            elif 'mouse' in name_low and fallback_mouse is None:
                fallback_mouse = device

        if not mouse_found and fallback_mouse is not None:
            mouse_found = True
            current_data["mouse_path"] = fallback_mouse.path
            current_data["mouse_name"] = fallback_mouse.name

        with open(metadata_path, "w") as file:
            json.dump(current_data, file, indent=4)

        return current_data.get("keyboard_name", "Not found"), current_data.get("mouse_name", "Not found")

    elif os_name.lower() == "windows":
        setup_windows_dpi()
        return "System Keyboard (Win32)", "System Mouse (Win32)"
    else:
        print("OS not supported yet!")
        sys.exit()


inputs = queue.Queue()
capture_queue = queue.Queue()
stop_event = threading.Event()

live_state = {
    "buttons": set(),
    "lt": 0.0,
    "rt": 0.0,
    "lx": 0.0,
    "ly": 0.0,
    "rx": 0.0,
    "ry": 0.0,
    "paused": True,
    "locked": False,
    "last_input": "---",
}


class InputDeviceListener:
    def __init__(self):
        self.filename = metadata_path
        self.held_mouse = set()
        self.held_keys = set()
        self.kb_dev = None
        self.mouse_dev = None
        self.kb_grabbed = False
        self.mouse_grabbed = False
        self.win_kb = None
        self.win_mouse = None
        self.win_locked = False
        self.anchor_x = 0
        self.anchor_y = 0
        self.last_x = None
        self.last_y = None
        self.paused = True
        self.capturing = False
        self.capture_ready_time = 0.0

    def is_special_key(self, code: str) -> bool:
        prof = get_active_profile()
        return code in (prof.get("toggle_key"), prof.get("quit_key"))

    def grab_devices(self):
        if not get_active_profile()["settings"].get("lock_devices", True):
            live_state["locked"] = False
            send_alert("Emulation Active", "Controller active (unlocked mode).")
            return

        if OS.lower() == "linux":
            if self.kb_dev is not None and not self.kb_grabbed:
                try:
                    self.kb_dev.grab()
                    self.kb_grabbed = True
                except OSError:
                    pass

            if self.mouse_dev is not None and not self.mouse_grabbed:
                try:
                    self.mouse_dev.grab()
                    self.mouse_grabbed = True
                except OSError:
                    pass

            live_state["locked"] = self.kb_grabbed or self.mouse_grabbed
            if self.kb_grabbed and self.mouse_grabbed:
                send_alert("Devices Grabbed", "Keyboard and mouse are locked.")
            elif self.kb_grabbed:
                send_alert("Partially Grabbed", "Keyboard locked, mouse not locked.")
            elif self.mouse_grabbed:
                send_alert("Partially Grabbed", "Mouse locked, keyboard not locked.")
            else:
                send_alert("Grab Failed", "Could not lock keyboard or mouse.")

        elif OS.lower() == "windows":
            if not self.win_locked:
                self.anchor_x, self.anchor_y = center_windows_cursor()
                self.win_locked = True
                live_state["locked"] = True
                send_alert("Devices Grabbed", "Keyboard and mouse are locked.")

    def ungrab_devices(self):
        if OS.lower() == "linux":
            was_grabbed = self.kb_grabbed or self.mouse_grabbed
            if self.kb_dev is not None and self.kb_grabbed:
                try:
                    self.kb_dev.ungrab()
                except OSError:
                    pass
                self.kb_grabbed = False

            if self.mouse_dev is not None and self.mouse_grabbed:
                try:
                    self.mouse_dev.ungrab()
                except OSError:
                    pass
                self.mouse_grabbed = False

            live_state["locked"] = False
            if was_grabbed:
                send_alert("Devices Released", "Keyboard and mouse are unlocked.")

        elif OS.lower() == "windows":
            if self.win_locked:
                self.win_locked = False
                live_state["locked"] = False
                send_alert("Devices Released", "Keyboard and mouse are unlocked.")

    def stop(self):
        if OS.lower() == "windows":
            if self.win_kb is not None:
                self.win_kb.stop()
            if self.win_mouse is not None:
                self.win_mouse.stop()

    def mouse(self):
        if OS.lower() == "linux":
            with open(self.filename, 'r') as file1:
                mouse_path = json.load(file1).get('mouse_path')
            if not mouse_path:
                return
            mouse = evdev.InputDevice(mouse_path)
            self.mouse_dev = mouse
            mouse_codes = (
                evdev.ecodes.BTN_LEFT,
                evdev.ecodes.BTN_MIDDLE,
                evdev.ecodes.BTN_RIGHT,
                evdev.ecodes.BTN_SIDE,
                evdev.ecodes.BTN_EXTRA,
            )

            for event in mouse.read_loop():
                if stop_event.is_set():
                    break
                if event.type == evdev.ecodes.EV_REL:
                    if self.paused:
                        continue
                    if event.code == evdev.ecodes.REL_X:
                        inputs.put(("REL_X", event.value))
                    elif event.code == evdev.ecodes.REL_Y:
                        inputs.put(("REL_Y", event.value))
                elif event.type == evdev.ecodes.EV_KEY and event.code in mouse_codes:
                    btn = evdev.categorize(event)
                    raw = btn.keycode[0] if isinstance(btn.keycode, (list, tuple)) else btn.keycode
                    if not isinstance(raw, str):
                        continue
                    code = clean_linux_key(raw)
                    if self.capturing:
                        if btn.keystate == btn.key_down and time.monotonic() >= self.capture_ready_time:
                            capture_queue.put(code)
                        continue
                    if self.paused:
                        continue
                    if btn.keystate == btn.key_down:
                        self.held_mouse.add(code)
                        inputs.put((code, 1))
                    elif btn.keystate == btn.key_up:
                        self.held_mouse.discard(code)
                        inputs.put((code, 0))

        elif OS.lower() == "windows":
            win_btn_msgs = {
                0x0201: ("MOUSE_LEFT", 1),
                0x0202: ("MOUSE_LEFT", 0),
                0x0204: ("MOUSE_RIGHT", 1),
                0x0205: ("MOUSE_RIGHT", 0),
                0x0207: ("MOUSE_MIDDLE", 1),
                0x0208: ("MOUSE_MIDDLE", 0),
            }
            m_holder = [None]

            def mouse_filter(msg, data):
                if stop_event.is_set():
                    return True

                x_code = None
                x_state = None
                if msg in win_btn_msgs:
                    x_code, x_state = win_btn_msgs[msg]
                elif msg in (0x020B, 0x020C):
                    xbtn = (data.mouseData >> 16) & 0xFFFF
                    x_code = "MOUSE_SIDE" if xbtn == 1 else "MOUSE_EXTRA"
                    x_state = 1 if msg == 0x020B else 0

                if self.capturing and x_code is not None:
                    if x_state == 1 and time.monotonic() >= self.capture_ready_time:
                        capture_queue.put(x_code)
                    return True

                if not self.win_locked:
                    if self.paused:
                        self.last_x = None
                        self.last_y = None
                        return True
                    if msg == 0x0200:
                        if self.last_x is not None:
                            dx = data.pt.x - self.last_x
                            dy = data.pt.y - self.last_y
                            if dx != 0:
                                inputs.put(("REL_X", dx))
                            if dy != 0:
                                inputs.put(("REL_Y", dy))
                        self.last_x = data.pt.x
                        self.last_y = data.pt.y
                    elif x_code is not None:
                        if x_state == 1:
                            self.held_mouse.add(x_code)
                        else:
                            self.held_mouse.discard(x_code)
                        inputs.put((x_code, x_state))
                    return True

                if data.flags & 0x01:
                    return True

                if msg == 0x0200:
                    dx = data.pt.x - self.anchor_x
                    dy = data.pt.y - self.anchor_y
                    if not self.paused:
                        if dx != 0:
                            inputs.put(("REL_X", dx))
                        if dy != 0:
                            inputs.put(("REL_Y", dy))
                elif x_code is not None:
                    if not self.paused:
                        if x_state == 1:
                            self.held_mouse.add(x_code)
                        else:
                            self.held_mouse.discard(x_code)
                        inputs.put((x_code, x_state))

                if m_holder[0] is not None:
                    m_holder[0].suppress_event()
                return False

            m = pmouse.Listener(win32_event_filter=mouse_filter)
            m_holder[0] = m
            self.win_mouse = m
            m.start()
            m.join()

    def keyboard(self):
        if OS.lower() == "linux":
            with open(self.filename, 'r') as file2:
                keyboard_path = json.load(file2).get('keyboard_path')
            if not keyboard_path:
                return
            keyboard = evdev.InputDevice(keyboard_path)
            self.kb_dev = keyboard

            for event in keyboard.read_loop():
                if stop_event.is_set():
                    break
                if event.type == evdev.ecodes.EV_KEY:
                    key = evdev.categorize(event)
                    if key.keystate in (key.key_down, key.key_up):
                        raw = key.keycode[0] if isinstance(key.keycode, (list, tuple)) else key.keycode
                        if not isinstance(raw, str):
                            continue
                        code = clean_linux_key(raw)
                        if self.capturing:
                            if key.keystate == key.key_down and time.monotonic() >= self.capture_ready_time:
                                capture_queue.put(code)
                            continue
                        if self.paused and not self.is_special_key(code):
                            continue
                        inputs.put((code, key.keystate))

        elif OS.lower() == "windows":
            kb_holder = [None]

            def kb_filter(msg, data):
                if stop_event.is_set():
                    return True
                if msg in (0x0100, 0x0104):
                    state = 1
                elif msg in (0x0101, 0x0105):
                    state = 0
                else:
                    return True

                code = clean_windows_vk(data.vkCode)

                if self.capturing:
                    if code and state == 1 and time.monotonic() >= self.capture_ready_time:
                        capture_queue.put(code)
                    return True

                if not self.win_locked:
                    if code is not None and (not self.paused or self.is_special_key(code)):
                        if state == 1 and code not in self.held_keys:
                            self.held_keys.add(code)
                            inputs.put((code, 1))
                        elif state == 0:
                            self.held_keys.discard(code)
                            inputs.put((code, 0))
                    return True

                if code is not None:
                    if not self.paused or self.is_special_key(code):
                        if state == 1:
                            if code not in self.held_keys:
                                self.held_keys.add(code)
                                inputs.put((code, 1))
                        else:
                            self.held_keys.discard(code)
                            inputs.put((code, 0))

                if kb_holder[0] is not None:
                    kb_holder[0].suppress_event()
                return False

            kb = pkb.Listener(win32_event_filter=kb_filter)
            kb_holder[0] = kb
            self.win_kb = kb
            kb.start()
            kb.join()


def flush_queue(q):
    while not q.empty():
        try:
            q.get_nowait()
        except queue.Empty:
            break


def xboxemulator(listener: InputDeviceListener):
    gp = vg.VX360Gamepad()
    held_stick = set()
    walk_held = False
    smooth_dx = 0.0
    smooth_dy = 0.0
    last_mouse_time = 0.0
    prev_rx, prev_ry = 0.0, 0.0
    paused = True
    listener.paused = True
    live_state["paused"] = True

    tick_interval = 0.008

    try:
        while not stop_event.is_set():
            tick_start = time.monotonic()

            with config_lock:
                prof = get_active_profile()
                toggle_key = prof["toggle_key"]
                quit_key = prof["quit_key"]
                walk_key = prof["walk_key"]
                button_map = dict(prof["buttons"])
                trigger_map = dict(prof["triggers"])
                stick_map = dict(prof["left_stick"])
                rs_cfg = dict(prof["right_stick"])
                settings = dict(prof["settings"])

            resolved_buttons = {
                k: getattr(vg.XUSB_BUTTON, v)
                for k, v in button_map.items()
                if hasattr(vg.XUSB_BUTTON, v)
            }
            stick_keys = {v for v in stick_map.values() if v}

            acc_dx = 0.0
            acc_dy = 0.0
            need_update = False

            while True:
                try:
                    code, state = inputs.get_nowait()
                except queue.Empty:
                    break

                if code == "__GUI_TOGGLE__":
                    code = toggle_key
                    state = 0

                if code not in ("REL_X", "REL_Y") and state == 1:
                    live_state["last_input"] = code

                if quit_key and code == quit_key and state == 0:
                    stop_event.set()
                    break

                if toggle_key and code == toggle_key:
                    if state == 0:
                        paused = not paused
                        live_state["paused"] = paused
                        if paused:
                            listener.paused = True
                            listener.ungrab_devices()
                            listener.held_mouse.clear()
                            listener.held_keys.clear()
                            held_stick.clear()
                            walk_held = False
                            smooth_dx = 0.0
                            smooth_dy = 0.0
                            prev_rx = 0.0
                            prev_ry = 0.0
                            live_state["buttons"].clear()
                            live_state["lt"] = 0.0
                            live_state["rt"] = 0.0
                            live_state["lx"] = 0.0
                            live_state["ly"] = 0.0
                            live_state["rx"] = 0.0
                            live_state["ry"] = 0.0
                            gp.reset()
                            gp.update()
                            flush_queue(inputs)
                        else:
                            time.sleep(0.05)
                            listener.grab_devices()
                            flush_queue(inputs)
                            listener.last_x = None
                            listener.last_y = None
                            listener.paused = False
                    continue

                if paused:
                    continue

                if walk_key and code == walk_key:
                    walk_held = state == 1
                    lx = float(stick_map.get("right") in held_stick) - float(stick_map.get("left") in held_stick)
                    ly = float(stick_map.get("up") in held_stick) - float(stick_map.get("down") in held_stick)
                    if settings.get("diagonal_norm", True) and lx != 0.0 and ly != 0.0:
                        lx *= 0.70710678
                        ly *= 0.70710678
                    if walk_held:
                        mult = settings.get("walk_speed", 0.45)
                        lx *= mult
                        ly *= mult
                    live_state["lx"] = lx
                    live_state["ly"] = ly
                    gp.left_joystick_float(x_value_float=lx, y_value_float=ly)
                    need_update = True

                if code in resolved_buttons:
                    btn_name = button_map[code]
                    if state == 1:
                        gp.press_button(button=resolved_buttons[code])
                        live_state["buttons"].add(btn_name)
                    else:
                        gp.release_button(button=resolved_buttons[code])
                        live_state["buttons"].discard(btn_name)
                    need_update = True

                elif code in trigger_map:
                    val = 1.0 if state == 1 else 0.0
                    trig = trigger_map[code]
                    if trig == "LT":
                        gp.left_trigger_float(value_float=val)
                        live_state["lt"] = val
                    elif trig == "RT":
                        gp.right_trigger_float(value_float=val)
                        live_state["rt"] = val
                    need_update = True

                elif code in stick_keys:
                    if state == 1:
                        held_stick.add(code)
                    else:
                        held_stick.discard(code)

                    lx = float(stick_map.get("right") in held_stick) - float(stick_map.get("left") in held_stick)
                    ly = float(stick_map.get("up") in held_stick) - float(stick_map.get("down") in held_stick)
                    if settings.get("diagonal_norm", True) and lx != 0.0 and ly != 0.0:
                        lx *= 0.70710678
                        ly *= 0.70710678
                    if walk_held:
                        mult = settings.get("walk_speed", 0.45)
                        lx *= mult
                        ly *= mult
                    live_state["lx"] = lx
                    live_state["ly"] = ly
                    gp.left_joystick_float(x_value_float=lx, y_value_float=ly)
                    need_update = True

                elif code == "REL_X":
                    acc_dx += state
                    last_mouse_time = time.monotonic()

                elif code == "REL_Y":
                    acc_dy += state
                    last_mouse_time = time.monotonic()

            if stop_event.is_set():
                break

            if not paused:
                now = time.monotonic()
                alpha = max(0.0, min(0.92, float(rs_cfg.get("smoothing", 0.35))))
                delay = max(0.01, float(rs_cfg.get("auto_center_delay", 0.04)))

                if acc_dx != 0.0 or acc_dy != 0.0:
                    smooth_dx = smooth_dx * alpha + acc_dx * (1.0 - alpha)
                    smooth_dy = smooth_dy * alpha + acc_dy * (1.0 - alpha)
                elif (now - last_mouse_time) > delay:
                    smooth_dx = 0.0
                    smooth_dy = 0.0
                else:
                    smooth_dx *= alpha
                    smooth_dy *= alpha

                sens = float(rs_cfg.get("sensitivity", 0.05))
                sx = float(rs_cfg.get("sens_x", 1.0))
                sy = float(rs_cfg.get("sens_y", 1.0))
                inv_x = -1.0 if rs_cfg.get("invert_x", False) else 1.0
                inv_y = -1.0 if rs_cfg.get("invert_y", False) else 1.0

                raw_x = smooth_dx * sens * sx * inv_x
                raw_y = -smooth_dy * sens * sy * inv_y
                mag = math.hypot(raw_x, raw_y)

                if mag > 0.002:
                    dz = max(0.0, min(0.45, float(rs_cfg.get("deadzone", 0.12))))
                    curve = max(0.3, min(3.0, float(rs_cfg.get("curve", 1.15))))
                    clamped = min(1.0, mag)
                    curved = clamped ** curve
                    out_mag = dz + curved * (1.0 - dz)
                    rx = max(-1.0, min(1.0, (raw_x / mag) * out_mag))
                    ry = max(-1.0, min(1.0, (raw_y / mag) * out_mag))
                else:
                    rx = 0.0
                    ry = 0.0

                if abs(rx - prev_rx) > 0.0005 or abs(ry - prev_ry) > 0.0005:
                    prev_rx = rx
                    prev_ry = ry
                    live_state["rx"] = rx
                    live_state["ry"] = ry
                    gp.right_joystick_float(x_value_float=rx, y_value_float=ry)
                    need_update = True

                if need_update:
                    gp.update()

            elapsed = time.monotonic() - tick_start
            if elapsed < tick_interval:
                time.sleep(tick_interval - elapsed)

    finally:
        listener.ungrab_devices()
        listener.stop()
        gp.reset()
        gp.update()


def draw_round_rect(canvas, x1, y1, x2, y2, r=10, **kwargs):
    points = [
        x1 + r, y1,
        x2 - r, y1,
        x2, y1,
        x2, y1 + r,
        x2, y2 - r,
        x2, y2,
        x2 - r, y2,
        x1 + r, y2,
        x1, y2,
        x1, y2 - r,
        x1, y1 + r,
        x1, y1,
    ]
    return canvas.create_polygon(points, smooth=True, **kwargs)


# ==========================================================================
#  Custom Tk 9 UI widgets & SVG artwork
# ==========================================================================
# ============================================================================
#  Premium dark-dashboard widgets for Tk 9 (pure stdlib, SVG PhotoImages)
#  Paste into main.py. Assumes tk, tkfont, math and module-level _PHOTO_CACHE.
# ============================================================================

if "tk" not in globals():
    import tkinter as tk
if "tkfont" not in globals():
    import tkinter.font as tkfont
if "math" not in globals():
    import math
if "_PHOTO_CACHE" not in globals():
    _PHOTO_CACHE = {}

_FONT_OBJ_CACHE = {}
_FONT_FAMILY_CACHE = {}

PALETTE = {
    "bg_main": "#080c15",
    "bg_panel": "#0f1624",
    "bg_card": "#172135",
    "bg_card_hi": "#1d2a42",
    "bg_hover": "#243351",
    "border": "#24314b",
    "border_hi": "#33456b",
    "accent": "#3f83f8",
    "accent2": "#22d3ee",
    "violet": "#8b5cf6",
    "green": "#34d399",
    "amber": "#fbbf24",
    "red": "#f87171",
    "yellow": "#facc15",
    "text_main": "#eef4ff",
    "text_dim": "#8fa3c0",
    "text_muted": "#5f7391",
}


# ---------------------------------------------------------------------------
#  Helpers: palette, colors, fonts, text
# ---------------------------------------------------------------------------
def _palette(colors=None):
    p = dict(PALETTE)
    if isinstance(colors, dict):
        p.update(colors)
    return p


def _alive(widget):
    try:
        return bool(widget.winfo_exists())
    except tk.TclError:
        return False


def hex_to_rgb(color):
    """'#rgb' / '#rrggbb' (plus #rgba / #rrggbbaa, alpha ignored) -> (r, g, b)."""
    c = str(color).strip()
    if not c.startswith("#"):
        raise ValueError(f"Expected a hex color, got {color!r}")
    h = c[1:]
    if len(h) in (3, 4):
        h = "".join(ch * 2 for ch in h[:3])
    elif len(h) == 8:
        h = h[:6]
    elif len(h) != 6:
        raise ValueError(f"Invalid hex color: {color!r}")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def rgb_to_hex(r, g, b):
    def clamp(v):
        return max(0, min(255, int(round(v))))
    return f"#{clamp(r):02x}{clamp(g):02x}{clamp(b):02x}"


def mix(c1, c2, t):
    """Blend two hex colors; t=0 -> c1, t=1 -> c2."""
    t = max(0.0, min(1.0, float(t)))
    a = hex_to_rgb(c1)
    b = hex_to_rgb(c2)
    return rgb_to_hex(*(a[i] + (b[i] - a[i]) * t for i in range(3)))


def lighten(color, t):
    return mix(color, "#ffffff", t)


def darken(color, t):
    return mix(color, "#000000", t)


def _fmt_num(v):
    s = f"{float(v):.3f}".rstrip("0").rstrip(".")
    return "0" if s in ("", "-0") else s


def _default_font_family(mono=False):
    kind = "mono" if mono else "ui"
    if kind in _FONT_FAMILY_CACHE:
        return _FONT_FAMILY_CACHE[kind]
    fams = set()
    try:
        fams = set(tkfont.families())
    except (tk.TclError, RuntimeError):
        pass
    candidates = ("Noto Sans Mono", "Consolas", "Courier New") if mono else ("Noto Sans", "Segoe UI", "Helvetica")
    for cand in candidates:
        if cand in fams:
            _FONT_FAMILY_CACHE[kind] = cand
            return cand
    try:
        fam = tkfont.nametofont("TkFixedFont" if mono else "TkDefaultFont").actual("family")
    except Exception:
        fam = "Courier New" if mono else "Helvetica"
    _FONT_FAMILY_CACHE[kind] = fam
    return fam


def ui_font(size=10, weight="normal"):
    return (_default_font_family(False), size, weight)


def mono_font(size=10, weight="normal"):
    return (_default_font_family(True), size, weight)


def _norm_font_key(font):
    if isinstance(font, tkfont.Font):
        return ("__font__", str(font))
    if isinstance(font, (tuple, list)):
        return tuple(font)
    return str(font)


def _get_font_obj(font):
    if isinstance(font, tkfont.Font):
        return font
    key = _norm_font_key(font)
    obj = _FONT_OBJ_CACHE.get(key)
    if obj is None:
        obj = tkfont.Font(font=font)
        _FONT_OBJ_CACHE[key] = obj
    return obj


def _truncate_text(font_obj, text, max_w):
    if not text or max_w <= 0:
        return ""
    if font_obj.measure(text) <= max_w:
        return text
    ell = "…"
    if font_obj.measure(ell) > max_w:
        return ""
    lo, hi = 0, len(text)
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if font_obj.measure(text[:mid].rstrip() + ell) <= max_w:
            lo = mid
        else:
            hi = mid - 1
    return (text[:lo].rstrip() + ell) if lo > 0 else ell


def _live_size(widget, req_w, req_h):
    w, h = req_w, req_h
    try:
        if widget.winfo_ismapped():
            aw, ah = widget.winfo_width(), widget.winfo_height()
            if aw > 1:
                w = aw
            if ah > 1:
                h = ah
    except tk.TclError:
        pass
    return w, h


# ---------------------------------------------------------------------------
#  Vector icons (24x24, stroke based)
# ---------------------------------------------------------------------------
ICON_SVG_PATHS = {
    "gamepad": (
        '<path d="M17.32 5H6.68a4 4 0 0 0-3.98 3.59c-.18 1.62-.6 4.3-.7 6.3-.12 2.58 1.1 4.11 3.2 4.11 '
        '1.3 0 2.1-.7 3-1.8.4-.5.9-.8 1.6-.8h4.4c.7 0 1.2.3 1.6.8.9 1.1 1.7 1.8 3 1.8 2.1 0 3.32-1.53 '
        '3.2-4.11-.1-2-.52-4.68-.7-6.3A4 4 0 0 0 17.32 5Z"/>'
        '<path d="M6.5 11h4M8.5 9v4"/>'
        '<circle cx="15.3" cy="11.2" r="1.05" fill="{color}" stroke="none"/>'
        '<circle cx="17.8" cy="13.3" r="1.05" fill="{color}" stroke="none"/>'
    ),
    "keyboard": (
        '<rect x="2.5" y="5.5" width="19" height="13" rx="2.8"/>'
        '<circle cx="6.3" cy="9.6" r="0.95" fill="{color}" stroke="none"/>'
        '<circle cx="9.6" cy="9.6" r="0.95" fill="{color}" stroke="none"/>'
        '<circle cx="12.9" cy="9.6" r="0.95" fill="{color}" stroke="none"/>'
        '<circle cx="16.2" cy="9.6" r="0.95" fill="{color}" stroke="none"/>'
        '<circle cx="6.3" cy="12.6" r="0.95" fill="{color}" stroke="none"/>'
        '<circle cx="9.6" cy="12.6" r="0.95" fill="{color}" stroke="none"/>'
        '<circle cx="12.9" cy="12.6" r="0.95" fill="{color}" stroke="none"/>'
        '<circle cx="16.2" cy="12.6" r="0.95" fill="{color}" stroke="none"/>'
        '<circle cx="18.1" cy="9.6" r="0.95" fill="{color}" stroke="none"/>'
        '<path d="M7.5 15.5h9"/>'
    ),
    "mouse": (
        '<rect x="6" y="2.8" width="12" height="18.4" rx="6"/>'
        '<path d="M12 2.8v5.2"/>'
        '<path d="M12 11.4v2.6"/>'
    ),
    "tune": (
        '<path d="M4 6.2h8M17 6.2h3M4 12h3M12 12h8M4 17.8h11"/>'
        '<circle cx="14.5" cy="6.2" r="2.2"/>'
        '<circle cx="9.5" cy="12" r="2.2"/>'
        '<circle cx="17.5" cy="17.8" r="2.2"/>'
    ),
    "sliders": (
        '<path d="M4 6.2h8M17 6.2h3M4 12h3M12 12h8M4 17.8h11"/>'
        '<circle cx="14.5" cy="6.2" r="2.2"/>'
        '<circle cx="9.5" cy="12" r="2.2"/>'
        '<circle cx="17.5" cy="17.8" r="2.2"/>'
    ),
    "target": (
        '<circle cx="12" cy="12" r="8.2"/>'
        '<circle cx="12" cy="12" r="4.3"/>'
        '<circle cx="12" cy="12" r="1.45" fill="{color}" stroke="none"/>'
        '<path d="M12 1.8v2M12 20.2v2M1.8 12h2M20.2 12h2"/>'
    ),
    "grid": (
        '<rect x="3.5" y="3.5" width="7" height="7" rx="2"/>'
        '<rect x="13.5" y="3.5" width="7" height="7" rx="2"/>'
        '<rect x="3.5" y="13.5" width="7" height="7" rx="2"/>'
        '<rect x="13.5" y="13.5" width="7" height="7" rx="2"/>'
    ),
    "plus": '<path d="M12 5v14M5 12h14"/>',
    "trash": (
        '<path d="M4 7h16"/>'
        '<path d="M9.5 7V5.2A1.2 1.2 0 0 1 10.7 4h2.6a1.2 1.2 0 0 1 1.2 1.2V7"/>'
        '<path d="M6.5 7l.75 11.2A2 2 0 0 0 9.24 20h5.52a2 2 0 0 0 1.99-1.8L17.5 7"/>'
        '<path d="M10 11v5M14 11v5"/>'
    ),
    "reset": (
        '<path d="M3.5 12a8.5 8.5 0 1 0 2.6-6.12L3.5 8.2"/>'
        '<path d="M3.5 3.8v4.4h4.4"/>'
    ),
    "refresh": (
        '<path d="M3.5 12a8.5 8.5 0 1 0 2.6-6.12L3.5 8.2"/>'
        '<path d="M3.5 3.8v4.4h4.4"/>'
    ),
    "chevron-down": '<path d="M6.5 9.5l5.5 5.5 5.5-5.5"/>',
    "activity": '<path d="M2.5 12h4.2l2.3-6.5 5.4 13 2.4-6.5h4.7"/>',
    "lock": (
        '<rect x="4.5" y="10.5" width="15" height="10.5" rx="2.8"/>'
        '<path d="M8 10.5V7.8a4 4 0 0 1 8 0v2.7"/>'
        '<circle cx="12" cy="15.2" r="1.3" fill="{color}" stroke="none"/>'
        '<path d="M12 16.1v1.9"/>'
    ),
    "bell": (
        '<path d="M18 8a6 6 0 0 0-12 0c0 7-3 9-3 9h18s-3-2-3-9"/>'
        '<path d="M13.73 21a2 2 0 0 1-3.46 0"/>'
    ),
}

ICON_ALIASES = {
    "controller": "gamepad",
    "settings": "tune",
    "gear": "tune",
    "check": "target",
    "rotate": "reset",
    "chevron": "chevron-down",
    "notification": "bell",
}


def icon_photo(name, size, color):
    """Return a cached vector-stroke icon PhotoImage (24x24 viewBox)."""
    key_name = ICON_ALIASES.get(name, name)
    frag = ICON_SVG_PATHS.get(key_name)
    if frag is None:
        raise ValueError(f"Unknown icon: {name!r}")
    size = max(1, int(round(size)))
    cache_key = ("icon", key_name, size, color)
    photo = _PHOTO_CACHE.get(cache_key)
    if photo is not None:
        return photo
    body = frag.replace("{color}", color)
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" '
        f'viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="2" '
        f'stroke-linecap="round" stroke-linejoin="round">{body}</svg>'
    )
    photo = tk.PhotoImage(data=svg)
    _PHOTO_CACHE[cache_key] = photo
    return photo


# ---------------------------------------------------------------------------
#  SVG bitmap helpers (all cached in _PHOTO_CACHE)
# ---------------------------------------------------------------------------
def _svg_photo(cache_key, svg):
    photo = _PHOTO_CACHE.get(cache_key)
    if photo is None:
        photo = tk.PhotoImage(data=svg)
        _PHOTO_CACHE[cache_key] = photo
    return photo


def _rounded_cache_key(w, h, r, fill, outline, outline_width, gradient):
    w = max(1, int(round(w)))
    h = max(1, int(round(h)))
    rad = max(0.0, float(r))
    grad = tuple(gradient) if gradient is not None else None
    return ("rounded", w, h, round(rad, 3), fill, outline,
            round(float(outline_width or 0), 3), grad)


def rounded_photo(w, h, r, fill, outline=None, outline_width=1, gradient=None):
    """AA rounded rectangle (or pill) as a cached PhotoImage.

    fill may be None/'none' for a transparent ring. gradient=(top, bottom)
    overrides fill with a vertical linear gradient.
    """
    w = max(1, int(round(w)))
    h = max(1, int(round(h)))
    rad = max(0.0, float(r))
    grad = tuple(gradient) if gradient is not None else None
    cache_key = _rounded_cache_key(w, h, rad, fill, outline, outline_width, grad)
    photo = _PHOTO_CACHE.get(cache_key)
    if photo is not None:
        return photo

    ow = 0.0
    if outline and outline_width and outline_width > 0:
        ow = min(float(outline_width), w / 2.0, h / 2.0)
        inset = ow / 2.0
        x = y = inset
        rw = max(0.0, w - ow)
        rh = max(0.0, h - ow)
        rr = max(0.0, min(rad - inset, rw / 2.0, rh / 2.0))
        stroke = f' stroke="{outline}" stroke-width="{_fmt_num(ow)}" stroke-linejoin="round"'
    else:
        x = y = 0.0
        rw, rh = float(w), float(h)
        rr = min(rad, rw / 2.0, rh / 2.0)
        stroke = ""

    if grad is not None:
        fill_attr = "url(#g)"
    elif not fill or str(fill).lower() == "none":
        fill_attr = "none"
    else:
        fill_attr = str(fill)

    defs = ""
    if grad is not None:
        c_top = grad[0]
        c_bot = grad[1] if len(grad) > 1 else grad[0]
        defs = (
            '<defs><linearGradient id="g" x1="0%" y1="0%" x2="0%" y2="100%">'
            f'<stop offset="0%" stop-color="{c_top}"/>'
            f'<stop offset="100%" stop-color="{c_bot}"/>'
            "</linearGradient></defs>"
        )

    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">'
        f"{defs}"
        f'<rect x="{_fmt_num(x)}" y="{_fmt_num(y)}" width="{_fmt_num(rw)}" height="{_fmt_num(rh)}" '
        f'rx="{_fmt_num(rr)}" ry="{_fmt_num(rr)}" fill="{fill_attr}"{stroke}/>'
        "</svg>"
    )
    photo = tk.PhotoImage(data=svg)
    _PHOTO_CACHE[cache_key] = photo
    return photo


def _multi_gradient_photo(w, h, r, stops, horizontal=True):
    """AA rounded rect with a multi-stop linear gradient (for GradientBar)."""
    w = max(1, int(round(w)))
    h = max(1, int(round(h)))
    rad = max(0.0, min(float(r), w / 2.0, h / 2.0))
    stops = tuple(str(c) for c in stops) or (PALETTE["accent"],)
    cache_key = ("mgradient", w, h, round(rad, 3), stops, bool(horizontal))
    photo = _PHOTO_CACHE.get(cache_key)
    if photo is not None:
        return photo
    if len(stops) == 1:
        photo = rounded_photo(w, h, rad, stops[0])
        _PHOTO_CACHE[cache_key] = photo
        return photo
    n = len(stops)
    stop_svg = "".join(
        f'<stop offset="{_fmt_num(i * 100.0 / (n - 1))}%" stop-color="{col}"/>'
        for i, col in enumerate(stops)
    )
    if horizontal:
        coords = 'x1="0%" y1="0%" x2="100%" y2="0%"'
    else:
        coords = 'x1="0%" y1="0%" x2="0%" y2="100%"'
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">'
        f'<defs><linearGradient id="g" {coords}>{stop_svg}</linearGradient></defs>'
        f'<rect x="0" y="0" width="{w}" height="{h}" rx="{_fmt_num(rad)}" ry="{_fmt_num(rad)}" fill="url(#g)"/>'
        "</svg>"
    )
    photo = tk.PhotoImage(data=svg)
    _PHOTO_CACHE[cache_key] = photo
    return photo


def _dot_photo(size, color, halo=True):
    size = max(2, int(round(size)))
    pad = 3 if halo else 0
    box = size + 2 * pad
    cache_key = ("dot", size, color, bool(halo))
    photo = _PHOTO_CACHE.get(cache_key)
    if photo is not None:
        return photo
    c = box / 2.0
    body = ""
    if halo:
        body += f'<circle cx="{_fmt_num(c)}" cy="{_fmt_num(c)}" r="{_fmt_num(box / 2.0)}" fill="{color}" fill-opacity="0.20"/>'
    body += f'<circle cx="{_fmt_num(c)}" cy="{_fmt_num(c)}" r="{_fmt_num(size / 2.0)}" fill="{color}"/>'
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{box}" height="{box}" viewBox="0 0 {box} {box}">'
        f"{body}</svg>"
    )
    photo = tk.PhotoImage(data=svg)
    _PHOTO_CACHE[cache_key] = photo
    return photo


def _slider_thumb_photo(accent, glow):
    """26x26 slider thumb: halo + drop shadow + white gradient cap + accent ring/dot."""
    glow = round(max(0.0, min(1.0, float(glow))), 2)
    cache_key = ("slider_thumb", accent, glow)
    photo = _PHOTO_CACHE.get(cache_key)
    if photo is not None:
        return photo
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" width="26" height="26" viewBox="0 0 26 26">'
        '<defs><linearGradient id="tg" x1="0%" y1="0%" x2="0%" y2="100%">'
        '<stop offset="0%" stop-color="#ffffff"/><stop offset="100%" stop-color="#dce8fb"/>'
        "</linearGradient></defs>"
        f'<circle cx="13" cy="13" r="12.4" fill="{accent}" fill-opacity="{glow}"/>'
        '<circle cx="13" cy="14.2" r="6.9" fill="#000000" fill-opacity="0.34"/>'
        f'<circle cx="13" cy="13" r="7" fill="url(#tg)" stroke="{accent}" stroke-width="1.6"/>'
        f'<circle cx="13" cy="13" r="2.15" fill="{accent}"/>'
        "</svg>"
    )
    photo = tk.PhotoImage(data=svg)
    _PHOTO_CACHE[cache_key] = photo
    return photo


def _switch_knob_photo():
    cache_key = ("switch_knob", 24)
    photo = _PHOTO_CACHE.get(cache_key)
    if photo is not None:
        return photo
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24">'
        '<defs><linearGradient id="kg" x1="0%" y1="0%" x2="0%" y2="100%">'
        '<stop offset="0%" stop-color="#ffffff"/><stop offset="100%" stop-color="#dfe9f8"/>'
        "</linearGradient></defs>"
        '<circle cx="12" cy="13.1" r="8" fill="#000000" fill-opacity="0.32"/>'
        '<circle cx="12" cy="12" r="8" fill="url(#kg)" stroke="#0b1220" stroke-opacity="0.22" stroke-width="1"/>'
        "</svg>"
    )
    photo = tk.PhotoImage(data=svg)
    _PHOTO_CACHE[cache_key] = photo
    return photo


class PillButton(tk.Canvas):
    """Rounded gradient button (auto/fixed width) with hover, press & disabled states."""

    def __init__(
        self, parent, text="", command=None, icon=None, width=None, height=None,
        font=None, radius=None, bg=None, fg=None, hover_bg=None, active_bg=None,
        border=None, hover_border=None, parent_bg=None, padx=18, pady=8,
        gradient=True, colors=None, state="normal", icon_size=None, icon_color=None,
        **kwargs,
    ):
        p = _palette(colors)
        self.colors = p
        parent_bg = parent_bg or p["bg_panel"]
        bg = p["accent"] if bg is None else bg
        fg = "#ffffff" if fg is None else fg
        font = ui_font(10, "bold") if font is None else font

        opts = dict(highlightthickness=0, bd=0, takefocus=1)
        opts.update(kwargs)
        tk.Canvas.__init__(self, parent, bg=parent_bg, **opts)

        self._text = str(text or "")
        self._bg = bg
        self._fg = fg
        self._icon = icon or None
        self._command = command
        self._width = None if width is None else int(width)
        self._height = None if height is None else int(height)
        self._font = font
        self._font_key = _norm_font_key(font)
        self._font_obj = _get_font_obj(font)
        self._radius = radius
        self._hover_bg = hover_bg
        self._active_bg = active_bg
        self._border = border
        self._hover_border = hover_border
        self._parent_bg = parent_bg
        self._padx = int(padx)
        self._pady = int(pady)
        self._gradient = bool(gradient)
        self._icon_size = None if icon_size is None else int(icon_size)
        self._icon_color = None if icon_color is None else str(icon_color)
        self._state = "disabled" if str(state) == "disabled" else "normal"

        self._hover = False
        self._pressed = False
        self._focused = False
        self._drawn_size = (0, 0)
        self._req_w = self._req_h = 1
        self._icon_px = 14
        self._icon_w = 0
        self._gap = 0
        self._content_w = 0

        self._bind_events()
        self._refresh_layout()
        self._draw()

    # -- layout -------------------------------------------------------------
    def _refresh_layout(self):
        ls = self._font_obj.metrics("linespace")
        if self._icon_size is not None:
            self._icon_px = max(8, self._icon_size)
        else:
            self._icon_px = max(12, min(20, int(round(ls * 0.86))))
        tw = self._font_obj.measure(self._text) if self._text else 0
        self._icon_w = self._icon_px if self._icon else 0
        self._gap = 7 if (self._icon_w and tw) else 0
        self._content_w = self._icon_w + self._gap + tw
        req_h = self._height if self._height is not None else max(30, int(ls + 2 * self._pady))
        if self._width is not None:
            req_w = max(1, self._width)
        else:
            req_w = max(1, int(math.ceil(self._content_w + 2 * self._padx)))
            if not self._content_w:
                req_w = max(req_w, req_h)
        self._req_w, self._req_h = req_w, req_h
        tk.Canvas.configure(self, width=req_w, height=req_h)
        self._update_cursor()

    def _update_cursor(self):
        try:
            tk.Canvas.configure(self, cursor="" if self._state == "disabled" else "hand2")
        except tk.TclError:
            pass

    # -- drawing ------------------------------------------------------------
    def _draw(self):
        if not _alive(self):
            return
        w, h = _live_size(self, self._req_w, self._req_h)
        self._drawn_size = (w, h)
        self.delete("all")
        p = self.colors
        disabled = self._state == "disabled"
        pressed = bool(self._pressed and self._hover) and not disabled

        if disabled:
            fill = p["bg_card"]
            top, bot = p["bg_card_hi"], p["bg_card"]
            outline = p["border"]
            fg = p["text_muted"]
        elif pressed:
            base = self._active_bg or darken(self._bg, 0.08)
            fill = base
            top, bot = darken(base, 0.05), darken(base, 0.01)
            outline = self._hover_border or lighten(base, 0.16)
            fg = self._fg
        elif self._hover:
            base = self._hover_bg or lighten(self._bg, 0.08)
            fill = base
            top, bot = lighten(base, 0.07), darken(base, 0.05)
            outline = self._hover_border or lighten(base, 0.26)
            fg = self._fg
        else:
            base = self._bg
            fill = base
            top, bot = lighten(base, 0.09), darken(base, 0.07)
            outline = self._border or lighten(base, 0.22)
            fg = self._fg

        rad = float(self._radius) if self._radius is not None else h / 2.0
        grad = (top, bot) if self._gradient else None
        photo = rounded_photo(w, h, rad, fill, outline=outline, outline_width=1, gradient=grad)
        self.create_image(0, 0, anchor="nw", image=photo)

        if self._focused and not disabled and w >= 10 and h >= 10:
            ring = rounded_photo(
                w - 4, h - 4, max(0.0, rad - 2.0), None,
                outline=p["text_main"], outline_width=1.2,
            )
            self.create_image(2, 2, anchor="nw", image=ring)

        shift = 1 if pressed else 0
        x = (w - self._content_w) / 2.0
        cy = h / 2.0 + shift
        if self._icon:
            try:
                icon_fg = fg if disabled else (self._icon_color or fg)
                ip = icon_photo(self._icon, self._icon_px, icon_fg)
                self.create_image(int(round(x)), int(round(cy)), anchor="w", image=ip)
            except ValueError:
                pass
            x += self._icon_px + self._gap
        if self._text:
            self.create_text(
                int(round(x)), int(round(cy)), anchor="w", text=self._text,
                fill=fg, font=self._font_obj,
            )

    # -- events -------------------------------------------------------------
    def _bind_events(self):
        self.bind("<Configure>", self._on_configure)
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)
        self.bind("<ButtonPress-1>", self._on_press)
        self.bind("<ButtonRelease-1>", self._on_release)
        self.bind("<FocusIn>", self._on_focus_in)
        self.bind("<FocusOut>", self._on_focus_out)
        self.bind("<Return>", self._on_key_invoke)
        self.bind("<space>", self._on_key_invoke)

    def _on_configure(self, event):
        if (event.width, event.height) != self._drawn_size:
            self._draw()

    def _on_enter(self, _event):
        if not self._hover:
            self._hover = True
            if self._state != "disabled":
                self._draw()

    def _on_leave(self, _event):
        if self._hover:
            self._hover = False
            if self._state != "disabled":
                self._draw()

    def _on_press(self, _event):
        if self._state == "disabled":
            return "break"
        self._pressed = True
        self._hover = True
        self._draw()
        return "break"

    def _on_release(self, event):
        if not self._pressed:
            return "break"
        self._pressed = False
        try:
            inside = self.winfo_containing(event.x_root, event.y_root) is self
        except tk.TclError:
            inside = False
        self._draw()
        if inside and self._state != "disabled":
            self.invoke()
        return "break"

    def _on_focus_in(self, _event):
        self._focused = True
        self._draw()

    def _on_focus_out(self, _event):
        self._focused = False
        self._pressed = False
        self._draw()

    def _on_key_invoke(self, _event):
        self.invoke()
        return "break"

    def invoke(self):
        if self._state != "disabled" and callable(self._command):
            return self._command()
        return None

    def get_text(self):
        return self._text

    # -- option handling ----------------------------------------------------
    def _set_state(self, value):
        new = "disabled" if str(value) == "disabled" else "normal"
        if new != self._state:
            self._state = new
            self._update_cursor()
            return True
        return False

    def configure(self, cnf=None, **kw):
        if isinstance(cnf, str) and not kw:
            return self.cget(cnf)
        opts = {}
        if isinstance(cnf, dict):
            opts.update(cnf)
        elif cnf is not None:
            return tk.Canvas.configure(self, cnf, **kw)
        opts.update(kw)
        if not opts:
            return tk.Canvas.configure(self)

        layout = draw = False
        canvas_opts = {}
        for key, val in opts.items():
            if key == "text":
                nv = str(val) if val is not None else ""
                if nv != self._text:
                    self._text = nv
                    layout = True
            elif key == "bg":
                nv = str(val)
                if nv != self._bg:
                    self._bg = nv
                    draw = True
            elif key == "fg":
                nv = str(val)
                if nv != self._fg:
                    self._fg = nv
                    draw = True
            elif key == "icon":
                nv = None if val in (None, "") else str(val)
                if nv != self._icon:
                    self._icon = nv
                    layout = True
            elif key == "command":
                self._command = val
            elif key == "width":
                nv = None if val is None else int(val)
                if nv != self._width:
                    self._width = nv
                    layout = True
            elif key == "height":
                nv = None if val is None else int(val)
                if nv != self._height:
                    self._height = nv
                    layout = True
            elif key == "font":
                nk = _norm_font_key(val)
                if nk != self._font_key:
                    self._font = val
                    self._font_key = nk
                    self._font_obj = _get_font_obj(val)
                    layout = True
            elif key == "radius":
                if val != self._radius:
                    self._radius = val
                    draw = True
            elif key == "hover_bg":
                if val != self._hover_bg:
                    self._hover_bg = val
                    draw = True
            elif key == "active_bg":
                if val != self._active_bg:
                    self._active_bg = val
                    draw = True
            elif key == "border":
                if val != self._border:
                    self._border = val
                    draw = True
            elif key == "hover_border":
                if val != self._hover_border:
                    self._hover_border = val
                    draw = True
            elif key == "parent_bg":
                nv = str(val)
                if nv != self._parent_bg:
                    self._parent_bg = nv
                    tk.Canvas.configure(self, bg=nv)
                    draw = True
            elif key == "padx":
                nv = int(val)
                if nv != self._padx:
                    self._padx = nv
                    layout = True
            elif key == "pady":
                nv = int(val)
                if nv != self._pady:
                    self._pady = nv
                    layout = True
            elif key == "gradient":
                nv = bool(val)
                if nv != self._gradient:
                    self._gradient = nv
                    draw = True
            elif key == "icon_size":
                nv = None if val is None else int(val)
                if nv != self._icon_size:
                    self._icon_size = nv
                    layout = True
            elif key == "icon_color":
                nv = None if val is None else str(val)
                if nv != self._icon_color:
                    self._icon_color = nv
                    draw = True
            elif key == "state":
                if self._set_state(val):
                    draw = True
            elif key == "colors":
                new_colors = _palette(val)
                if new_colors != self.colors:
                    self.colors = new_colors
                    draw = True
            else:
                canvas_opts[key] = val

        if layout:
            self._refresh_layout()
            self._draw()
        elif draw:
            self._draw()
        if canvas_opts:
            return tk.Canvas.configure(self, **canvas_opts)
        return None

    config = configure

    def cget(self, key):
        mapping = {
            "text": self._text, "bg": self._bg, "fg": self._fg, "icon": self._icon,
            "command": self._command, "width": self._width, "height": self._height,
            "font": self._font, "radius": self._radius, "hover_bg": self._hover_bg,
            "active_bg": self._active_bg, "border": self._border,
            "hover_border": self._hover_border, "parent_bg": self._parent_bg,
            "padx": self._padx, "pady": self._pady, "gradient": self._gradient,
            "icon_size": self._icon_size, "icon_color": self._icon_color,
            "state": self._state, "colors": self.colors,
        }
        if key in mapping:
            return mapping[key]
        return tk.Canvas.cget(self, key)

    def __getitem__(self, key):
        return self.cget(key)

    @property
    def text(self):
        return self._text

    @text.setter
    def text(self, value):
        self.configure(text=value)


class PillLabel(tk.Canvas):
    """Dynamic rounded badge/pill. A leading '● ' is drawn as a vector status dot."""

    def __init__(
        self, parent, text="", bg=None, fg=None, font=None, icon=None, padx=11,
        pady=5, min_width=0, height=None, radius=None, parent_bg=None,
        border=None, dot_size=None, dot_halo=True, icon_size=None,
        colors=None, **kwargs,
    ):
        p = _palette(colors)
        self.colors = p
        parent_bg = parent_bg or p["bg_panel"]
        font = ui_font(9, "bold") if font is None else font

        opts = dict(highlightthickness=0, bd=0)
        opts.update(kwargs)
        tk.Canvas.__init__(self, parent, bg=parent_bg, **opts)

        self._text = str(text or "")
        self._bg = None if bg is None else str(bg)
        self._fg = None if fg is None else str(fg)
        self._font = font
        self._font_key = _norm_font_key(font)
        self._font_obj = _get_font_obj(font)
        self._icon = None if icon in (None, "") else str(icon)
        self._padx = int(padx)
        self._pady = int(pady)
        self._min_width = int(min_width)
        self._height = None if height is None else int(height)
        self._radius = radius
        self._parent_bg = parent_bg
        self._border = None if border is None else str(border)
        self._dot_size = None if dot_size is None else int(dot_size)
        self._dot_halo = bool(dot_halo)
        self._icon_size = None if icon_size is None else int(icon_size)

        self._bullet = False
        self._display_text = self._text
        self._dot_px = 6
        self._icon_px = 14
        self._slot_w = 0
        self._gap = 0
        self._content_w = 0
        self._req_w = self._req_h = 1
        self._drawn_size = (0, 0)

        self.bind("<Configure>", self._on_configure)
        self._refresh_layout()
        self._draw()

    # -- layout -------------------------------------------------------------
    def _refresh_layout(self):
        ls = self._font_obj.metrics("linespace")
        raw = self._text
        if raw.startswith("● "):
            self._bullet = True
            self._display_text = raw[2:]
        elif raw == "●":
            self._bullet = True
            self._display_text = ""
        else:
            self._bullet = False
            self._display_text = raw

        self._dot_px = self._dot_size if self._dot_size is not None else 6
        if self._icon_size is not None:
            self._icon_px = max(8, self._icon_size)
        else:
            self._icon_px = max(12, min(18, int(round(ls * 0.82))))

        if self._bullet:
            self._slot_w = self._dot_px + 4
        elif self._icon:
            self._slot_w = self._icon_px
        else:
            self._slot_w = 0

        tw = self._font_obj.measure(self._display_text) if self._display_text else 0
        self._gap = 5 if (self._slot_w and tw) else 0
        self._content_w = self._slot_w + self._gap + tw

        req_h = self._height if self._height is not None else max(24, int(ls + 2 * self._pady))
        req_w = max(self._min_width, int(math.ceil(self._content_w + 2 * self._padx)), 1)
        self._req_w, self._req_h = req_w, req_h
        tk.Canvas.configure(self, width=req_w, height=req_h)

    def _resolve_colors(self):
        p = self.colors
        fg = self._fg or p["accent"]
        fill = self._bg or mix(p["bg_panel"], fg, 0.16)
        outline = self._border or mix(fill, fg, 0.22)
        return fg, fill, outline

    # -- drawing ------------------------------------------------------------
    def _draw(self):
        if not _alive(self):
            return
        w, h = _live_size(self, self._req_w, self._req_h)
        self._drawn_size = (w, h)
        self.delete("all")
        fg, fill, outline = self._resolve_colors()
        rad = float(self._radius) if self._radius is not None else h / 2.0
        photo = rounded_photo(w, h, rad, fill, outline=outline, outline_width=1, gradient=(lighten(fill, 0.04), fill))
        self.create_image(0, 0, anchor="nw", image=photo)

        extra = max(0.0, (w - (self._content_w + 2 * self._padx)) / 2.0)
        x = float(self._padx) + extra
        cy = h / 2.0
        if self._bullet:
            img = _dot_photo(self._dot_px, fg, halo=self._dot_halo)
            self.create_image(int(round(x + self._slot_w / 2.0)), int(round(cy)), image=img, anchor="center")
            x += self._slot_w + self._gap
        elif self._icon:
            try:
                img = icon_photo(self._icon, self._icon_px, fg)
                self.create_image(int(round(x)), int(round(cy)), image=img, anchor="w")
            except ValueError:
                pass
            x += self._slot_w + self._gap
        if self._display_text:
            self.create_text(
                int(round(x)), int(round(cy)), anchor="w", text=self._display_text,
                fill=fg, font=self._font_obj,
            )

    def _on_configure(self, event):
        if (event.width, event.height) != self._drawn_size:
            self._draw()

    # -- option handling ----------------------------------------------------
    def configure(self, cnf=None, **kw):
        if isinstance(cnf, str) and not kw:
            return self.cget(cnf)
        opts = {}
        if isinstance(cnf, dict):
            opts.update(cnf)
        elif cnf is not None:
            return tk.Canvas.configure(self, cnf, **kw)
        opts.update(kw)
        if not opts:
            return tk.Canvas.configure(self)

        layout = draw = False
        canvas_opts = {}
        for key, val in opts.items():
            if key == "text":
                nv = str(val) if val is not None else ""
                if nv != self._text:
                    self._text = nv
                    layout = True
            elif key == "bg":
                nv = None if val is None else str(val)
                if nv != self._bg:
                    self._bg = nv
                    draw = True
            elif key == "fg":
                nv = None if val is None else str(val)
                if nv != self._fg:
                    self._fg = nv
                    draw = True
            elif key == "font":
                nk = _norm_font_key(val)
                if nk != self._font_key:
                    self._font = val
                    self._font_key = nk
                    self._font_obj = _get_font_obj(val)
                    layout = True
            elif key == "icon":
                nv = None if val in (None, "") else str(val)
                if nv != self._icon:
                    self._icon = nv
                    layout = True
            elif key == "padx":
                nv = int(val)
                if nv != self._padx:
                    self._padx = nv
                    layout = True
            elif key == "pady":
                nv = int(val)
                if nv != self._pady:
                    self._pady = nv
                    layout = True
            elif key == "min_width":
                nv = int(val)
                if nv != self._min_width:
                    self._min_width = nv
                    layout = True
            elif key == "height":
                nv = None if val is None else int(val)
                if nv != self._height:
                    self._height = nv
                    layout = True
            elif key == "radius":
                if val != self._radius:
                    self._radius = val
                    draw = True
            elif key == "parent_bg":
                nv = str(val)
                if nv != self._parent_bg:
                    self._parent_bg = nv
                    tk.Canvas.configure(self, bg=nv)
                    draw = True
            elif key == "border":
                nv = None if val is None else str(val)
                if nv != self._border:
                    self._border = nv
                    draw = True
            elif key == "dot_size":
                nv = None if val is None else int(val)
                if nv != self._dot_size:
                    self._dot_size = nv
                    layout = True
            elif key == "dot_halo":
                nv = bool(val)
                if nv != self._dot_halo:
                    self._dot_halo = nv
                    layout = True
            elif key == "icon_size":
                nv = None if val is None else int(val)
                if nv != self._icon_size:
                    self._icon_size = nv
                    layout = True
            elif key == "colors":
                new_colors = _palette(val)
                if new_colors != self.colors:
                    self.colors = new_colors
                    draw = True
            else:
                canvas_opts[key] = val

        if layout:
            self._refresh_layout()
            self._draw()
        elif draw:
            self._draw()
        if canvas_opts:
            return tk.Canvas.configure(self, **canvas_opts)
        return None

    config = configure

    def cget(self, key):
        mapping = {
            "text": self._text, "bg": self._bg, "fg": self._fg, "font": self._font,
            "icon": self._icon, "padx": self._padx, "pady": self._pady,
            "min_width": self._min_width, "height": self._height,
            "radius": self._radius, "parent_bg": self._parent_bg,
            "border": self._border, "dot_size": self._dot_size,
            "dot_halo": self._dot_halo, "icon_size": self._icon_size,
            "colors": self.colors,
        }
        if key in mapping:
            return mapping[key]
        return tk.Canvas.cget(self, key)

    def __getitem__(self, key):
        return self.cget(key)

    @property
    def text(self):
        return self._text

    @text.setter
    def text(self, value):
        self.configure(text=value)

    def get_text(self):
        return self._text


class Dropdown(tk.Canvas):
    """Dark pill combobox replacement backed by tk.StringVar and a styled tk.Menu."""

    def __init__(
        self, parent, textvariable=None, values=(), width=132, height=32,
        font=None, colors=None, parent_bg=None, command=None, state="readonly",
        bg=None, fg=None, **kwargs,
    ):
        p = _palette(colors)
        self.colors = p
        parent_bg = parent_bg or p["bg_panel"]
        opts = dict(highlightthickness=0, bd=0, takefocus=1)
        opts.update(kwargs)
        tk.Canvas.__init__(self, parent, bg=parent_bg, **opts)

        self._font = ui_font(10) if font is None else font
        self._font_key = _norm_font_key(self._font)
        self._font_obj = _get_font_obj(self._font)
        self._values = [str(v) for v in (values or ())]
        self._width = int(width)
        self._height = int(height)
        self._bg = None if bg is None else str(bg)
        self._fg = None if fg is None else str(fg)
        self._parent_bg = parent_bg
        self._command = command
        self._state = "disabled" if str(state) == "disabled" else "readonly"
        self._hover = False
        self._open = False
        self._focused = False
        self._drawn_size = (0, 0)
        self._req_w, self._req_h = int(width), int(height)
        self._menu = None

        if textvariable is None:
            initial = self._values[0] if self._values else ""
            self._var = tk.StringVar(master=self, value=initial)
        else:
            self._var = textvariable
        self._trace_id = self._var.trace_add("write", self._on_var_write)

        self._bind_events()
        self._refresh_layout()
        self._draw()

    # -- public API ---------------------------------------------------------
    def get(self):
        return self._var.get()

    def set(self, value):
        self._var.set(str(value))

    def current(self, index=None):
        if index is None:
            try:
                val = self._var.get()
                return self._values.index(val)
            except ValueError:
                return -1
        if self._values:
            index = max(0, min(len(self._values) - 1, int(index)))
            self.set(self._values[index])
        return None

    # -- layout / variable --------------------------------------------------
    def _refresh_layout(self):
        tk.Canvas.configure(self, width=self._req_w, height=self._req_h)
        try:
            tk.Canvas.configure(self, cursor="" if self._state == "disabled" else "hand2")
        except tk.TclError:
            pass

    def _on_var_write(self, *_args):
        if _alive(self):
            self._draw()

    def _detach_trace(self):
        if self._trace_id is not None and self._var is not None:
            try:
                self._var.trace_remove("write", self._trace_id)
            except (tk.TclError, ValueError):
                pass
        self._trace_id = None

    def _set_variable(self, var):
        self._detach_trace()
        self._var = var if var is not None else tk.StringVar(master=self, value="")
        self._trace_id = self._var.trace_add("write", self._on_var_write)

    # -- menu ---------------------------------------------------------------
    def _build_menu(self):
        p = self.colors
        if self._menu is None or not _alive(self._menu):
            self._menu = tk.Menu(
                self, tearoff=0, bg=p["bg_card"], fg=p["text_main"],
                activebackground=p["accent"], activeforeground="#ffffff",
                disabledforeground=p["text_muted"], bd=0, relief="flat",
                activeborderwidth=0, font=self._font_obj, selectcolor=p["accent2"],
            )
            self._menu.bind("<Unmap>", self._on_menu_unmap)
        else:
            self._menu.delete(0, "end")
            self._menu.configure(font=self._font_obj)
        for value in self._values:
            self._menu.add_command(label="  " + value + "  ", command=lambda v=value: self._choose(v))

    def _open_menu(self):
        if self._state == "disabled" or self._open or not self._values:
            return
        self._build_menu()
        try:
            self.focus_set()
        except tk.TclError:
            pass
        self._open = True
        self._draw()
        x = self.winfo_rootx()
        y = self.winfo_rooty() + self.winfo_height() + 3
        try:
            self._menu.tk_popup(x, y)
        finally:
            try:
                self._menu.grab_release()
            except tk.TclError:
                pass

    def _on_menu_unmap(self, _event=None):
        restore_focus = False
        try:
            restore_focus = self._menu is not None and self.focus_get() is self._menu
        except (tk.TclError, KeyError):
            pass
        if self._open:
            self._open = False
            if _alive(self):
                self._draw()
        if restore_focus and _alive(self):
            try:
                self.focus_set()
            except tk.TclError:
                pass

    def _choose(self, value):
        self._open = False
        if str(self._var.get()) != value:
            self._var.set(value)  # trace redraws
        elif _alive(self):
            self._draw()
        if not _alive(self):
            return
        try:
            self.event_generate("<<ComboboxSelected>>")
        except tk.TclError:
            pass
        if callable(self._command):
            self._command()

    # -- drawing ------------------------------------------------------------
    def _draw(self):
        if not _alive(self):
            return
        w, h = _live_size(self, self._req_w, self._req_h)
        self._drawn_size = (w, h)
        self.delete("all")
        p = self.colors
        disabled = self._state == "disabled"
        bg = self._bg or p["bg_card"]
        fg = self._fg or p["text_main"]

        if disabled:
            top, bot = bg, darken(bg, 0.02)
            border = p["border"]
            text_fg = p["text_muted"]
            chev_fg = p["text_muted"]
        else:
            active = self._hover or self._open
            if active:
                top, bot = lighten(bg, 0.09), lighten(bg, 0.02)
            else:
                top, bot = lighten(bg, 0.035), bg
            if self._open or self._hover:
                border = p["accent"]
            else:
                border = p["border_hi"]
            text_fg = fg
            chev_fg = p["text_main"] if active else p["text_dim"]

        rad = h / 2.0
        field = rounded_photo(w, h, rad, bg, outline=border, outline_width=1, gradient=(top, bot))
        self.create_image(0, 0, anchor="nw", image=field)

        if self._focused and not disabled and w >= 12 and h >= 12:
            ring = rounded_photo(
                w - 4, h - 4, max(0.0, (h - 4) / 2.0), None,
                outline=p["accent2"], outline_width=1.2,
            )
            self.create_image(2, 2, anchor="nw", image=ring)

        pad_x = max(10, int(round(h * 0.41)))
        pad_r = 10
        chev_px = max(10, min(16, int(round(h * 0.44))))
        cy = h / 2.0
        avail = w - pad_x - pad_r - chev_px - 8
        value = str(self._var.get())
        shown = _truncate_text(self._font_obj, value, avail)
        if shown:
            self.create_text(
                int(round(pad_x)), int(round(cy)), anchor="w", text=shown,
                fill=text_fg, font=self._font_obj,
            )
        try:
            chev = icon_photo("chevron-down", chev_px, chev_fg)
            self.create_image(int(round(w - pad_r)), int(round(cy)), anchor="e", image=chev)
        except ValueError:
            pass

    # -- events -------------------------------------------------------------
    def _bind_events(self):
        self.bind("<Configure>", self._on_configure)
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)
        self.bind("<ButtonPress-1>", self._on_click)
        self.bind("<FocusIn>", self._on_focus_in)
        self.bind("<FocusOut>", self._on_focus_out)
        for seq in ("<Return>", "<space>", "<Down>", "<Up>"):
            self.bind(seq, self._on_key_open)
        self.bind("<Destroy>", self._on_destroy)

    def _on_configure(self, event):
        if (event.width, event.height) != self._drawn_size:
            self._draw()

    def _on_enter(self, _event):
        if not self._hover:
            self._hover = True
            if self._state != "disabled":
                self._draw()

    def _on_leave(self, _event):
        if self._hover:
            self._hover = False
            if self._state != "disabled":
                self._draw()

    def _on_click(self, _event):
        if self._state == "disabled":
            return "break"
        self._open_menu()
        return "break"

    def _on_key_open(self, _event):
        if self._state != "disabled":
            self._open_menu()
        return "break"

    def _on_focus_in(self, _event):
        if not self._focused:
            self._focused = True
            self._draw()

    def _on_focus_out(self, _event):
        if self._focused:
            self._focused = False
            self._draw()

    def _on_destroy(self, event):
        if event.widget is self:
            self._detach_trace()

    # -- option handling ----------------------------------------------------
    def configure(self, cnf=None, **kw):
        if isinstance(cnf, str) and not kw:
            return self.cget(cnf)
        opts = {}
        if isinstance(cnf, dict):
            opts.update(cnf)
        elif cnf is not None:
            return tk.Canvas.configure(self, cnf, **kw)
        opts.update(kw)
        if not opts:
            return tk.Canvas.configure(self)

        layout = draw = False
        canvas_opts = {}
        for key, val in opts.items():
            if key == "values":
                nv = [str(v) for v in (val or ())]
                if nv != self._values:
                    self._values = nv
            elif key == "width":
                nv = int(val)
                if nv != self._req_w:
                    self._req_w = nv
                    layout = True
            elif key == "height":
                nv = int(val)
                if nv != self._req_h:
                    self._req_h = nv
                    layout = True
            elif key == "font":
                nk = _norm_font_key(val)
                if nk != self._font_key:
                    self._font = val
                    self._font_key = nk
                    self._font_obj = _get_font_obj(val)
                    if self._menu is not None and _alive(self._menu):
                        self._menu.configure(font=self._font_obj)
                    draw = True
            elif key == "state":
                nv = "disabled" if str(val) == "disabled" else "readonly"
                if nv != self._state:
                    self._state = nv
                    if nv == "disabled" and self._open:
                        try:
                            self._menu.unpost()
                        except (tk.TclError, AttributeError):
                            pass
                        self._open = False
                    layout = True
                    draw = True
            elif key == "textvariable":
                if val is not self._var:
                    self._set_variable(val)
                    draw = True
            elif key == "command":
                self._command = val
            elif key == "bg":
                nv = None if val is None else str(val)
                if nv != self._bg:
                    self._bg = nv
                    draw = True
            elif key == "fg":
                nv = None if val is None else str(val)
                if nv != self._fg:
                    self._fg = nv
                    draw = True
            elif key == "parent_bg":
                nv = str(val)
                if nv != self._parent_bg:
                    self._parent_bg = nv
                    tk.Canvas.configure(self, bg=nv)
                    draw = True
            elif key == "colors":
                new_colors = _palette(val)
                if new_colors != self.colors:
                    self.colors = new_colors
                    draw = True
            else:
                canvas_opts[key] = val

        if layout:
            self._refresh_layout()
        if layout or draw:
            self._draw()
        if canvas_opts:
            return tk.Canvas.configure(self, **canvas_opts)
        return None

    config = configure

    def cget(self, key):
        mapping = {
            "values": list(self._values), "width": self._req_w, "height": self._req_h,
            "font": self._font, "state": self._state, "textvariable": self._var,
            "command": self._command, "bg": self._bg, "fg": self._fg,
            "parent_bg": self._parent_bg, "colors": self.colors,
        }
        if key in mapping:
            return mapping[key]
        return tk.Canvas.cget(self, key)

    def __getitem__(self, key):
        return self.cget(key)


class ModernSlider(tk.Canvas):
    """Sleek horizontal slider with rounded track, gradient fill and halo thumb."""

    def __init__(
        self, parent, from_=0.0, to=1.0, resolution=0.01, variable=None,
        command=None, height=26, colors=None, parent_bg=None, length=320, **kwargs,
    ):
        p = _palette(colors)
        self.colors = p
        parent_bg = parent_bg or p["bg_panel"]
        self._min = float(from_)
        self._max = float(to)
        if self._max < self._min:
            self._min, self._max = self._max, self._min
        try:
            self._res = abs(float(resolution)) if resolution not in (None, "") else 0.0
        except (TypeError, ValueError):
            self._res = 0.0
        self._decimals = max(
            self._decimal_places(self._res),
            self._decimal_places(self._min),
            self._decimal_places(self._max),
        )
        self._command = command

        self._req_w = max(20, int(length))
        self._req_h = max(8, int(height))
        opts = dict(highlightthickness=0, bd=0, takefocus=1)
        opts.update(kwargs)
        tk.Canvas.__init__(self, parent, width=self._req_w, height=self._req_h, bg=parent_bg, **opts)

        self._var = variable if variable is not None else tk.DoubleVar(master=self, value=self._min)
        self._hover = False
        self._dragging = False
        self._focused = False
        self._drawn_size = (0, 0)
        self._draw_w = self._req_w
        self._draw_h = self._req_h

        self._trace_id = self._var.trace_add("write", self._on_var_write)
        self._bind_events()
        self._draw()

    # -- numeric helpers ----------------------------------------------------
    @staticmethod
    def _decimal_places(value):
        try:
            s = f"{abs(float(value)):.12f}".rstrip("0")
        except (TypeError, ValueError):
            return 0
        return len(s.split(".")[1]) if "." in s else 0

    def _quantize(self, value):
        v = max(self._min, min(self._max, float(value)))
        if self._res > 0:
            span = self._max - self._min
            max_steps = max(0, int(math.floor(span / self._res + 1e-9)))
            steps = int(round((v - self._min) / self._res))
            steps = max(0, min(max_steps, steps))
            v = self._min + steps * self._res
        v = round(v, min(12, self._decimals))
        return 0.0 if abs(v) < 1e-12 else v

    def _get_var_float(self):
        try:
            return float(self._var.get())
        except (tk.TclError, TypeError, ValueError):
            return None

    def _fraction(self, value):
        if value is None:
            value = self._min
        span = self._max - self._min
        if span <= 0:
            return 0.0
        return max(0.0, min(1.0, (float(value) - self._min) / span))

    def _track_span(self, w):
        pad = 13.0 if w >= 34 else max(4.0, w / 2.0 - 1.0)
        x0 = pad
        x1 = max(x0 + 1.0, w - pad)
        return x0, x1

    # -- public API ---------------------------------------------------------
    def get(self):
        val = self._get_var_float()
        return self._min if val is None else val

    def set(self, value):
        self._var.set(self._quantize(value))

    # -- variable / command -------------------------------------------------
    def _on_var_write(self, *_args):
        if _alive(self):
            self._draw()

    def _set_var_and_notify(self, value, notify=True):
        value = self._quantize(value)
        old = self._get_var_float()
        changed = old is None or abs(old - value) > 1e-12
        if changed:
            self._var.set(value)  # trace redraws; no command from trace
        elif _alive(self):
            self._draw()
        if notify and changed and callable(self._command):
            self._command(str(value))

    # -- drawing ------------------------------------------------------------
    def _draw(self):
        if not _alive(self):
            return
        w, h = _live_size(self, self._req_w, self._req_h)
        self._drawn_size = (w, h)
        self._draw_w, self._draw_h = w, h
        self.delete("all")
        p = self.colors
        cy = h / 2.0
        track_h = 6
        x0, x1 = self._track_span(w)
        track_w = max(1, int(round(x1 - x0)))
        x0i = int(round(x0))
        ty = int(round(cy - track_h / 2.0))

        track = rounded_photo(
            track_w, track_h, track_h / 2.0, p["bg_card"],
            outline=p["border"], outline_width=1,
            gradient=(darken(p["bg_card"], 0.12), p["bg_card"]),
        )
        self.create_image(x0i, ty, anchor="nw", image=track)

        val = self._get_var_float()
        frac = self._fraction(val)
        cx = x0 + frac * (x1 - x0)
        if frac > 0.0001:
            span_px = int(round(cx - x0 + track_h / 2.0))
            fill_w = max(1, min(track_w, max(track_h, span_px)))
            fill_img = rounded_photo(
                fill_w, track_h, track_h / 2.0, p["accent"],
                gradient=(lighten(p["accent"], 0.20), p["accent"]),
            )
            self.create_image(x0i, ty, anchor="nw", image=fill_img)

        if self._dragging:
            glow = 0.30
        elif self._hover:
            glow = 0.22
        elif self._focused:
            glow = 0.16
        else:
            glow = 0.10
        thumb = _slider_thumb_photo(p["accent"], glow)
        self.create_image(cx, cy, anchor="center", image=thumb)

        if self._focused and w >= 10 and h >= 10:
            ring = rounded_photo(
                w - 2, h - 2, max(0.0, (h - 2) / 2.0), None,
                outline=p["accent2"], outline_width=1.2,
            )
            self.create_image(1, 1, anchor="nw", image=ring)

    # -- events -------------------------------------------------------------
    def _bind_events(self):
        self.bind("<Configure>", self._on_configure)
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)
        self.bind("<ButtonPress-1>", self._on_press)
        self.bind("<B1-Motion>", self._on_motion)
        self.bind("<ButtonRelease-1>", self._on_release)
        self.bind("<FocusIn>", self._on_focus_in)
        self.bind("<FocusOut>", self._on_focus_out)
        self.bind("<Left>", lambda e: self._on_key_step(e, -1))
        self.bind("<Down>", lambda e: self._on_key_step(e, -1))
        self.bind("<Right>", lambda e: self._on_key_step(e, 1))
        self.bind("<Up>", lambda e: self._on_key_step(e, 1))
        self.bind("<Home>", lambda e: self._on_key_absolute(e, self._min))
        self.bind("<End>", lambda e: self._on_key_absolute(e, self._max))
        self.bind("<Destroy>", self._on_destroy)

    def _on_configure(self, event):
        if (event.width, event.height) != self._drawn_size:
            self._draw()

    def _on_enter(self, _event):
        if not self._hover:
            self._hover = True
            self._draw()

    def _on_leave(self, _event):
        if self._hover:
            self._hover = False
            self._draw()

    def _apply_x(self, x, notify=True):
        x0, x1 = self._track_span(self._draw_w)
        if x1 <= x0:
            return
        frac = (min(max(float(x), x0), x1) - x0) / (x1 - x0)
        self._set_var_and_notify(self._min + frac * (self._max - self._min), notify=notify)

    def _on_press(self, event):
        try:
            self.focus_set()
        except tk.TclError:
            pass
        self._hover = True
        self._dragging = True
        self._apply_x(event.x, notify=True)
        self._draw()
        return "break"

    def _on_motion(self, event):
        if self._dragging:
            self._apply_x(event.x, notify=True)
        return "break"

    def _on_release(self, event):
        if self._dragging:
            self._dragging = False
            self._apply_x(event.x, notify=True)
            self._draw()
        return "break"

    def _on_focus_in(self, _event):
        self._focused = True
        self._draw()

    def _on_focus_out(self, _event):
        self._focused = False
        self._dragging = False
        self._draw()

    def _on_key_step(self, event, direction):
        cur = self._get_var_float()
        if cur is None:
            cur = self._min
        step = self._res if self._res > 0 else max((self._max - self._min) / 100.0, 1e-9)
        if getattr(event, "state", 0) & 0x0001:  # Shift = coarse step
            step *= 5
        self._set_var_and_notify(cur + direction * step, notify=True)
        return "break"

    def _on_key_absolute(self, _event, value):
        self._set_var_and_notify(value, notify=True)
        return "break"

    def _on_destroy(self, event):
        if event.widget is self and self._trace_id is not None:
            try:
                self._var.trace_remove("write", self._trace_id)
            except (tk.TclError, ValueError):
                pass
            self._trace_id = None


class ToggleRow(tk.Frame):
    """Setting row: label on the left, animated pill switch on the right."""

    def __init__(
        self, parent, text="", variable=None, command=None, font=None,
        colors=None, parent_bg=None, padx=10, pady=6, **kwargs,
    ):
        p = _palette(colors)
        self.colors = p
        parent_bg = parent_bg or p["bg_panel"]
        opts = dict(bg=parent_bg, highlightthickness=0, bd=0)
        opts.update(kwargs)
        tk.Frame.__init__(self, parent, **opts)

        self._var = variable if variable is not None else tk.BooleanVar(master=self, value=False)
        self._command = command
        font = ui_font(10) if font is None else font
        self._parent_bg = parent_bg
        self._focused = False
        self._anim_job = None
        self._anim_step = 0
        self._anim_steps = 10
        self._target = 1.0 if bool(self._var.get()) else 0.0
        self._pos = self._target
        self._anim_start = self._pos

        self.label = tk.Label(
            self, text=str(text or ""), bg=parent_bg, fg=p["text_main"],
            font=font, anchor="w", cursor="hand2", bd=0,
        )
        self.label.pack(side="left", fill="x", expand=True, padx=(int(padx), 8), pady=int(pady))
        self.label.bind("<Button-1>", self._on_label_click)

        self.switch = tk.Canvas(
            self, width=46, height=26, bg=parent_bg, highlightthickness=0,
            bd=0, takefocus=1, cursor="hand2",
        )
        self.switch.pack(side="right", padx=(0, int(padx)), pady=int(pady))
        self.switch.bind("<Button-1>", self._on_switch_click)
        self.switch.bind("<Return>", self._on_key_toggle)
        self.switch.bind("<space>", self._on_key_toggle)
        self.switch.bind("<FocusIn>", self._on_focus_in)
        self.switch.bind("<FocusOut>", self._on_focus_out)

        self._trace_id = self._var.trace_add("write", self._on_var_write)
        self.bind("<Destroy>", self._on_destroy)
        self._draw()

    # -- public API ---------------------------------------------------------
    def get(self):
        return bool(self._var.get())

    def set(self, value):
        self._var.set(bool(value))

    def toggle(self):
        self._toggle()

    def set_text(self, text):
        self.label.configure(text=str(text))

    # -- animation / trace --------------------------------------------------
    def _on_var_write(self, *_args):
        target = 1.0 if bool(self._var.get()) else 0.0
        self._animate_to(target)

    def _cancel_anim(self):
        if self._anim_job is not None:
            try:
                self.after_cancel(self._anim_job)
            except tk.TclError:
                pass
            self._anim_job = None

    def _animate_to(self, target):
        self._target = target
        self._cancel_anim()
        if not _alive(self):
            self._pos = target
            return
        if abs(self._pos - target) < 0.001:
            self._pos = target
            self._draw()
            return
        self._anim_start = self._pos
        self._anim_step = 0
        self._anim_job = self.after(12, self._tick)

    def _tick(self):
        self._anim_job = None
        if not _alive(self):
            return
        self._anim_step += 1
        t = min(1.0, self._anim_step / float(self._anim_steps))
        ease = 1.0 - (1.0 - t) ** 3
        self._pos = self._anim_start + (self._target - self._anim_start) * ease
        if t >= 1.0:
            self._pos = self._target
        else:
            self._anim_job = self.after(14, self._tick)
        self._draw()

    # -- events -------------------------------------------------------------
    def _toggle(self):
        self._var.set(not bool(self._var.get()))
        if callable(self._command):
            self._command()

    def _on_label_click(self, _event):
        self._toggle()
        return "break"

    def _on_switch_click(self, _event):
        try:
            self.switch.focus_set()
        except tk.TclError:
            pass
        self._toggle()
        return "break"

    def _on_key_toggle(self, _event):
        self._toggle()
        return "break"

    def _on_focus_in(self, _event):
        self._focused = True
        self._draw()

    def _on_focus_out(self, _event):
        self._focused = False
        self._draw()

    # -- drawing ------------------------------------------------------------
    def _draw(self):
        if not _alive(self.switch):
            return
        p = self.colors
        c = self.switch
        c.delete("all")
        on = max(0.0, min(1.0, float(self._pos)))
        fill = mix(p["bg_card_hi"], p["accent"], on)
        border = mix(p["border_hi"], lighten(p["accent"], 0.26), on)
        track = rounded_photo(
            46, 26, 13, fill, outline=border, outline_width=1,
            gradient=(lighten(fill, 0.08), darken(fill, 0.08)),
        )
        c.create_image(0, 0, anchor="nw", image=track)
        cx = 14.0 + 18.0 * on
        c.create_image(cx, 13.0, anchor="center", image=_switch_knob_photo())
        if self._focused:
            ring = rounded_photo(44, 24, 12, None, outline=p["accent2"], outline_width=1.2)
            c.create_image(1, 1, anchor="nw", image=ring)

    def _on_destroy(self, event):
        if event.widget is not self:
            return
        self._cancel_anim()
        if getattr(self, "_trace_id", None) is not None:
            try:
                self._var.trace_remove("write", self._trace_id)
            except (tk.TclError, ValueError):
                pass
            self._trace_id = None


class SegmentedTabs(tk.Frame):
    """Segmented-tab container replacing ttk.Notebook (pages live in .content)."""

    def __init__(
        self, parent, colors=None, font=None, parent_bg=None, height=38,
        content_bg=None, **kwargs,
    ):
        p = _palette(colors)
        self.colors = p
        parent_bg = parent_bg or p["bg_panel"]
        opts = dict(bg=parent_bg, highlightthickness=0, bd=0)
        opts.update(kwargs)
        tk.Frame.__init__(self, parent, **opts)

        self._bar_height = max(24, int(height))
        self._font = ui_font(9, "bold") if font is None else font
        self._font_key = _norm_font_key(self._font)
        self._font_obj = _get_font_obj(self._font)
        self._pages = []
        self._selected = 0
        self._hover = -1
        self._focused = False
        self._bar_w = 0
        self._drawn_w = 0

        self._bar = tk.Canvas(
            self, height=self._bar_height, bg=parent_bg, highlightthickness=0,
            bd=0, takefocus=1, cursor="hand2",
        )
        self._bar.pack(side="top", fill="x")
        self.content = tk.Frame(
            self, bg=content_bg or p["bg_panel"], highlightthickness=0, bd=0,
        )
        self.content.pack(side="top", fill="both", expand=True)

        self._bar.bind("<Configure>", self._on_bar_configure)
        self._bar.bind("<Button-1>", self._on_click)
        self._bar.bind("<Motion>", self._on_motion)
        self._bar.bind("<Leave>", self._on_leave)
        self._bar.bind("<FocusIn>", self._on_focus_in)
        self._bar.bind("<FocusOut>", self._on_focus_out)
        self._bar.bind("<Left>", lambda _e: self._key_move(-1))
        self._bar.bind("<Right>", lambda _e: self._key_move(1))

        self._draw_bar()

    # -- public API ---------------------------------------------------------
    @property
    def current_index(self):
        return self._selected

    @current_index.setter
    def current_index(self, index):
        self.select(index)

    def add(self, frame, text, icon=None):
        self._pages.append({"frame": frame, "text": str(text or ""), "icon": icon or None})
        idx = len(self._pages) - 1
        if idx == self._selected:
            if not frame.winfo_manager():
                frame.pack(fill="both", expand=True)
        elif frame.winfo_manager():
            frame.pack_forget()
        self._draw_bar()
        return idx

    def select(self, index=None):
        if index is None:
            return self._selected
        if not self._pages:
            return self._selected
        index = max(0, min(len(self._pages) - 1, int(index)))
        self._selected = index
        for i, entry in enumerate(self._pages):
            page = entry["frame"]
            if i == index:
                if not page.winfo_manager():
                    page.pack(fill="both", expand=True)
            elif page.winfo_manager():
                page.pack_forget()
        if _alive(self._bar):
            self._draw_bar()
        return self._selected

    # -- geometry -----------------------------------------------------------
    def _bar_width(self):
        try:
            if self._bar.winfo_ismapped() and self._bar.winfo_width() > 1:
                return int(self._bar.winfo_width())
        except tk.TclError:
            pass
        return int(self._bar_w or 320)

    def _edges(self, w, n):
        inner_x = 4
        inner_w = max(1, int(w) - 8)
        return [inner_x + int(round(inner_w * k / float(n))) for k in range(n + 1)]

    def _hit_test(self, x):
        n = len(self._pages)
        if n == 0:
            return -1
        w = self._drawn_w or self._bar_width()
        edges = self._edges(w, n)
        for i in range(n):
            if edges[i] <= x < edges[i + 1] or (i == n - 1 and x == edges[i + 1]):
                return i
        return -1

    # -- events -------------------------------------------------------------
    def _on_bar_configure(self, event):
        self._bar_w = event.width
        if event.width != self._drawn_w:
            self._draw_bar()

    def _on_motion(self, event):
        idx = self._hit_test(event.x)
        if idx != self._hover:
            self._hover = idx
            self._draw_bar()

    def _on_leave(self, _event):
        if self._hover != -1:
            self._hover = -1
            self._draw_bar()

    def _on_click(self, event):
        idx = self._hit_test(event.x)
        try:
            self._bar.focus_set()
        except tk.TclError:
            pass
        if idx >= 0 and idx != self._selected:
            self.select(idx)
        return "break"

    def _key_move(self, direction):
        if self._pages:
            self.select(self._selected + direction)
        return "break"

    def _on_focus_in(self, _event):
        self._focused = True
        self._draw_bar()

    def _on_focus_out(self, _event):
        self._focused = False
        self._draw_bar()

    # -- drawing ------------------------------------------------------------
    def _draw_bar(self):
        if not _alive(self._bar):
            return
        c = self._bar
        p = self.colors
        W = self._bar_width()
        H = self._bar_height
        self._drawn_w = W
        c.delete("all")
        if W < 6 or H < 8:
            return

        track_w, track_h = W - 2, H - 2
        r_track = min(12.0, track_h / 2.0)
        track_outline = p["accent2"] if self._focused else p["border"]
        track = rounded_photo(
            track_w, track_h, r_track, p["bg_card"], outline=track_outline,
            outline_width=1.2 if self._focused else 1,
            gradient=(darken(p["bg_card"], 0.08), p["bg_card"]),
        )
        c.create_image(1, 1, anchor="nw", image=track)

        n = len(self._pages)
        if n == 0:
            return

        inner_y = 4
        inner_h = max(4, H - 8)
        edges = self._edges(W, n)
        r_pill = min(9.0, inner_h / 2.0)
        ls = self._font_obj.metrics("linespace")
        icon_px = max(12, min(16, int(round(ls * 0.86))))
        gap_icon = 5

        for i, entry in enumerate(self._pages):
            x0, x1 = edges[i], edges[i + 1]
            seg_w = x1 - x0
            if seg_w < 4:
                continue
            rx = x0 + 1
            rw = max(1, seg_w - 2)
            selected = i == self._selected
            hovered = (i == self._hover) and not selected

            if selected:
                pill = rounded_photo(
                    rw, inner_h, r_pill, p["accent"],
                    outline=lighten(p["accent"], 0.28), outline_width=1,
                    gradient=(lighten(p["accent"], 0.14), darken(p["accent"], 0.05)),
                )
                c.create_image(rx, inner_y, anchor="nw", image=pill)
                fg = "#ffffff"
            elif hovered:
                pill = rounded_photo(
                    rw, inner_h, r_pill, p["bg_hover"],
                    gradient=(lighten(p["bg_hover"], 0.04), p["bg_hover"]),
                )
                c.create_image(rx, inner_y, anchor="nw", image=pill)
                fg = p["text_main"]
            else:
                fg = p["text_dim"]

            cx = (x0 + x1) / 2.0
            cy = H / 2.0
            text = entry["text"]
            ip = None
            if entry["icon"]:
                try:
                    ip = icon_photo(entry["icon"], icon_px, fg)
                except ValueError:
                    ip = None
            iw = icon_px if ip is not None else 0
            max_text_w = max(8, rw - 12 - (iw + gap_icon if iw else 0))
            shown = _truncate_text(self._font_obj, text, max_text_w) if text else ""
            tw = self._font_obj.measure(shown) if shown else 0
            gap = gap_icon if (iw and tw) else 0
            total = iw + gap + tw
            start_x = cx - total / 2.0
            if ip is not None:
                c.create_image(int(round(start_x)), int(round(cy)), anchor="w", image=ip)
            if shown:
                c.create_text(
                    int(round(start_x + iw + gap)), int(round(cy)), anchor="w",
                    text=shown, fill=fg, font=self._font_obj,
                )


class RoundedPanel(tk.Canvas):
    """AA rounded panel with an inner tk.Frame (.inner) hosted in a canvas window."""

    def __init__(
        self, parent, fill=None, border=None, radius=18, padding=14,
        parent_bg=None, width=None, height=None, gradient=None, colors=None,
        inner_bg=None, **kwargs,
    ):
        p = _palette(colors)
        self.colors = p
        parent_bg = parent_bg or p["bg_main"]
        fill = p["bg_card"] if fill is None else fill
        border = p["border"] if border is None else border
        self._fill = fill
        self._border = border
        self._radius = radius
        self._padding = int(padding)
        self._gradient = tuple(gradient) if gradient is not None else None
        self._parent_bg = parent_bg
        self._req_w = max(2, int(width)) if width is not None else 360
        self._req_h = max(2, int(height)) if height is not None else 140

        opts = dict(bg=parent_bg, highlightthickness=0, bd=0)
        opts.update(kwargs)
        tk.Canvas.__init__(self, parent, width=self._req_w, height=self._req_h, **opts)

        if inner_bg is None:
            if self._gradient is not None:
                g0 = self._gradient[0]
                g1 = self._gradient[1] if len(self._gradient) > 1 else g0
                inner_bg = mix(g0, g1, 0.55)
            else:
                inner_bg = fill
        self.inner_bg = inner_bg
        self.inner = tk.Frame(self, bg=inner_bg, highlightthickness=0, bd=0)

        self._bg_item = self.create_image(0, 0, anchor="nw")
        self._win_item = self.create_window(
            self._padding, self._padding, window=self.inner, anchor="nw",
            width=max(1, self._req_w - 2 * self._padding),
            height=max(1, self._req_h - 2 * self._padding),
        )
        self.tag_lower(self._bg_item)
        self._bg_photo = None
        self._idle_job = None
        self._pending_size = None
        self._drawn_size = (0, 0)

        self.bind("<Configure>", self._on_configure)
        self.bind("<Destroy>", self._on_destroy)
        self._apply_size(self._req_w, self._req_h)

    def _on_configure(self, event):
        if event.widget is not self:
            return
        self._pending_size = (event.width, event.height)
        if self._idle_job is None and _alive(self):
            self._idle_job = self.after_idle(self._apply_pending)

    def _apply_pending(self):
        self._idle_job = None
        if not _alive(self):
            return
        size = self._pending_size
        self._pending_size = None
        if not size:
            return
        w, h = size
        if w > 2 and h > 2 and (w, h) != self._drawn_size:
            self._apply_size(w, h)

    def _apply_size(self, w, h):
        if not _alive(self):
            return
        w, h = max(2, int(w)), max(2, int(h))
        self._drawn_size = (w, h)
        key = _rounded_cache_key(w, h, self._radius, self._fill, self._border, 1, self._gradient)
        was_cached = key in _PHOTO_CACHE
        photo = rounded_photo(
            w, h, self._radius, self._fill, outline=self._border,
            outline_width=1, gradient=self._gradient,
        )
        # Keep only the current panel bitmap alive on the widget itself so
        # continuous window resizing does not grow _PHOTO_CACHE unbounded.
        if not was_cached:
            _PHOTO_CACHE.pop(key, None)
        self._bg_photo = photo
        self.itemconfigure(self._bg_item, image=photo)
        pad = self._padding
        self.coords(self._win_item, pad, pad)
        self.itemconfigure(
            self._win_item,
            width=max(1, w - 2 * pad),
            height=max(1, h - 2 * pad),
        )

    def _on_destroy(self, event):
        if event.widget is self and self._idle_job is not None:
            try:
                self.after_cancel(self._idle_job)
            except tk.TclError:
                pass
            self._idle_job = None


class GradientBar(tk.Canvas):
    """Thin multi-stop horizontal gradient accent bar (redraws on Configure)."""

    def __init__(
        self, parent, colors=None, height=3, radius=None, parent_bg=None,
        width=300, stops=None, **kwargs,
    ):
        p = _palette(colors if isinstance(colors, dict) else None)
        self.colors = p
        default_stops = [p["accent"], p["violet"], p["accent2"]]
        if stops is not None:
            seq = list(stops)
        elif colors is None:
            seq = default_stops
        elif isinstance(colors, dict):
            seq = default_stops
        elif isinstance(colors, str):
            seq = [colors]
        else:
            seq = list(colors)
        self._stops = [str(c) for c in seq] if seq else default_stops
        parent_bg = parent_bg or p["bg_main"]
        self._height = max(1, int(height))
        self._radius = self._height / 2.0 if radius is None else float(radius)
        self._req_w = max(1, int(width))
        opts = dict(bg=parent_bg, highlightthickness=0, bd=0)
        opts.update(kwargs)
        tk.Canvas.__init__(self, parent, width=self._req_w, height=self._height, **opts)
        self._last_size = (0, 0)
        self.bind("<Configure>", self._on_configure)
        self._draw()

    def _on_configure(self, event):
        if event.width > 1:
            self._req_w = int(event.width)
        if (event.width, self._height) != self._last_size:
            self._draw()

    def _draw(self):
        if not _alive(self):
            return
        w = self._req_w
        try:
            if self.winfo_ismapped() and self.winfo_width() > 1:
                w = int(self.winfo_width())
        except tk.TclError:
            pass
        w = max(1, int(w))
        h = self._height
        self._last_size = (w, h)
        self.delete("all")
        photo = _multi_gradient_photo(w, h, self._radius, self._stops, horizontal=True)
        self.create_image(0, 0, anchor="nw", image=photo)

CANVAS_W = 660
CANVAS_H = 435

# Exact shell silhouette used by main.py draw_controller().
SHELL_POINTS: list[tuple[float, float]] = [
    (330, 124),
    (435, 124),
    (525, 128),
    (575, 168),
    (600, 268),
    (604, 362),
    (564, 408),
    (504, 392),
    (462, 338),
    (415, 318),
    (330, 314),
    (245, 318),
    (198, 338),
    (156, 392),
    (96, 408),
    (56, 362),
    (60, 268),
    (85, 168),
    (135, 128),
    (225, 124),
]


# ---------------------------------------------------------------------------
# Path helpers
# ---------------------------------------------------------------------------


def smooth_closed_path(
    points: list[tuple[float, float]] | list[float],
    tension: float = 1.0,
    precision: int = 2,
) -> str:
    """Return a closed Catmull-Rom spline through ``points`` as SVG path data.

    ``points`` may be a sequence of (x, y) pairs or the flat [x0, y0, x1, ...]
    form used by Tk canvas create_polygon().  Tension 1.0 is the standard
    uniform Catmull-Rom spline; 0 would collapse it to straight segments.
    """
    if points and not isinstance(points[0], (tuple, list)):
        pts = [(float(points[i]), float(points[i + 1])) for i in range(0, len(points), 2)]
    else:
        pts = [(float(x), float(y)) for x, y in points]

    n = len(pts)
    if n < 3:
        raise ValueError("smooth_closed_path needs at least 3 points")

    k = tension / 6.0

    def fmt(v: float) -> str:
        s = f"{v:.{precision}f}".rstrip("0").rstrip(".")
        return "0" if s in ("-0", "") else s

    x0, y0 = pts[0]
    parts = [f"M {fmt(x0)} {fmt(y0)}"]

    for i in range(n):
        p0 = pts[(i - 1) % n]
        p1 = pts[i]
        p2 = pts[(i + 1) % n]
        p3 = pts[(i + 2) % n]

        c1x = p1[0] + (p2[0] - p0[0]) * k
        c1y = p1[1] + (p2[1] - p0[1]) * k
        c2x = p2[0] - (p3[0] - p1[0]) * k
        c2y = p2[1] - (p3[1] - p1[1]) * k

        parts.append(
            f"C {fmt(c1x)} {fmt(c1y)} {fmt(c2x)} {fmt(c2y)} "
            f"{fmt(p2[0])} {fmt(p2[1])}"
        )

    parts.append("Z")
    return " ".join(parts)


def _scale_points(
    points: list[tuple[float, float]],
    scale: float,
    cx: float,
    cy: float,
) -> list[tuple[float, float]]:
    return [(cx + (x - cx) * scale, cy + (y - cy) * scale) for x, y in points]


# ---------------------------------------------------------------------------
# Stage backdrop
# ---------------------------------------------------------------------------


def build_stage_svg() -> str:
    """Build the 660x435 static stage as an SVG string (no text / filters)."""
    shell_d = smooth_closed_path(SHELL_POINTS, tension=1.0)
    rim_d = smooth_closed_path(_scale_points(SHELL_POINTS, 0.972, 330, 266), tension=1.0)
    halo_inner_d = smooth_closed_path(_scale_points(SHELL_POINTS, 1.015, 330, 266), tension=1.0)
    halo_outer_d = smooth_closed_path(_scale_points(SHELL_POINTS, 1.040, 330, 266), tension=1.0)

    # Subtle dot grid, kept away from the rounded card border.
    dots: list[str] = []
    for gy in range(28, 420, 30):
        for gx in range(26, 640, 30):
            # Fade dots slightly toward the card edges for an airy feel.
            edge = min(gx, CANVAS_W - gx, gy, CANVAS_H - gy)
            op = 0.26 if edge > 70 else 0.17
            dots.append(
                f'<circle cx="{gx}" cy="{gy}" r="1.05" fill="#6d8fc4" '
                f'fill-opacity="{op}"/>'
            )
    dot_svg = "\n    ".join(dots)

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{CANVAS_W}" height="{CANVAS_H}" viewBox="0 0 {CANVAS_W} {CANVAS_H}">
  <defs>
    <linearGradient id="cardBg" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="#111b2e"/>
      <stop offset="55%" stop-color="#0d1626"/>
      <stop offset="100%" stop-color="#0a111e"/>
    </linearGradient>
    <linearGradient id="cardEdge" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="#3a5682" stop-opacity="0.65"/>
      <stop offset="28%" stop-color="#1f2e47" stop-opacity="0.55"/>
      <stop offset="100%" stop-color="#18263d" stop-opacity="0.35"/>
    </linearGradient>

    <radialGradient id="glowBlue" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="#3b82f6" stop-opacity="0.26"/>
      <stop offset="45%" stop-color="#3b82f6" stop-opacity="0.10"/>
      <stop offset="100%" stop-color="#3b82f6" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="glowViolet" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="#8b5cf6" stop-opacity="0.20"/>
      <stop offset="48%" stop-color="#7c3aed" stop-opacity="0.07"/>
      <stop offset="100%" stop-color="#7c3aed" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="glowCyan" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="#22d3ee" stop-opacity="0.12"/>
      <stop offset="55%" stop-color="#0ea5e9" stop-opacity="0.035"/>
      <stop offset="100%" stop-color="#0ea5e9" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="glowMagenta" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="#ec4899" stop-opacity="0.07"/>
      <stop offset="100%" stop-color="#ec4899" stop-opacity="0"/>
    </radialGradient>

    <linearGradient id="shellFill" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="#2a3a58"/>
      <stop offset="34%" stop-color="#1d2c47"/>
      <stop offset="55%" stop-color="#172238"/>
      <stop offset="100%" stop-color="#101827"/>
    </linearGradient>
    <radialGradient id="shellSheen" cx="50%" cy="20%" r="58%">
      <stop offset="0%" stop-color="#9dc0ff" stop-opacity="0.24"/>
      <stop offset="38%" stop-color="#6f96d6" stop-opacity="0.09"/>
      <stop offset="75%" stop-color="#6f96d6" stop-opacity="0.015"/>
      <stop offset="100%" stop-color="#6f96d6" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="shellLowerShade" cx="50%" cy="96%" r="62%">
      <stop offset="0%" stop-color="#03070f" stop-opacity="0.28"/>
      <stop offset="60%" stop-color="#03070f" stop-opacity="0.08"/>
      <stop offset="100%" stop-color="#03070f" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="shellSideShade" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#030812" stop-opacity="0.30"/>
      <stop offset="13%" stop-color="#030812" stop-opacity="0"/>
      <stop offset="84%" stop-color="#030812" stop-opacity="0"/>
      <stop offset="100%" stop-color="#030812" stop-opacity="0.34"/>
    </linearGradient>
    <linearGradient id="rimGrad" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="#d6e6ff" stop-opacity="0.46"/>
      <stop offset="28%" stop-color="#9dbceb" stop-opacity="0.20"/>
      <stop offset="66%" stop-color="#7c9ac9" stop-opacity="0.08"/>
      <stop offset="100%" stop-color="#6d89b8" stop-opacity="0.05"/>
    </linearGradient>
    <linearGradient id="outlineGrad" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="#4e6d9c"/>
      <stop offset="45%" stop-color="#3d5378"/>
      <stop offset="100%" stop-color="#2b3e5e"/>
    </linearGradient>
    <linearGradient id="seamDark" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="#050a14" stop-opacity="0.10"/>
      <stop offset="22%" stop-color="#050a14" stop-opacity="0.42"/>
      <stop offset="78%" stop-color="#050a14" stop-opacity="0.34"/>
      <stop offset="100%" stop-color="#050a14" stop-opacity="0"/>
    </linearGradient>
    <linearGradient id="seamLight" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="#bfd6ff" stop-opacity="0.16"/>
      <stop offset="55%" stop-color="#9db9e8" stop-opacity="0.07"/>
      <stop offset="100%" stop-color="#9db9e8" stop-opacity="0"/>
    </linearGradient>

    <radialGradient id="plateGrad" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="#070d19" stop-opacity="0.46"/>
      <stop offset="72%" stop-color="#070d19" stop-opacity="0.30"/>
      <stop offset="100%" stop-color="#070d19" stop-opacity="0.12"/>
    </radialGradient>
    <radialGradient id="socketGrad" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="#050a14" stop-opacity="0.72"/>
      <stop offset="72%" stop-color="#070d18" stop-opacity="0.46"/>
      <stop offset="100%" stop-color="#0a1220" stop-opacity="0.20"/>
    </radialGradient>
    <radialGradient id="guideGlow" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="#22c55e" stop-opacity="0.16"/>
      <stop offset="55%" stop-color="#22c55e" stop-opacity="0.06"/>
      <stop offset="100%" stop-color="#22c55e" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="topPillGlow" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="#3b82f6" stop-opacity="0.20"/>
      <stop offset="100%" stop-color="#3b82f6" stop-opacity="0"/>
    </radialGradient>
  </defs>

  <!-- Backdrop card shadow + body -->
  <rect x="5" y="6" width="650" height="426" rx="24" fill="#04070d" fill-opacity="0.65"/>
  <rect x="4" y="4" width="652" height="427" rx="22" fill="url(#cardBg)"/>
  <rect x="4.5" y="4.5" width="651" height="426" rx="21.5" fill="none" stroke="url(#cardEdge)" stroke-width="1.2"/>

  <!-- Soft colour glows (kept inside card bounds) -->
  <ellipse cx="112" cy="86" rx="170" ry="108" fill="url(#glowBlue)"/>
  <ellipse cx="556" cy="128" rx="126" ry="150" fill="url(#glowViolet)"/>
  <ellipse cx="336" cy="386" rx="246" ry="112" fill="url(#glowCyan)"/>
  <ellipse cx="620" cy="356" rx="120" ry="96" fill="url(#glowMagenta)"/>

  <!-- Subtle dot matrix -->
  <g>
    {dot_svg}
  </g>

  <!-- Faint orbital rings around the controller -->
  <g fill="none" stroke="#4f78b3" stroke-width="1">
    <ellipse cx="330" cy="264" rx="304" ry="132" stroke-opacity="0.14"/>
    <ellipse cx="330" cy="264" rx="282" ry="116" stroke-opacity="0.09"/>
  </g>
  <circle cx="26" cy="264" r="2.4" fill="#4b8df8" fill-opacity="0.55"/>
  <circle cx="634" cy="264" r="2.4" fill="#8b5cf6" fill-opacity="0.55"/>

  <!-- Corner crosshair accents -->
  <g stroke="#6d92c7" stroke-width="1" stroke-opacity="0.42" fill="none">
    <path d="M32 27 V37 M27 32 H37"/>
    <path d="M628 27 V37 M623 32 H633"/>
    <path d="M32 398 V408 M27 403 H37"/>
    <path d="M628 398 V408 M623 403 H633"/>
  </g>

  <!-- Top centre status capsule (abstract, no text) -->
  <ellipse cx="330" cy="44" rx="86" ry="30" fill="url(#topPillGlow)"/>
  <g stroke="#31517f" stroke-width="1" stroke-opacity="0.65" stroke-linecap="round">
    <line x1="248" y1="44" x2="273" y2="44"/>
    <line x1="387" y1="44" x2="412" y2="44"/>
  </g>
  <circle cx="248" cy="44" r="1.6" fill="#4f7fbd" fill-opacity="0.8"/>
  <circle cx="412" cy="44" r="1.6" fill="#7d6bd8" fill-opacity="0.8"/>
  <rect x="288" y="33" width="84" height="22" rx="11" fill="#0a1322" fill-opacity="0.72" stroke="#29436b" stroke-width="1"/>
  <circle cx="315" cy="44" r="2.4" fill="#3b82f6"/>
  <circle cx="330" cy="44" r="2.4" fill="#22d3ee"/>
  <circle cx="345" cy="44" r="2.4" fill="#8b5cf6"/>

  <!-- Controller shell: halo, layered drop shadow, body -->
  <g fill="none" stroke-linecap="round" stroke-linejoin="round">
    <path d="{halo_outer_d}" stroke="#2f6fe8" stroke-opacity="0.07" stroke-width="20"/>
    <path d="{halo_inner_d}" stroke="#4a8dff" stroke-opacity="0.13" stroke-width="7"/>
  </g>
  <g stroke-linejoin="round">
    <path d="{shell_d}" transform="translate(0,9)" fill="#010307" fill-opacity="0.55" stroke="#000000" stroke-opacity="0.10" stroke-width="22"/>
    <path d="{shell_d}" transform="translate(0,5)" fill="none" stroke="#000000" stroke-opacity="0.16" stroke-width="10"/>
  </g>

  <path d="{shell_d}" fill="url(#shellFill)"/>
  <path d="{shell_d}" fill="url(#shellSheen)"/>
  <path d="{shell_d}" fill="url(#shellLowerShade)"/>
  <path d="{shell_d}" fill="url(#shellSideShade)"/>

  <!-- Seam details on the shell -->
  <g stroke-linecap="round">
    <line x1="330" y1="129" x2="330" y2="313" stroke="url(#seamDark)" stroke-width="1.6"/>
    <line x1="331.4" y1="129" x2="331.4" y2="313" stroke="url(#seamLight)" stroke-width="1"/>
  </g>

  <!-- Recessed wells / cluster plates for the dynamic controls -->
  <g>
    <!-- Left stick socket -->
    <circle cx="168" cy="202" r="41" fill="url(#socketGrad)" stroke="#40587f" stroke-opacity="0.35" stroke-width="1.1"/>
    <!-- Right stick socket (smaller to clear MOUSE AIM text) -->
    <circle cx="418" cy="274" r="40" fill="url(#socketGrad)" stroke="#40587f" stroke-opacity="0.32" stroke-width="1.1"/>
    <!-- D-pad recess -->
    <circle cx="242" cy="274" r="52" fill="url(#plateGrad)" stroke="#40587f" stroke-opacity="0.24" stroke-width="1.1"/>
    <!-- ABXY cluster plate -->
    <circle cx="492" cy="202" r="68" fill="url(#plateGrad)" stroke="#48628e" stroke-opacity="0.28" stroke-width="1.1"/>
    <circle cx="492" cy="202" r="61" fill="none" stroke="#8fb1e4" stroke-opacity="0.06" stroke-width="1"/>
    <!-- Guide halo -->
    <circle cx="330" cy="174" r="42" fill="url(#guideGlow)"/>
  </g>

  <!-- Shell edge treatment: inner shadow, crisp outline, inner rim -->
  <path d="{shell_d}" fill="none" stroke="#060b15" stroke-opacity="0.34" stroke-width="5" stroke-linejoin="round"/>
  <path d="{shell_d}" fill="none" stroke="url(#outlineGrad)" stroke-width="2.5" stroke-linejoin="round"/>
  <path d="{rim_d}" fill="none" stroke="url(#rimGrad)" stroke-width="1.3" stroke-linejoin="round"/>
</svg>"""


def build_stage_photo(master: tk.Misc | None = None) -> tk.PhotoImage:
    """Return the 660x435 stage backdrop as a Tk PhotoImage."""
    return tk.PhotoImage(master=master, data=build_stage_svg())


# ---------------------------------------------------------------------------
# Window icon
# ---------------------------------------------------------------------------


def build_app_icon_svg(size: int = 64) -> str:
    """Return a rounded gradient app icon with a white gamepad glyph."""
    s = int(size)
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{s}" height="{s}" viewBox="0 0 64 64">
  <defs>
    <linearGradient id="iconBgLinear" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#3f83f8"/>
      <stop offset="55%" stop-color="#5a6cf2"/>
      <stop offset="100%" stop-color="#8b5cf6"/>
    </linearGradient>
    <linearGradient id="iconRim" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="#ffffff" stop-opacity="0.55"/>
      <stop offset="45%" stop-color="#ffffff" stop-opacity="0.08"/>
      <stop offset="100%" stop-color="#ffffff" stop-opacity="0.16"/>
    </linearGradient>
    <radialGradient id="iconSheen" cx="32%" cy="22%" r="70%">
      <stop offset="0%" stop-color="#ffffff" stop-opacity="0.38"/>
      <stop offset="55%" stop-color="#ffffff" stop-opacity="0.06"/>
      <stop offset="100%" stop-color="#ffffff" stop-opacity="0"/>
    </radialGradient>
  </defs>
  <rect x="2" y="2" width="60" height="60" rx="15" fill="#0a0f1c" fill-opacity="0.55"/>
  <rect x="3" y="3" width="58" height="58" rx="14" fill="url(#iconBgLinear)"/>
  <rect x="3" y="3" width="58" height="58" rx="14" fill="url(#iconSheen)"/>
  <rect x="3.75" y="3.75" width="56.5" height="56.5" rx="13.25" fill="none" stroke="url(#iconRim)" stroke-width="1.5"/>

  <g fill="none" stroke="#ffffff" stroke-linecap="round" stroke-linejoin="round">
    <path d="M22.5 23.5 H41.5 C48.5 23.5 53 28.5 54 35.5 L55 40.5 C55.7 44.5 52.2 47.5 48.6 45.9 L43.4 43.6 C42.4 43.2 41.4 43 40.3 43 H23.7 C22.6 43 21.6 43.2 20.6 43.6 L15.4 45.9 C11.8 47.5 8.3 44.5 9 40.5 L10 35.5 C11 28.5 15.5 23.5 22.5 23.5 Z"
          stroke-width="3.2" transform="translate(0,0.8)" stroke-opacity="0.28"/>
    <path d="M22.5 22.8 H41.5 C48.5 22.8 53 27.8 54 34.8 L55 39.8 C55.7 43.8 52.2 46.8 48.6 45.2 L43.4 42.9 C42.4 42.5 41.4 42.3 40.3 42.3 H23.7 C22.6 42.3 21.6 42.5 20.6 42.9 L15.4 45.2 C11.8 46.8 8.3 43.8 9 39.8 L10 34.8 C11 27.8 15.5 22.8 22.5 22.8 Z"
          stroke-width="3.2"/>
    <path d="M21.2 32.6 H29.2 M25.2 28.6 V36.6" stroke-width="3.2"/>
  </g>
  <circle cx="40.6" cy="29.9" r="2.15" fill="#ffffff"/>
  <circle cx="45.1" cy="34.4" r="2.15" fill="#ffffff" fill-opacity="0.92"/>
</svg>"""


def build_app_icon_photo(master: tk.Misc | None = None, size: int = 64) -> tk.PhotoImage:
    """Return the app icon as a Tk PhotoImage sized ``size`` x ``size``."""
    return tk.PhotoImage(master=master, data=build_app_icon_svg(size))

import tkinter as tk


def draw_round_rect(canvas, x1, y1, x2, y2, r=10, **kwargs):
    points = [
        x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r,
        x2, y2 - r, x2, y2, x2 - r, y2, x1 + r, y2,
        x1, y2, x1, y2 - r, x1, y1 + r, x1, y1,
    ]
    return canvas.create_polygon(points, smooth=True, **kwargs)


class SlimScrollbar(tk.Canvas):
    def __init__(self, parent, command, width=8, parent_bg="#0f1624",
                 track="#16233a", thumb="#334a6e", hover="#4c6a9a"):
        super().__init__(parent, width=width, bg=parent_bg, highlightthickness=0, bd=0)
        self._command = command
        self._track = track
        self._thumb = thumb
        self._hover = hover
        self._first = 0.0
        self._last = 1.0
        self._drag_offset = None
        self._drag_start = None
        self._hovered = False
        self.bind("<Configure>", lambda _e: self._redraw())
        self.bind("<Button-1>", self._on_press)
        self.bind("<B1-Motion>", self._on_drag)
        self.bind("<ButtonRelease-1>", self._on_release)
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)

    def set(self, first, last):
        first, last = float(first), float(last)
        if first > last:
            first, last = last, first
        if abs(first - self._first) < 1e-4 and abs(last - self._last) < 1e-4:
            return
        self._first, self._last = first, last
        self._redraw()

    def _redraw(self):
        self.delete("all")
        w, h = max(self.winfo_width(), 8), max(self.winfo_height(), 8)
        cx = w / 2
        self.create_line(cx, 4, cx, h - 4, width=5, capstyle="round", fill=self._track)
        y1, y2 = self._thumb_bounds(h)
        fill = self._hover if (self._hovered or self._drag_offset is not None) else self._thumb
        self.create_line(cx, y1, cx, y2, width=6, capstyle="round", fill=fill)

    def _thumb_bounds(self, h=None):
        if h is None:
            h = max(self.winfo_height(), 8)
        span = max(h - 8, 1)
        y1 = 4 + self._first * span
        y2 = 4 + self._last * span
        if y2 - y1 < 24:
            mid = (y1 + y2) / 2
            y1 = max(4, min(h - 4 - 24, mid - 12))
            y2 = y1 + 24
        return y1, y2

    def _on_press(self, event):
        h = max(self.winfo_height(), 8)
        y1, y2 = self._thumb_bounds(h)
        if y1 <= event.y <= y2:
            self._drag_offset = event.y - y1
            self._drag_start = self._first
        else:
            span = max(self._last - self._first, 0.05)
            frac = max(0.0, min(1.0, (event.y - 4) / max(h - 8, 1)))
            self._command("moveto", max(0.0, min(1.0 - span, frac - span / 2)))
            self._drag_offset = span * (h - 8) / 2
            self._drag_start = max(0.0, min(1.0 - span, frac - span / 2))
        self._redraw()

    def _on_drag(self, event):
        if self._drag_offset is None:
            return
        h = max(self.winfo_height(), 8)
        span = max(h - 8, 1)
        new_first = self._drag_start + (event.y - (self._thumb_bounds(h)[0] + self._drag_offset)) / span
        self._command("moveto", max(0.0, min(1.0, new_first)))

    def _on_release(self, _event):
        self._drag_offset = None
        self._drag_start = None
        self._redraw()

    def _on_enter(self, _event):
        self._hovered = True
        self._redraw()

    def _on_leave(self, _event):
        self._hovered = False
        self._redraw()

# ---------------------------------------------------------------------------
#  Composite icon tile (rounded gradient square + vector glyph)
# ---------------------------------------------------------------------------
def icon_tile_photo(name, size, color, top, bottom, border):
    """Return a cached rounded gradient tile with a centred vector icon."""
    key_name = ICON_ALIASES.get(name, name)
    frag = ICON_SVG_PATHS.get(key_name)
    if frag is None:
        raise ValueError(f"Unknown icon: {name!r}")
    size = max(12, int(round(size)))
    cache_key = ("icon_tile", key_name, size, color, top, bottom, border)
    photo = _PHOTO_CACHE.get(cache_key)
    if photo is not None:
        return photo
    pad = size * 0.20
    scale = (size - 2.0 * pad) / 24.0
    body = frag.replace("{color}", color)
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" '
        f'viewBox="0 0 {size} {size}">'
        f'<defs><linearGradient id="tg" x1="0%" y1="0%" x2="0%" y2="100%">'
        f'<stop offset="0%" stop-color="{top}"/><stop offset="100%" stop-color="{bottom}"/>'
        f'</linearGradient></defs>'
        f'<rect x="0.75" y="0.75" width="{size - 1.5}" height="{size - 1.5}" '
        f'rx="{size * 0.3:.2f}" ry="{size * 0.3:.2f}" fill="url(#tg)" '
        f'stroke="{border}" stroke-width="1.5"/>'
        f'<g transform="translate({pad:.2f} {pad:.2f}) scale({scale:.4f})" '
        f'fill="none" stroke="{color}" stroke-width="2.1" stroke-linecap="round" '
        f'stroke-linejoin="round">{body}</g>'
        f'</svg>'
    )
    photo = tk.PhotoImage(data=svg)
    _PHOTO_CACHE[cache_key] = photo
    return photo


class RoundedCard(tk.Canvas):
    """Auto-sizing rounded card whose content lives in ``.inner``."""

    def __init__(self, parent, fill="#172135", border="#24314b", radius=12,
                 padding=6, parent_bg="#0f1624", **kwargs):
        opts = dict(bg=parent_bg, highlightthickness=0, bd=0)
        opts.update(kwargs)
        tk.Canvas.__init__(self, parent, width=20, height=20, **opts)
        self._fill = fill
        self._border = border
        self._radius = radius
        self._padding = int(padding)
        self._parent_bg = parent_bg
        self._drawn = None
        self._photo = None
        self.inner = tk.Frame(self, bg=fill, highlightthickness=0, bd=0)
        self._bg_item = self.create_image(0, 0, anchor="nw")
        self._win = self.create_window(
            self._padding, self._padding, window=self.inner, anchor="nw"
        )
        self.inner.bind("<Configure>", self._on_inner_configure)
        self.bind("<Configure>", self._on_configure)

    def _on_inner_configure(self, _event):
        if not self.winfo_exists():
            return
        need = max(4, int(self.inner.winfo_reqheight()) + 2 * self._padding)
        try:
            cur = int(float(self.cget("height")))
        except (tk.TclError, ValueError):
            cur = -1
        if cur != need:
            tk.Canvas.configure(self, height=need)

    def _on_configure(self, event):
        if event.widget is not self:
            return
        w, h = int(event.width), int(event.height)
        if w <= 1 or h <= 1:
            return
        inner_w = max(1, w - 2 * self._padding)
        try:
            cur_w = int(float(self.itemcget(self._win, "width") or 0))
        except (tk.TclError, ValueError):
            cur_w = -1
        if cur_w != inner_w:
            self.itemconfigure(self._win, width=inner_w)
        if self._drawn == (w, h):
            return
        self._drawn = (w, h)
        photo = rounded_photo(w, h, self._radius, self._fill,
                              outline=self._border, outline_width=1)
        self._photo = photo
        self.itemconfigure(self._bg_item, image=photo)
        self.tag_lower(self._bg_item)


class ControllerGUI:
    def __init__(self, root: tk.Tk, listener: InputDeviceListener, device_names: tuple[str, str]):
        self.root = root
        self.listener = listener
        self.kb_name, self.mouse_name = device_names
        self.rebinding = None
        self.control_items = {}
        self.binding_rows = {}
        self.slider_vars = {}
        self.slider_labels = {}
        self.bool_vars = {}
        self._update_job = None

        families = set(tkfont.families())
        def pick(cands, fallback):
            for cand in cands:
                if cand in families:
                    return cand
            return fallback
        self.font_ui = pick(
            ["Inter", "Segoe UI", "Noto Sans", "Liberation Sans", "Cantarell", "DejaVu Sans"],
            "TkDefaultFont",
        )
        self.font_mono = pick(
            ["JetBrains Mono", "Cascadia Mono", "Consolas", "Noto Sans Mono",
             "DejaVu Sans Mono", "Liberation Mono"],
            "TkFixedFont",
        )

        self.bg_main = "#080c15"
        self.bg_panel = "#0f1624"
        self.bg_card = "#172135"
        self.bg_card_hi = "#1d2a42"
        self.bg_hover = "#243351"
        self.bg_field = "#0b1322"
        self.border = "#22304a"
        self.border_hi = "#33476b"
        self.accent = "#3f83f8"
        self.accent_hi = "#8ec0ff"
        self.accent2 = "#22d3ee"
        self.violet = "#8b5cf6"
        self.green = "#22c55e"
        self.green_deep = "#15803d"
        self.amber = "#fbbf24"
        self.red = "#ef4444"
        self.red_deep = "#dc2626"
        self.yellow = "#facc15"
        self.text_main = "#eef4ff"
        self.text_dim = "#8fa3c0"
        self.text_muted = "#5f7391"

        self.root.title("Virtual Xbox 360 Controller")
        self.root.geometry("1240x740")
        self.root.minsize(1180, 730)
        self.root.configure(bg=self.bg_main)
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)
        try:
            self._app_icon = build_app_icon_photo(self.root, 64)
            self.root.iconphoto(True, self._app_icon)
        except tk.TclError:
            self._app_icon = None

        self.setup_styles()
        self.build_header()
        self.build_body()
        self.load_profile_into_ui()
        self.update_loop()

    def setup_styles(self):
        style = ttk.Style()
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        self.root.option_add("*Menu.font", (self.font_ui, 9))

    # ------------------------------------------------------------------ header
    def build_header(self):
        header = tk.Frame(self.root, bg=self.bg_panel, height=70)
        header.pack(fill="x", side="top")
        header.pack_propagate(False)

        left = tk.Frame(header, bg=self.bg_panel)
        left.pack(side="left", padx=(18, 0))

        self._logo_photo = build_app_icon_photo(self.root, 38)
        tk.Label(left, image=self._logo_photo, bg=self.bg_panel).pack(side="left")

        title_col = tk.Frame(left, bg=self.bg_panel)
        title_col.pack(side="left", padx=(11, 0))
        tk.Label(
            title_col, text="Xbox 360 Virtual Pad", bg=self.bg_panel, fg=self.text_main,
            font=(self.font_ui, 13, "bold"),
        ).pack(anchor="w")
        tk.Label(
            title_col, text="Keyboard + mouse emulation", bg=self.bg_panel, fg=self.text_muted,
            font=(self.font_ui, 8),
        ).pack(anchor="w")

        os_tag = "Linux · evdev" if OS.lower() == "linux" else "Windows · Win32"
        self.os_badge = PillLabel(
            left, text=f"● {os_tag}", bg="#13223a", fg=self.accent_hi,
            parent_bg=self.bg_panel, font=(self.font_ui, 8, "bold"), padx=11, pady=5,
        )
        self.os_badge.pack(side="left", padx=(14, 0))

        center = tk.Frame(header, bg=self.bg_panel)
        center.pack(side="left", padx=(34, 0))
        self.status_badge = PillLabel(
            center, text="● PAUSED", bg="#2a2110", fg=self.amber,
            parent_bg=self.bg_panel, font=(self.font_ui, 9, "bold"),
            padx=13, pady=7, min_width=142,
        )
        self.status_badge.pack(side="left")
        self.toggle_btn = PillButton(
            center, text="Resume (F8)", command=self.toggle_emulation,
            bg=self.accent, fg="#ffffff", parent_bg=self.bg_panel,
            font=(self.font_ui, 9, "bold"), padx=16, pady=7,
        )
        self.toggle_btn.pack(side="left", padx=(10, 0))

        right = tk.Frame(header, bg=self.bg_panel)
        right.pack(side="right", padx=(0, 18))
        tk.Label(
            right, text="PROFILE", bg=self.bg_panel, fg=self.text_muted,
            font=(self.font_ui, 7, "bold"),
        ).pack(side="left", padx=(0, 8))

        self.profile_var = tk.StringVar(value=store["active_profile"])
        self.profile_combo = Dropdown(
            right, textvariable=self.profile_var, values=list(store["profiles"].keys()),
            width=138, height=32, font=(self.font_ui, 9, "bold"), parent_bg=self.bg_panel,
            bg=self.bg_card, fg=self.text_main,
        )
        self.profile_combo.pack(side="left")
        self.profile_combo.bind("<<ComboboxSelected>>", self.on_profile_change)

        for label, cmd, icon, color in [
            ("New", self.new_profile, "plus", self.accent_hi),
            ("Delete", self.delete_profile, "trash", "#fca5a5"),
            ("Reset", self.reset_profile, "reset", self.text_dim),
        ]:
            PillButton(
                right, text=label, command=cmd, icon=icon, icon_color=color,
                bg=self.bg_card, fg=self.text_main, parent_bg=self.bg_panel,
                font=(self.font_ui, 8, "bold"), padx=10, pady=7, radius=9,
                border=self.border_hi, icon_size=12,
            ).pack(side="left", padx=(6, 0))

        GradientBar(
            self.root, colors=[self.accent, self.violet, self.accent2], height=2,
        ).pack(fill="x", side="top")

    # -------------------------------------------------------------------- body
    def build_body(self):
        body = tk.Frame(self.root, bg=self.bg_main)
        body.pack(fill="both", expand=True, padx=16, pady=14)

        left_pane = RoundedPanel(
            body, fill=self.bg_panel, border=self.border, radius=18, padding=14,
            parent_bg=self.bg_main, inner_bg=self.bg_panel,
            gradient=(lighten(self.bg_panel, 0.018), self.bg_panel),
        )
        left_pane.pack(side="left", fill="both", expand=True, padx=(0, 12))
        lp = left_pane.inner

        self.banner_frame = tk.Frame(
            lp, bg=self.bg_card, height=38,
            highlightthickness=1, highlightbackground=self.border,
        )
        self.banner_frame.pack(fill="x", pady=(0, 8))
        self.banner_frame.pack_propagate(False)
        tk.Frame(self.banner_frame, bg=self.accent, width=3).pack(side="left", fill="y")
        self.banner_label = tk.Label(
            self.banner_frame,
            text="Click any control on the controller to rebind it.",
            bg=self.bg_card, fg=self.text_dim, font=(self.font_ui, 9), anchor="w",
        )
        self.banner_label.pack(side="left", padx=11)

        self.cancel_rebind_btn = PillButton(
            self.banner_frame, text="Cancel", command=self.cancel_rebind,
            bg="#24324d", fg="#ffffff", parent_bg=self.bg_card,
            font=(self.font_ui, 8, "bold"), padx=10, pady=5, radius=7,
            border="#3b537f",
        )
        self.clear_rebind_btn = PillButton(
            self.banner_frame, text="Unbind", command=self.clear_rebind_target,
            bg="#9f1d1d", fg="#ffffff", parent_bg=self.bg_card,
            font=(self.font_ui, 8, "bold"), padx=11, pady=5, radius=7,
            border="#d04a4a",
        )

        self.canvas = tk.Canvas(
            lp, width=660, height=435, bg=self.bg_panel, highlightthickness=0,
        )
        self.canvas.pack(expand=True)
        self.draw_controller()

        self._build_telemetry(lp)

        right_pane = RoundedPanel(
            body, fill=self.bg_panel, border=self.border, radius=18, padding=14,
            parent_bg=self.bg_main, width=430, inner_bg=self.bg_panel,
            gradient=(lighten(self.bg_panel, 0.018), self.bg_panel),
        )
        right_pane.pack(side="right", fill="y")
        rp = right_pane.inner

        self.notebook = SegmentedTabs(
            rp, parent_bg=self.bg_panel, content_bg=self.bg_panel, height=40,
            font=(self.font_ui, 8, "bold"),
        )
        self.notebook.pack(fill="both", expand=True)
        content = self.notebook.content

        self.tab_aim = tk.Frame(content, bg=self.bg_panel)
        self.tab_controls = tk.Frame(content, bg=self.bg_panel)
        self.tab_bindings = tk.Frame(content, bg=self.bg_panel)

        self.notebook.add(self.tab_aim, text="Aim & Mouse", icon="target")
        self.notebook.add(self.tab_controls, text="Sticks & System", icon="tune")
        self.notebook.add(self.tab_bindings, text="All Bindings", icon="grid")
        self.notebook.select(0)

        self.build_aim_tab()
        self.build_controls_tab()
        self.build_bindings_tab()

    def _build_telemetry(self, parent):
        meter_bg = "#121c30"
        telemetry = RoundedPanel(
            parent, fill=meter_bg, border=self.border, radius=14, padding=8,
            parent_bg=self.bg_panel, height=66,
        )
        telemetry.pack(fill="x", pady=(8, 0))
        bar = telemetry.inner

        for col in (0, 2, 4, 6, 8):
            bar.grid_columnconfigure(col, weight=2 if col in (0, 2, 8) else 1)
        bar.grid_rowconfigure(0, weight=1)

        self._telemetry_cache = {}

        def make_cell(col, title, initial, mono=True):
            f = tk.Frame(bar, bg=meter_bg)
            f.grid(row=0, column=col, sticky="nsew")
            tk.Label(
                f, text=title, bg=meter_bg, fg=self.text_muted,
                font=(self.font_ui, 7, "bold"),
            ).pack(anchor="w")
            val = tk.Label(
                f, text=initial, bg=meter_bg, fg=self.text_main,
                font=(self.font_mono if mono else self.font_ui, 9, "bold"),
            )
            val.pack(anchor="w", pady=(1, 0))
            return f, val

        _, self.tm_ls = make_cell(0, "LEFT STICK", "(+0.00, +0.00)")
        self._sep(bar, 1)
        _, self.tm_rs = make_cell(2, "RIGHT STICK", "(+0.00, +0.00)")
        self._sep(bar, 3)

        lt_cell, self.tm_lt = make_cell(4, "LEFT TRIGGER", "0%")
        rt_cell, self.tm_rt = make_cell(6, "RIGHT TRIGGER", "0%")
        self.meter_lt = self._make_meter(lt_cell, meter_bg)
        self.meter_rt = self._make_meter(rt_cell, meter_bg)
        self._sep(bar, 5)
        self._sep(bar, 7)
        _, self.tm_last = make_cell(8, "LAST INPUT", "---")

    def _sep(self, bar, col):
        sep = tk.Frame(bar, bg=self.border, width=1)
        sep.grid(row=0, column=col, sticky="ns", padx=8, pady=3)

    def _make_meter(self, cell, bg):
        c = tk.Canvas(cell, width=68, height=10, bg=bg, highlightthickness=0, bd=0)
        c.pack(anchor="w", pady=(2, 0))
        c.create_line(2, 5, 66, 5, width=4, capstyle="round", fill="#233551")
        fill = c.create_line(2, 5, 2, 5, width=4, capstyle="round", fill=self.accent2)
        c._fill = fill
        return c

    def _set_meter(self, meter, val):
        val = max(0.0, min(1.0, float(val)))
        meter.coords(meter._fill, 2, 5, 2 + 64 * val, 5)
        meter.itemconfigure(
            meter._fill,
            fill=self.accent2 if val > 0.05 else self.text_muted,
        )

    def _section_header(self, parent, text, icon=None, pady=(8, 4), padx=14):
        bg = parent.cget("bg")
        row = tk.Frame(parent, bg=bg)
        row.pack(fill="x", padx=padx, pady=pady)
        if icon:
            img = icon_photo(icon, 14, self.accent_hi)
            lbl = tk.Label(row, image=img, bg=bg)
            lbl.image = img
            lbl.pack(side="left", padx=(0, 6))
        tk.Label(
            row, text=text.upper(), bg=bg, fg=self.text_dim,
            font=(self.font_ui, 8, "bold"),
        ).pack(side="left")
        tk.Frame(row, height=1, bg=self.border).pack(
            side="left", fill="x", expand=True, padx=(10, 0),
        )

    def _card(self, parent, padx=14, pady=(0, 8), pad=6):
        card = RoundedCard(
            parent, fill=self.bg_card, border=self.border, radius=12,
            padding=pad, parent_bg=parent.cget("bg"),
        )
        card.pack(fill="x", padx=padx, pady=pady)
        return card.inner

    # --------------------------------------------------------- controller draw
    def draw_controller(self):
        c = self.canvas
        c.delete("all")
        self.control_items.clear()

        self._stage_photo = build_stage_photo(self.root)
        c.create_image(0, 0, anchor="nw", image=self._stage_photo)

        self.add_trigger("LT", 118, 22, 224, 62)
        self.add_trigger("RT", 436, 22, 542, 62)

        self.add_rect_button("XUSB_GAMEPAD_LEFT_SHOULDER", "LB", 106, 74, 232, 108, "#202e47")
        self.add_rect_button("XUSB_GAMEPAD_RIGHT_SHOULDER", "RB", 428, 74, 554, 108, "#202e47")

        self.ls_cx, self.ls_cy, self.stick_r = 168, 202, 34
        self._build_stick_well(self.ls_cx, self.ls_cy, "L3", "left")
        self.add_stick_dir("up", self.ls_cx, self.ls_cy - 49)
        self.add_stick_dir("down", self.ls_cx, self.ls_cy + 49)
        self.add_stick_dir("left", self.ls_cx - 56, self.ls_cy)
        self.add_stick_dir("right", self.ls_cx + 56, self.ls_cy)

        self.rs_cx, self.rs_cy = 418, 274
        self._build_stick_well(self.rs_cx, self.rs_cy, "R3", "right")
        self.rs_dz_ring = c.create_oval(
            self.rs_cx - 5, self.rs_cy - 5, self.rs_cx + 5, self.rs_cy + 5,
            outline="#5b8def", width=1.2, dash=(2, 2),
        )
        c.tag_lower(self.rs_dz_ring, self.rs_shadow)
        c.create_text(
            self.rs_cx, self.rs_cy + 48, text="MOUSE AIM",
            fill=self.text_muted, font=(self.font_ui, 7, "bold"),
        )

        dx, dy = 242, 274
        draw_round_rect(
            c, dx - 14, dy - 14, dx + 14, dy + 14, r=7,
            fill="#0b1322", outline="#263855", width=1.2,
        )
        self.add_dpad_arm("XUSB_GAMEPAD_DPAD_UP", "▲", dx - 17, dy - 42, dx + 17, dy - 12)
        self.add_dpad_arm("XUSB_GAMEPAD_DPAD_DOWN", "▼", dx - 17, dy + 12, dx + 17, dy + 42)
        self.add_dpad_arm("XUSB_GAMEPAD_DPAD_LEFT", "◀", dx - 48, dy - 14, dx - 14, dy + 14)
        self.add_dpad_arm("XUSB_GAMEPAD_DPAD_RIGHT", "▶", dx + 14, dy - 14, dx + 48, dy + 14)

        self.add_circle_button("XUSB_GAMEPAD_GUIDE", "XBOX", 330, 174, 22, "#0f2a1d", "#22c55e", "#22c55e")
        self.add_rect_button("XUSB_GAMEPAD_BACK", "BACK", 254, 186, 302, 214, "#1d2a42")
        self.add_rect_button("XUSB_GAMEPAD_START", "START", 358, 186, 406, 214, "#1d2a42")

        self.add_circle_button("XUSB_GAMEPAD_Y", "Y", 492, 156, 21, "#33280e", "#d9a406", self.yellow)
        self.add_circle_button("XUSB_GAMEPAD_A", "A", 492, 248, 21, "#103123", "#16a34a", self.green)
        self.add_circle_button("XUSB_GAMEPAD_X", "X", 446, 202, 21, "#12264a", "#2563eb", self.accent)
        self.add_circle_button("XUSB_GAMEPAD_B", "B", 538, 202, 21, "#35141a", "#dc2626", self.red)

    def _build_stick_well(self, cx, cy, label, side):
        c = self.canvas
        r = self.stick_r
        c.create_oval(cx - r + 1, cy - r + 4, cx + r + 1, cy + r + 4, fill="#050911", outline="")
        c.create_oval(cx - r, cy - r, cx + r, cy + r, fill="#0b1322", outline="#2c3f60", width=2)
        c.create_oval(cx - r + 5, cy - r + 5, cx + r - 5, cy + r - 5, fill="#0f1a2c", outline="#1d2d47", width=1)
        c.create_line(cx - r + 9, cy, cx + r - 9, cy, fill="#223451", width=1)
        c.create_line(cx, cy - r + 9, cx, cy + r - 9, fill="#223451", width=1)

        shadow = c.create_oval(cx - 16, cy - 14, cx + 16, cy + 18, fill="#04070d", outline="")
        knob = c.create_oval(cx - 14, cy - 14, cx + 14, cy + 14, fill="#2c3c5a", outline="#718cb3", width=2)
        inner = c.create_oval(cx - 10, cy - 10, cx + 10, cy + 10, fill="#1a2740", outline="#3b5276", width=1)
        txt = c.create_text(cx, cy, text=label, fill=self.text_main, font=(self.font_ui, 7, "bold"))
        target = ("button", "XUSB_GAMEPAD_LEFT_THUMB" if side == "left" else "XUSB_GAMEPAD_RIGHT_THUMB")
        display = "Left Stick Click (L3)" if side == "left" else "Right Stick Click (R3)"
        self.bind_canvas_target((shadow, knob, inner, txt), target, display)
        self.control_items[target] = {
            "shape": knob,
            "key_txt": txt,
            "base": "#2c3c5a",
            "active": self.accent,
            "prefix": "L3 " if side == "left" else "R3 ",
        }
        if side == "left":
            self.ls_shadow, self.ls_knob, self.ls_knob_inner, self.ls_l3_txt = shadow, knob, inner, txt
        else:
            self.rs_shadow, self.rs_knob, self.rs_knob_inner, self.rs_r3_txt = shadow, knob, inner, txt

    def bind_canvas_target(self, item_ids, target, display_name):
        tag = f"tgt_{target[0]}_{target[1]}"
        for item_id in item_ids:
            self.canvas.addtag_withtag(tag, item_id)
        self.canvas.tag_bind(tag, "<ButtonRelease-1>", lambda _e, t=target, n=display_name: self.start_rebind(t, n))
        self.canvas.tag_bind(tag, "<Enter>", lambda _e: self.canvas.configure(cursor="hand2"))
        self.canvas.tag_bind(tag, "<Leave>", lambda _e: self.canvas.configure(cursor=""))

    def add_trigger(self, name, x1, y1, x2, y2):
        c = self.canvas
        c.create_oval(x1 + 8, y1 + 12, x2 - 8, y2 + 12, fill="#04070d", outline="")
        bg = draw_round_rect(c, x1, y1, x2, y2, r=11, fill="#162238", outline="#2f4263", width=1.6)
        track = draw_round_rect(c, x1 + 4, y1 + 4, x2 - 4, y2 - 4, r=7, fill="#0c1525", outline="")
        fill_bar = c.create_rectangle(x1 + 4, y2 - 4, x2 - 4, y2 - 4, fill=self.accent, outline="")
        lbl = c.create_text((x1 + x2) / 2, y1 + 14, text=name, fill=self.text_main, font=(self.font_ui, 9, "bold"))
        key_txt = c.create_text((x1 + x2) / 2, y1 + 30, text="---", fill="#e2eeff", font=(self.font_mono, 8, "bold"))
        self.bind_canvas_target((bg, track, fill_bar, lbl, key_txt), ("trigger", name), f"{name} Trigger")
        self.control_items[("trigger", name)] = {
            "shape": bg,
            "fill_bar": fill_bar,
            "coords": (x1 + 4, y1 + 4, x2 - 4, y2 - 4),
            "key_txt": key_txt,
            "base": "#162238",
            "active": self.accent,
        }

    def add_rect_button(self, btn_name, label, x1, y1, x2, y2, base_color):
        c = self.canvas
        c.create_oval(x1 + 6, y1 + 7, x2 - 6, y2 + 7, fill="#04070d", outline="")
        bg = draw_round_rect(c, x1, y1, x2, y2, r=9, fill=base_color, outline="#3c5175", width=1.5)
        cx, cy = (x1 + x2) / 2, (y1 + y2) / 2
        if (y2 - y1) < 32:
            lbl = c.create_text(
                cx, cy - 6, text=label, fill=self.text_main,
                font=(self.font_ui, 7, "bold"),
            )
            key_txt = c.create_text(
                cx, cy + 7, text="---", fill="#b9d4ff",
                font=(self.font_mono, 6, "bold"),
            )
        else:
            lbl = c.create_text(
                cx, cy - 8, text=label, fill=self.text_main,
                font=(self.font_ui, 9 if len(label) <= 2 else 8, "bold"),
            )
            key_txt = c.create_text(
                cx, cy + 8, text="---", fill="#b9d4ff",
                font=(self.font_mono, 7, "bold"),
            )
        self.bind_canvas_target((bg, lbl, key_txt), ("button", btn_name), label)
        self.control_items[("button", btn_name)] = {
            "shape": bg,
            "key_txt": key_txt,
            "base": base_color,
            "active": self.accent,
        }

    def add_circle_button(self, btn_name, label, cx, cy, r, base_color, active_color, ring_color):
        c = self.canvas
        c.create_oval(cx - r + 1, cy - r + 4, cx + r + 1, cy + r + 4, fill="#04070d", outline="")
        bg = c.create_oval(cx - r, cy - r, cx + r, cy + r, fill=base_color, outline=ring_color, width=2.2)
        c.create_oval(
            cx - r + 4, cy - r + 4, cx + r - 4, cy + r - 4,
            outline=lighten(ring_color, 0.25), width=1,
        )
        if label == "XBOX":
            lbl = c.create_text(cx, cy - 6, text=label, fill="#c7f9de", font=(self.font_ui, 6, "bold"))
            key_txt = c.create_text(cx, cy + 8, text="---", fill="#e3fff0", font=(self.font_mono, 6, "bold"))
            display = "Xbox Guide Button"
        else:
            lbl = c.create_text(cx, cy - 5, text=label, fill="#ffffff", font=(self.font_ui, 10, "bold"))
            key_txt = c.create_text(cx, cy + 8, text="---", fill="#e7f0ff", font=(self.font_mono, 7, "bold"))
            display = f"{label} Button"
        self.bind_canvas_target((bg, lbl, key_txt), ("button", btn_name), display)
        self.control_items[("button", btn_name)] = {
            "shape": bg,
            "key_txt": key_txt,
            "base": base_color,
            "active": active_color,
        }

    def add_dpad_arm(self, btn_name, arrow, x1, y1, x2, y2):
        c = self.canvas
        bg = draw_round_rect(c, x1, y1, x2, y2, r=6, fill="#1a2740", outline="#33476a", width=1.4)
        lbl = c.create_text((x1 + x2) / 2, (y1 + y2) / 2 - 5, text=arrow, fill="#9ec5ff", font=(self.font_ui, 6))
        key_txt = c.create_text((x1 + x2) / 2, (y1 + y2) / 2 + 6, text="---", fill="#e6efff", font=(self.font_mono, 6, "bold"))
        display = btn_name.replace("XUSB_GAMEPAD_DPAD_", "D-Pad ")
        self.bind_canvas_target((bg, lbl, key_txt), ("button", btn_name), display)
        self.control_items[("button", btn_name)] = {
            "shape": bg,
            "key_txt": key_txt,
            "base": "#1a2740",
            "active": self.accent,
        }

    def add_stick_dir(self, direction, cx, cy):
        c = self.canvas
        bg = draw_round_rect(c, cx - 18, cy - 10, cx + 18, cy + 10, r=8, fill="#16233a", outline="#304565", width=1.2)
        key_txt = c.create_text(cx, cy, text="---", fill="#d3e4ff", font=(self.font_mono, 7, "bold"))
        self.bind_canvas_target((bg, key_txt), ("left_stick", direction), f"Left Stick {direction.upper()}")
        self.control_items[("left_stick", direction)] = {
            "shape": bg,
            "key_txt": key_txt,
            "base": "#16233a",
            "active": "#15803d",
        }

    # ------------------------------------------------------------- form widgets
    def add_slider(self, parent, section, key, label, from_, to_, step, fmt="{:.2f}",
                   padx=14, pady=(3, 0)):
        bg = parent.cget("bg")
        frame = tk.Frame(parent, bg=bg)
        frame.pack(fill="x", padx=padx, pady=pady)

        top = tk.Frame(frame, bg=bg)
        top.pack(fill="x")
        tk.Label(top, text=label, bg=bg, fg=self.text_main, font=(self.font_ui, 9)).pack(side="left")
        val_lbl = tk.Label(top, text="0.00", bg=bg, fg=self.accent_hi, font=(self.font_mono, 9, "bold"))
        val_lbl.pack(side="right")

        var = tk.DoubleVar()

        def on_slide(val_str):
            val = float(val_str)
            val_lbl.configure(text=fmt.format(val))
            with config_lock:
                get_active_profile()[section][key] = round(val, 4)
                save_store()
            if section == "right_stick":
                self.redraw_curve_preview()

        slider = ModernSlider(
            frame, from_=from_, to=to_, resolution=step, variable=var, command=on_slide,
            parent_bg=bg, height=24,
        )
        slider.pack(fill="x")
        self.slider_vars[(section, key)] = (var, fmt)
        self.slider_labels[(section, key)] = val_lbl

    def add_checkbox(self, parent, section, key, label, padx=8, pady=1):
        var = tk.BooleanVar()

        def on_toggle():
            with config_lock:
                get_active_profile()[section][key] = bool(var.get())
                save_store()

        bg = parent.cget("bg")
        row = ToggleRow(
            parent, text=label, variable=var, command=on_toggle,
            parent_bg=bg, font=(self.font_ui, 9),
            padx=4, pady=1,
        )
        row.pack(fill="x", padx=padx, pady=pady)
        self.bool_vars[(section, key)] = var

    def add_hotkey_row(self, parent, key_name, label, padx=8, pady=4):
        bg = parent.cget("bg")
        row = tk.Frame(parent, bg=bg)
        row.pack(fill="x", padx=padx, pady=pady)
        tk.Label(row, text=label, bg=bg, fg=self.text_main, font=(self.font_ui, 9)).pack(side="left")
        btn = PillButton(
            row, text="---",
            command=lambda k=key_name, n=label: self.start_rebind(("special", k), n),
            bg=self.bg_field, fg="#9ec5ff", hover_bg="#13233c",
            parent_bg=bg, font=(self.font_mono, 8, "bold"),
            width=118, pady=5, radius=8, border=self.border,
        )
        btn.pack(side="right")
        self.special_btns[key_name] = btn

    # ------------------------------------------------------------------- tabs
    def build_aim_tab(self):
        p = self.tab_aim
        self._section_header(p, "Aim & pointer response", icon="target", pady=(2, 2))
        self.add_slider(p, "right_stick", "sensitivity", "Master Sensitivity", 0.005, 0.25, 0.005, "{:.3f}")
        self.add_slider(p, "right_stick", "sens_x", "Horizontal (X) Multiplier", 0.25, 2.0, 0.05, "{:.2f}x")
        self.add_slider(p, "right_stick", "sens_y", "Vertical (Y) Multiplier", 0.25, 2.0, 0.05, "{:.2f}x")
        self.add_slider(p, "right_stick", "deadzone", "Deadzone Compensation", 0.0, 0.40, 0.01, "{:.0%}")
        self.add_slider(p, "right_stick", "curve", "Response Curve Exponent", 0.40, 2.50, 0.05, "{:.2f}")
        self.add_slider(p, "right_stick", "smoothing", "Mouse Smoothing (EMA)", 0.0, 0.85, 0.05, "{:.0%}")
        self.add_slider(p, "right_stick", "auto_center_delay", "Auto-Center Delay", 0.01, 0.15, 0.005, "{:.3f}s")

        inv_card = self._card(p, padx=14, pady=(5, 4))
        self.add_checkbox(inv_card, "right_stick", "invert_y", "Invert Right Stick Y-Axis", padx=8, pady=1)
        self.add_checkbox(inv_card, "right_stick", "invert_x", "Invert Right Stick X-Axis", padx=8, pady=1)

        preview_card = RoundedPanel(
            p, fill=self.bg_card, border=self.border, radius=12, padding=10,
            parent_bg=self.bg_panel, height=108,
        )
        preview_card.pack(fill="x", padx=14, pady=(2, 2))
        head = tk.Frame(preview_card.inner, bg=self.bg_card)
        head.pack(fill="x")
        tk.Label(
            head, text="RESPONSE CURVE", bg=self.bg_card, fg=self.accent_hi,
            font=(self.font_ui, 8, "bold"),
        ).pack(side="left")
        tk.Label(
            head, text="INPUT → STICK OUTPUT", bg=self.bg_card, fg=self.text_muted,
            font=(self.font_ui, 7, "bold"),
        ).pack(side="right")
        self.curve_canvas = tk.Canvas(
            preview_card.inner, width=350, height=64, bg=self.bg_card, highlightthickness=0,
        )
        self.curve_canvas.pack(anchor="w", pady=(4, 0))

    def redraw_curve_preview(self):
        c = self.curve_canvas
        c.delete("all")
        w, h = int(c.cget("width")), int(c.cget("height"))
        pad_x, pad_y = 8, 7
        rs = get_active_profile()["right_stick"]
        dz = float(rs.get("deadzone", 0.12))
        curve = float(rs.get("curve", 1.15))

        for i in range(1, 4):
            y = pad_y + (h - 2 * pad_y) * i / 4
            c.create_line(pad_x, y, w - pad_x, y, fill="#1d2b44", dash=(2, 3))
        c.create_line(pad_x, h - pad_y, w - pad_x, pad_y, fill="#2b3c58", dash=(3, 3))
        dz_y = (h - pad_y) - dz * (h - 2 * pad_y)
        c.create_line(pad_x, dz_y, w - pad_x, dz_y, fill="#4b6187", dash=(2, 2))

        pts = []
        steps = 40
        for i in range(steps + 1):
            t = i / steps
            out = dz + (t ** curve) * (1.0 - dz) if t > 0 else 0.0
            px = pad_x + t * (w - 2 * pad_x)
            py = (h - pad_y) - out * (h - 2 * pad_y)
            pts.extend([px, py])
        area = [pad_x, h - pad_y] + pts + [w - pad_x, h - pad_y]
        c.create_polygon(area, fill="#15284a", outline="")
        c.create_line(pts, fill="#1e4480", width=5, smooth=True)
        c.create_line(pts, fill=self.accent, width=2.2, smooth=True)
        c.create_oval(w - pad_x - 3, pad_y - 3, w - pad_x + 3, pad_y + 3, fill=self.accent2, outline="")

        dz_r = max(2, int(self.stick_r * dz))
        self.canvas.coords(
            self.rs_dz_ring,
            self.rs_cx - dz_r, self.rs_cy - dz_r,
            self.rs_cx + dz_r, self.rs_cy + dz_r,
        )

    def build_controls_tab(self):
        p = self.tab_controls

        self._section_header(p, "Left thumbstick", icon="gamepad", pady=(2, 4))
        stick_card = self._card(p, padx=14, pady=(0, 8))
        self.add_checkbox(stick_card, "settings", "diagonal_norm",
                          "Circular Diagonal Normalization (0.707×)", padx=8, pady=1)
        self.add_slider(stick_card, "settings", "walk_speed", "Walk Modifier Speed",
                        0.15, 0.90, 0.05, "{:.0%}", padx=8, pady=(4, 2))
        self.special_btns = {}
        self.add_hotkey_row(stick_card, "walk_key", "Walk / Slow Modifier Key", padx=8, pady=4)

        self._section_header(p, "Hotkeys & behavior", icon="lock", pady=(0, 4))
        hot_card = self._card(p, padx=14, pady=(0, 8))
        self.add_hotkey_row(hot_card, "toggle_key", "Toggle Pause / Resume Key", padx=8, pady=4)
        self.add_hotkey_row(hot_card, "quit_key", "Emergency Quit Key", padx=8, pady=4)
        self.add_checkbox(hot_card, "settings", "lock_devices",
                          "Lock Keyboard & Mouse When Active", padx=8, pady=1)
        self.add_checkbox(hot_card, "settings", "alerts",
                          "Show Desktop Alert Notifications", padx=8, pady=1)

        self._section_header(p, "Detected input devices", icon="keyboard", pady=(0, 4))
        dev_card = self._card(p, padx=14, pady=(0, 4))
        self.dev_kb_label = self._device_row(dev_card, "keyboard", "KEYBOARD", self.kb_name)
        self.dev_mouse_label = self._device_row(dev_card, "mouse", "MOUSE", self.mouse_name, pady=(6, 0))

        if OS.lower() == "linux":
            PillButton(
                dev_card, text="Rescan Devices", command=self.rescan_devices,
                icon="reset", icon_color=self.accent_hi,
                bg=self.bg_card_hi, fg=self.text_main, hover_bg=self.bg_hover,
                parent_bg=self.bg_card, font=(self.font_ui, 8, "bold"),
                padx=10, pady=6, radius=8, border=self.border_hi,
            ).pack(anchor="w", padx=4, pady=(8, 2))

    def _device_row(self, parent, icon_name, title, value, pady=(0, 0)):
        row = tk.Frame(parent, bg=self.bg_card)
        row.pack(fill="x", padx=4, pady=pady)
        img = icon_tile_photo(
            icon_name, 30, "#d6e6ff", "#223c68", "#14243f", "#3a5a92",
        )
        lbl = tk.Label(row, image=img, bg=self.bg_card)
        lbl.image = img
        lbl.pack(side="left", padx=(0, 9))
        col = tk.Frame(row, bg=self.bg_card)
        col.pack(side="left", fill="x", expand=True)
        tk.Label(col, text=title, bg=self.bg_card, fg=self.text_muted, font=(self.font_ui, 7, "bold")).pack(anchor="w")
        val_lbl = tk.Label(
            col, text=value, bg=self.bg_card, fg=self.text_main,
            font=(self.font_ui, 9, "bold"), anchor="w",
        )
        val_lbl.pack(anchor="w")
        return val_lbl

    def build_bindings_tab(self):
        container = tk.Frame(self.tab_bindings, bg=self.bg_panel)
        container.pack(fill="both", expand=True)

        sc_canvas = tk.Canvas(container, bg=self.bg_panel, highlightthickness=0)
        scrollbar = SlimScrollbar(
            container, command=sc_canvas.yview, width=8, parent_bg=self.bg_panel,
            track="#16233a", thumb="#334a6e", hover="#4f6fa6",
        )
        inner = tk.Frame(sc_canvas, bg=self.bg_panel)
        sc_canvas.configure(yscrollcommand=scrollbar.set)
        win_id = sc_canvas.create_window((0, 0), window=inner, anchor="nw", width=368)

        inner.bind("<Configure>", lambda _e: sc_canvas.configure(scrollregion=sc_canvas.bbox("all")))

        def on_canvas_cfg(event):
            if event.width > 10:
                sc_canvas.itemconfigure(win_id, width=max(40, event.width - 4))

        sc_canvas.bind("<Configure>", on_canvas_cfg)

        sc_canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y", padx=(4, 0))

        def on_wheel(event):
            if getattr(event, "num", None) == 4:
                delta = -1
            elif getattr(event, "num", None) == 5:
                delta = 1
            else:
                delta = -1 if getattr(event, "delta", 0) > 0 else 1
            sc_canvas.yview_scroll(delta, "units")

        for w in (sc_canvas, inner):
            w.bind("<MouseWheel>", on_wheel)
            w.bind("<Button-4>", on_wheel)
            w.bind("<Button-5>", on_wheel)

        kind_colors = {"trigger": self.amber, "button": self.accent, "left_stick": self.green}
        for kind, target_id, display in CONTROL_DISPLAY_NAMES:
            row = tk.Frame(
                inner, bg=self.bg_card, highlightthickness=1, highlightbackground=self.border,
            )
            row.pack(fill="x", padx=(0, 2), pady=2)
            dot = tk.Canvas(row, width=8, height=8, bg=self.bg_card, highlightthickness=0, bd=0)
            dot.create_oval(1, 1, 7, 7, fill=kind_colors.get(kind, self.accent), outline="")
            dot.pack(side="left", padx=(10, 8), pady=10)
            lbl = tk.Label(
                row, text=display, bg=self.bg_card, fg=self.text_main,
                font=(self.font_ui, 8, "bold"),
            )
            lbl.pack(side="left", pady=7)
            btn = PillButton(
                row, text="---",
                command=lambda t=(kind, target_id), n=display: self.start_rebind(t, n),
                bg=self.bg_field, fg="#9ec5ff", hover_bg="#12223a",
                parent_bg=self.bg_card, font=(self.font_mono, 8, "bold"),
                width=118, pady=5, radius=8, border=self.border,
            )
            btn.pack(side="right", padx=(6, 6), pady=4)
            self.binding_rows[(kind, target_id)] = btn
            for w in (row, dot, lbl, btn):
                w.bind("<MouseWheel>", on_wheel)
                w.bind("<Button-4>", on_wheel)
                w.bind("<Button-5>", on_wheel)

    # ------------------------------------------------------------- data binding
    def get_key_for_target(self, target) -> str:
        prof = get_active_profile()
        kind, tid = target
        if kind == "button":
            for k, v in prof["buttons"].items():
                if v == tid:
                    return k
        elif kind == "trigger":
            for k, v in prof["triggers"].items():
                if v == tid:
                    return k
        elif kind == "left_stick":
            return prof["left_stick"].get(tid, "")
        elif kind == "special":
            return prof.get(tid, "")
        return ""

    def set_binding(self, target, new_key: str):
        with config_lock:
            prof = get_active_profile()
            kind, tid = target

            if new_key:
                prof["buttons"].pop(new_key, None)
                prof["triggers"].pop(new_key, None)
                for d, k in list(prof["left_stick"].items()):
                    if k == new_key:
                        prof["left_stick"][d] = ""
                if prof.get("walk_key") == new_key and target != ("special", "walk_key"):
                    prof["walk_key"] = ""

            if kind == "button":
                for k in [k for k, v in prof["buttons"].items() if v == tid]:
                    del prof["buttons"][k]
                if new_key:
                    prof["buttons"][new_key] = tid
            elif kind == "trigger":
                for k in [k for k, v in prof["triggers"].items() if v == tid]:
                    del prof["triggers"][k]
                if new_key:
                    prof["triggers"][new_key] = tid
            elif kind == "left_stick":
                prof["left_stick"][tid] = new_key
            elif kind == "special":
                prof[tid] = new_key

            save_store()
        self.refresh_binding_labels()

    def start_rebind(self, target, display_name):
        if not live_state["paused"]:
            self.banner_label.configure(
                text=f"Pause emulation ({get_active_profile()['toggle_key']}) before rebinding controls.",
                bg=self.bg_card,
                fg=self.amber,
            )
            return

        self.rebinding = (target, display_name)
        flush_queue(capture_queue)
        self.listener.capture_ready_time = time.monotonic() + 0.18
        self.listener.capturing = True

        self.banner_frame.configure(bg="#122650", highlightbackground="#2a4c8f")
        self.banner_label.configure(
            text=f"Listening for [{display_name}]... Press any key or mouse button (ESC cancels)",
            bg="#122650",
            fg="#ffffff",
        )
        self.cancel_rebind_btn.configure(parent_bg="#122650")
        self.clear_rebind_btn.configure(parent_bg="#122650")
        self.cancel_rebind_btn.pack(side="right", padx=(6, 10))
        self.clear_rebind_btn.pack(side="right")

    def cancel_rebind(self):
        self.rebinding = None
        self.listener.capturing = False
        flush_queue(capture_queue)
        self.banner_frame.configure(bg=self.bg_card, highlightbackground=self.border)
        self.banner_label.configure(
            text="Click any control on the controller to rebind it.",
            bg=self.bg_card,
            fg=self.text_dim,
        )
        self.cancel_rebind_btn.configure(parent_bg=self.bg_card)
        self.clear_rebind_btn.configure(parent_bg=self.bg_card)
        self.cancel_rebind_btn.pack_forget()
        self.clear_rebind_btn.pack_forget()

    def clear_rebind_target(self):
        if self.rebinding is not None:
            target, _ = self.rebinding
            self.set_binding(target, "")
        self.cancel_rebind()

    def load_profile_into_ui(self):
        prof = get_active_profile()
        for (section, key), (var, fmt) in self.slider_vars.items():
            val = float(prof[section][key])
            var.set(val)
            self.slider_labels[(section, key)].configure(text=fmt.format(val))
        for (section, key), var in self.bool_vars.items():
            var.set(bool(prof[section][key]))
        self.refresh_binding_labels()
        self.redraw_curve_preview()

    def refresh_binding_labels(self):
        for target, item in self.control_items.items():
            key = self.get_key_for_target(target)
            prefix = item.get("prefix", "")
            self.canvas.itemconfigure(item["key_txt"], text=f"{prefix}{short_key(key)}")

        for target, btn in self.binding_rows.items():
            key = self.get_key_for_target(target)
            btn.configure(text=key if key else "UNBOUND", fg="#9ec5ff" if key else self.text_muted)

        prof = get_active_profile()
        for key_name, btn in self.special_btns.items():
            val = prof.get(key_name, "")
            btn.configure(text=val if val else "UNBOUND", fg="#9ec5ff" if val else self.text_muted)

        tk_label = prof.get("toggle_key") or "None"
        if live_state["paused"]:
            self.toggle_btn.configure(text=f"Resume ({tk_label})")
        else:
            self.toggle_btn.configure(text=f"Pause ({tk_label})")

    def toggle_emulation(self):
        if self.rebinding is not None:
            self.cancel_rebind()
        inputs.put(("__GUI_TOGGLE__", 0))

    def on_profile_change(self, _event=None):
        selected = self.profile_var.get()
        if selected in store["profiles"]:
            with config_lock:
                store["active_profile"] = selected
                save_store()
            self.load_profile_into_ui()

    def ask_profile_name(self):
        result = {"name": None}
        dlg = tk.Toplevel(self.root)
        dlg.title("New Profile")
        dlg.configure(bg=self.bg_panel)
        dlg.resizable(False, False)
        dlg.transient(self.root)
        wrap = tk.Frame(
            dlg, bg=self.bg_panel, highlightthickness=1, highlightbackground=self.border,
            padx=20, pady=16,
        )
        wrap.pack(fill="both", expand=True)
        tk.Label(
            wrap, text="Create a new profile", bg=self.bg_panel, fg=self.text_main,
            font=(self.font_ui, 12, "bold"),
        ).pack(anchor="w")
        tk.Label(
            wrap, text="The current profile's bindings and settings will be copied.",
            bg=self.bg_panel, fg=self.text_dim, font=(self.font_ui, 9),
        ).pack(anchor="w", pady=(2, 12))
        var = tk.StringVar(value="")
        entry = tk.Entry(
            wrap, textvariable=var, bg=self.bg_field, fg=self.text_main,
            insertbackground=self.text_main, relief="flat", bd=0,
            highlightthickness=1, highlightbackground=self.border_hi,
            highlightcolor=self.accent, font=(self.font_ui, 10), width=34,
        )
        entry.pack(fill="x", ipady=7)

        def submit(_event=None):
            result["name"] = var.get().strip() or None
            dlg.destroy()

        def cancel(_event=None):
            result["name"] = None
            dlg.destroy()

        btns = tk.Frame(wrap, bg=self.bg_panel)
        btns.pack(fill="x", pady=(14, 0))
        PillButton(
            btns, text="Cancel", command=cancel, bg=self.bg_card, fg=self.text_main,
            hover_bg=self.bg_hover, parent_bg=self.bg_panel, font=(self.font_ui, 9, "bold"),
            padx=14, pady=7, radius=8, border=self.border_hi,
        ).pack(side="right")
        PillButton(
            btns, text="Create Profile", command=submit, bg=self.accent, fg="#ffffff",
            parent_bg=self.bg_panel, font=(self.font_ui, 9, "bold"),
            padx=14, pady=7, radius=8,
        ).pack(side="right", padx=(0, 8))

        entry.bind("<Return>", submit)
        dlg.bind("<Escape>", cancel)
        dlg.protocol("WM_DELETE_WINDOW", cancel)
        dlg.update_idletasks()
        x = self.root.winfo_rootx() + (self.root.winfo_width() - dlg.winfo_reqwidth()) // 2
        y = self.root.winfo_rooty() + (self.root.winfo_height() - dlg.winfo_reqheight()) // 3
        dlg.geometry(f"+{x}+{y}")
        dlg.grab_set()
        entry.focus_set()
        self.root.wait_window(dlg)
        return result["name"]

    def new_profile(self):
        name = self.ask_profile_name()
        if not name:
            return
        name = name.strip()
        if not name:
            return
        with config_lock:
            store["profiles"][name] = copy.deepcopy(get_active_profile())
            store["active_profile"] = name
            save_store()
        self.profile_combo.configure(values=list(store["profiles"].keys()))
        self.profile_var.set(name)
        self.load_profile_into_ui()

    def delete_profile(self):
        if len(store["profiles"]) <= 1:
            return
        current = store["active_profile"]
        with config_lock:
            del store["profiles"][current]
            store["active_profile"] = next(iter(store["profiles"]))
            save_store()
        self.profile_combo.configure(values=list(store["profiles"].keys()))
        self.profile_var.set(store["active_profile"])
        self.load_profile_into_ui()

    def reset_profile(self):
        with config_lock:
            store["profiles"][store["active_profile"]] = copy.deepcopy(DEFAULT_PROFILE)
            save_store()
        self.load_profile_into_ui()

    def rescan_devices(self):
        if not live_state["paused"]:
            return
        kb, ms = inputdevicefinder(OS)
        self.dev_kb_label.configure(text=kb)
        self.dev_mouse_label.configure(text=ms)

    def _set_text(self, cache_key, label, text):
        if self._telemetry_cache.get(cache_key) == text:
            return
        self._telemetry_cache[cache_key] = text
        label.configure(text=text)

    def update_loop(self):
        if stop_event.is_set():
            self.root.destroy()
            return

        if self.rebinding is not None:
            while True:
                try:
                    captured = capture_queue.get_nowait()
                except queue.Empty:
                    break
                if captured == "MOUSE_LEFT":
                    px, py = self.root.winfo_pointerxy()
                    widget = self.root.winfo_containing(px, py)
                    if widget in (self.cancel_rebind_btn, self.clear_rebind_btn):
                        continue
                if captured == "ESC":
                    self.cancel_rebind()
                    break
                target, _ = self.rebinding
                self.set_binding(target, captured)
                self.cancel_rebind()
                break

        paused = live_state["paused"]
        locked = live_state["locked"]
        tk_label = get_active_profile().get("toggle_key") or "None"

        if paused:
            self.status_badge.configure(text="● PAUSED", bg="#2a2110", fg=self.amber)
            self.toggle_btn.configure(text=f"Resume ({tk_label})", bg=self.accent)
        else:
            mode_txt = "ACTIVE · LOCKED" if locked else "ACTIVE"
            self.status_badge.configure(text=f"● {mode_txt}", bg="#0f2b21", fg=self.green)
            self.toggle_btn.configure(text=f"Pause ({tk_label})", bg=self.red)

        pressed = live_state["buttons"]
        for (kind, tid), item in self.control_items.items():
            if kind == "button":
                color = item["active"] if tid in pressed else item["base"]
                self.canvas.itemconfigure(item["shape"], fill=color)
            elif kind == "trigger":
                val = live_state["lt"] if tid == "LT" else live_state["rt"]
                x1, y1, x2, y2 = item["coords"]
                top_y = y2 - (y2 - y1) * val
                self.canvas.coords(item["fill_bar"], x1, top_y, x2, y2)
                self.canvas.itemconfigure(item["shape"], outline=self.accent if val > 0.05 else "#2f4263")

        lx, ly = live_state["lx"], live_state["ly"]
        rx, ry = live_state["rx"], live_state["ry"]
        max_off = self.stick_r - 12

        lsx = self.ls_cx + lx * max_off
        lsy = self.ls_cy - ly * max_off
        self.canvas.coords(self.ls_shadow, lsx - 16, lsy - 13, lsx + 16, lsy + 19)
        self.canvas.coords(self.ls_knob, lsx - 14, lsy - 14, lsx + 14, lsy + 14)
        self.canvas.coords(self.ls_knob_inner, lsx - 10, lsy - 10, lsx + 10, lsy + 10)
        self.canvas.coords(self.ls_l3_txt, lsx, lsy)

        rsx = self.rs_cx + rx * max_off
        rsy = self.rs_cy - ry * max_off
        self.canvas.coords(self.rs_shadow, rsx - 16, rsy - 13, rsx + 16, rsy + 19)
        self.canvas.coords(self.rs_knob, rsx - 14, rsy - 14, rsx + 14, rsy + 14)
        self.canvas.coords(self.rs_knob_inner, rsx - 10, rsy - 10, rsx + 10, rsy + 10)
        self.canvas.coords(self.rs_r3_txt, rsx, rsy)

        for direction, active in (
            ("up", ly > 0.1), ("down", ly < -0.1),
            ("left", lx < -0.1), ("right", lx > 0.1),
        ):
            item = self.control_items[("left_stick", direction)]
            self.canvas.itemconfigure(item["shape"], fill=item["active"] if active else item["base"])

        self._set_text("ls", self.tm_ls, f"({lx:+.2f}, {ly:+.2f})")
        self._set_text("rs", self.tm_rs, f"({rx:+.2f}, {ry:+.2f})")
        lt_val = live_state["lt"]
        rt_val = live_state["rt"]
        self._set_text("lt", self.tm_lt, f"{int(lt_val * 100):3d}%")
        self._set_text("rt", self.tm_rt, f"{int(rt_val * 100):3d}%")
        self._set_text("last", self.tm_last, str(live_state["last_input"]))
        if self._telemetry_cache.get("lt_bar") != int(lt_val * 64):
            self._telemetry_cache["lt_bar"] = int(lt_val * 64)
            self._set_meter(self.meter_lt, lt_val)
        if self._telemetry_cache.get("rt_bar") != int(rt_val * 64):
            self._telemetry_cache["rt_bar"] = int(rt_val * 64)
            self._set_meter(self.meter_rt, rt_val)

        self._update_job = self.root.after(16, self.update_loop)

    def on_close(self):
        if self._update_job is not None:
            try:
                self.root.after_cancel(self._update_job)
            except tk.TclError:
                pass
            self._update_job = None
        stop_event.set()
        self.listener.ungrab_devices()
        self.listener.stop()
        self.root.destroy()


device_names = inputdevicefinder(OS)

listener = InputDeviceListener()
tq = threading.Thread(target=listener.keyboard, daemon=True)
tw = threading.Thread(target=listener.mouse, daemon=True)
te = threading.Thread(target=xboxemulator, args=(listener,), daemon=True)

tq.start()
tw.start()
te.start()

root = tk.Tk()
app = ControllerGUI(root, listener, device_names)
try:
    root.mainloop()
except KeyboardInterrupt:
    stop_event.set()
finally:
    stop_event.set()
    listener.ungrab_devices()
    listener.stop()