"""Shared helpers for the virtual controller test-suite."""

from __future__ import annotations

import os
import subprocess
import sys
import threading
import time
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent.parent
if str(PROJECT_DIR) not in sys.path:
    sys.path.insert(0, str(PROJECT_DIR))

import evdev  # noqa: E402
from evdev import UInput, ecodes  # noqa: E402

from vc_core import default_config, normalize_config, save_config  # noqa: E402
from vc_keys import resolve_token  # noqa: E402

VIRTUAL_PAD_NAME = "Microsoft X-Box 360 pad"
VIRTUAL_PAD_VENDOR = 0x045E
VIRTUAL_PAD_PRODUCT = 0x028E

PAD_AXES = (
    "ABS_X",
    "ABS_Y",
    "ABS_RX",
    "ABS_RY",
    "ABS_Z",
    "ABS_RZ",
    "ABS_HAT0X",
    "ABS_HAT0Y",
)


# ---------------------------------------------------------------------------
# Config helpers
# ---------------------------------------------------------------------------


def make_test_config(path, **overrides) -> dict:
    """Write a valid config tuned for fast tests and return it."""
    config = normalize_config(default_config(), resolve_token)
    config["notifications"] = False
    config["browser"]["kick_start_delay_ms"] = 100
    config["browser"]["kick_ms"] = 60
    # Keep repeated discovery kicks off in tests that assert the pad is
    # neutral; tests for discovery enable it explicitly.
    config["browser"]["kick_interval_ms"] = 0
    config["mouse"]["wheel_pulse_ms"] = 250
    # Keep decay moderate so tests polling the pad node (every ~15 ms) can
    # reliably observe the stick before it decays back inside the deadzone.
    config["mouse"]["decay"] = 8.0
    for section, values in overrides.items():
        if isinstance(values, dict) and isinstance(config.get(section), dict):
            config[section].update(values)
        else:
            config[section] = values
    config = normalize_config(config, resolve_token)
    save_config(str(path), config)
    return config


# ---------------------------------------------------------------------------
# uinput test devices
# ---------------------------------------------------------------------------

_KEY_CODES = sorted(
    {
        code
        for name, code in ecodes.ecodes.items()
        if isinstance(code, int) and name.startswith("KEY_") and 0 < code < ecodes.KEY_MAX
    }
)


def make_test_keyboard(name="VC Test Keyboard") -> UInput:
    return UInput(
        {ecodes.EV_KEY: _KEY_CODES},
        name=name,
        vendor=0x1234,
        product=0x0001,
        bustype=ecodes.BUS_USB,
    )


def make_test_mouse(name="VC Test Mouse") -> UInput:
    return UInput(
        {
            ecodes.EV_KEY: [
                ecodes.BTN_LEFT,
                ecodes.BTN_RIGHT,
                ecodes.BTN_MIDDLE,
                ecodes.BTN_SIDE,
                ecodes.BTN_EXTRA,
            ],
            ecodes.EV_REL: [ecodes.REL_X, ecodes.REL_Y, ecodes.REL_WHEEL],
        },
        name=name,
        vendor=0x1234,
        product=0x0002,
        bustype=ecodes.BUS_USB,
    )


def key_down(ui: UInput, code: int) -> None:
    ui.write(ecodes.EV_KEY, code, 1)
    ui.syn()


def key_up(ui: UInput, code: int) -> None:
    ui.write(ecodes.EV_KEY, code, 0)
    ui.syn()


def tap_key(ui: UInput, code: int, hold: float = 0.06) -> None:
    key_down(ui, code)
    time.sleep(hold)
    key_up(ui, code)


def move_mouse(ui: UInput, dx: int = 0, dy: int = 0, wheel: int = 0) -> None:
    if dx:
        ui.write(ecodes.EV_REL, ecodes.REL_X, dx)
    if dy:
        ui.write(ecodes.EV_REL, ecodes.REL_Y, dy)
    if wheel:
        ui.write(ecodes.EV_REL, ecodes.REL_WHEEL, wheel)
    ui.syn()


# ---------------------------------------------------------------------------
# Virtual pad inspection (via the pad's evdev node)
# ---------------------------------------------------------------------------


def virtual_pad_paths() -> list[str]:
    paths = []
    try:
        candidates = evdev.list_devices()
    except OSError:
        return []
    for path in candidates:
        try:
            dev = evdev.InputDevice(path, readonly=True)
        except OSError:
            continue
        try:
            info = dev.info
            if (
                dev.name == VIRTUAL_PAD_NAME
                and info.vendor == VIRTUAL_PAD_VENDOR
                and info.product == VIRTUAL_PAD_PRODUCT
            ):
                paths.append(path)
        finally:
            dev.close()
    return sorted(paths)


def wait_for_pad_node(timeout: float = 6.0) -> str:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        paths = virtual_pad_paths()
        if paths:
            return paths[0]
        time.sleep(0.03)
    raise AssertionError("virtual Xbox 360 pad device did not appear")


def read_pad(path: str) -> tuple[dict[str, int], set[int]]:
    """Return ``({axis_name: value}, {active key codes})`` for the pad node."""
    dev = evdev.InputDevice(path, readonly=True)
    try:
        values = {axis: dev.absinfo(getattr(ecodes, axis)).value for axis in PAD_AXES}
        keys = set(dev.active_keys())
    finally:
        dev.close()
    return values, keys


# vgamepad inverts the raw ABS_Y / ABS_RY values (xpad convention), so those two
# axes read -1 instead of 0 at rest; Chromium normalises that to -0.00003 ~ 0.
# vgamepad also configures fuzz=16 on the four stick axes, so the kernel drops
# tiny changes: a decaying stick can come to rest up to 16 units off centre
# (16 / 32767 = 0.0005, i.e. visually and functionally centred).
_INVERTED_AXES = ("ABS_Y", "ABS_RY")
STICK_FUZZ = 16


def is_centred_axis(axis: str, value: int) -> bool:
    if axis in _INVERTED_AXES:
        return abs(value + 1) <= STICK_FUZZ
    if axis in ("ABS_X", "ABS_RX"):
        return abs(value) <= STICK_FUZZ
    return value == 0


def is_neutral_pad(values: dict, keys) -> bool:
    if keys:
        return False
    return all(is_centred_axis(axis, value) for axis, value in values.items())


def wait_pad(path: str, predicate, timeout: float = 3.0, what: str = "pad condition"):
    """Poll the pad node until ``predicate(values, keys)`` is truthy."""
    deadline = time.monotonic() + timeout
    last = None
    while time.monotonic() < deadline:
        values, keys = read_pad(path)
        last = (values, sorted(keys))
        if predicate(values, keys):
            return values, keys
        time.sleep(0.015)
    raise AssertionError(f"Timed out waiting for {what}; last pad state: {last}")


def wait_until(predicate, timeout: float = 3.0, what: str = "condition") -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return
        time.sleep(0.02)
    raise AssertionError(f"Timed out waiting for {what}")


# ---------------------------------------------------------------------------
# App subprocess helper
# ---------------------------------------------------------------------------


class AppProcess:
    """Runs virtual_controller.py as a subprocess and collects its output."""

    def __init__(self, args, cwd=PROJECT_DIR):
        self.proc = subprocess.Popen(
            [sys.executable, "-u", str(PROJECT_DIR / "virtual_controller.py"), *args],
            cwd=str(cwd),
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1,
        )
        self.lines: list[str] = []
        self._eof = False
        self._cond = threading.Condition()
        self._reader = threading.Thread(target=self._read, daemon=True)
        self._reader.start()

    def _read(self):
        assert self.proc.stdout is not None
        for line in self.proc.stdout:
            with self._cond:
                self.lines.append(line.rstrip("\n"))
                self._cond.notify_all()
        with self._cond:
            self._eof = True
            self._cond.notify_all()

    def mark(self) -> int:
        """Index of the next output line (for :meth:`wait_for` ``since``)."""
        with self._cond:
            return len(self.lines)

    def wait_for(self, needle: str, timeout: float = 6.0, since: int = 0) -> str:
        deadline = time.monotonic() + timeout
        with self._cond:
            while True:
                for line in self.lines[since:]:
                    if needle in line:
                        return line
                remaining = deadline - time.monotonic()
                if remaining <= 0 or (self._eof and self.proc.poll() is not None):
                    raise AssertionError(
                        f"Timed out waiting for {needle!r} in controller output.\n"
                        "--- output ---\n" + "\n".join(self.lines[-40:])
                    )
                self._cond.wait(min(remaining, 0.1))

    def wait(self, timeout: float = 6.0) -> int:
        rc = self.proc.wait(timeout=timeout)
        self._reader.join(timeout=1.0)
        return rc

    def stop(self) -> None:
        if self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=3.0)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait(timeout=3.0)
        self._reader.join(timeout=1.0)
        if self.proc.stdout is not None:
            try:
                self.proc.stdout.close()
            except OSError:
                pass

    def output(self) -> str:
        with self._cond:
            return "\n".join(self.lines)
