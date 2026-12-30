"""Pure-Python configuration and input-translation core.

Nothing in this module touches evdev, uinput or vgamepad, so the mapping
logic can be unit-tested on any machine.

Overview
--------
* ``DEFAULT_CONFIG`` / ``normalize_config`` describe and validate the JSON
  configuration (``controller_config.json``).
* ``ControllerState`` turns key/button/wheel/mouse events into a ``PadState``
  snapshot (stick axes, trigger values and pressed buttons) that the pad
  emulation layer simply pushes to the virtual Xbox 360 pad.
"""

from __future__ import annotations

import copy
import json
import math
import os
import tempfile
import threading
from dataclasses import dataclass, field

CONFIG_FILENAME = "controller_config.json"
CONFIG_VERSION = 1

BUTTON_ACTIONS = (
    "a",
    "b",
    "x",
    "y",
    "lb",
    "rb",
    "back",
    "start",
    "guide",
    "l3",
    "r3",
    "dpad_up",
    "dpad_down",
    "dpad_left",
    "dpad_right",
)
TRIGGER_ACTIONS = ("lt", "rt")
STICK_ACTIONS = (
    "ls_up",
    "ls_down",
    "ls_left",
    "ls_right",
    "rs_up",
    "rs_down",
    "rs_left",
    "rs_right",
)
ACTIONS = BUTTON_ACTIONS + TRIGGER_ACTIONS + STICK_ACTIONS
ACTION_SET = frozenset(ACTIONS)

ACTION_HELP = {
    "a": "A button (bottom face button)",
    "b": "B button (right face button)",
    "x": "X button (left face button)",
    "y": "Y button (top face button)",
    "lb": "Left bumper",
    "rb": "Right bumper",
    "lt": "Left trigger",
    "rt": "Right trigger",
    "back": "Back / View button",
    "start": "Start / Menu button",
    "guide": "Guide / Xbox button",
    "l3": "Left stick click",
    "r3": "Right stick click",
    "dpad_up": "D-pad up",
    "dpad_down": "D-pad down",
    "dpad_left": "D-pad left",
    "dpad_right": "D-pad right",
    "ls_up": "Left stick up",
    "ls_down": "Left stick down",
    "ls_left": "Left stick left",
    "ls_right": "Left stick right",
    "rs_up": "Right stick up",
    "rs_down": "Right stick down",
    "rs_left": "Right stick left",
    "rs_right": "Right stick right (mouse motion also drives the right stick)",
}

WHEEL_UP = "REL_WHEEL_UP"
WHEEL_DOWN = "REL_WHEEL_DOWN"
WHEEL_TOKENS = (WHEEL_UP, WHEEL_DOWN)

#: Default configuration.  Key names here use friendly spellings; they are
#: resolved to canonical evdev tokens (KEY_*, BTN_*, REL_WHEEL_*) on load.
DEFAULT_CONFIG = {
    "version": CONFIG_VERSION,
    "notifications": True,
    "hotkeys": {
        "toggle_capture": "f8",
        "quit": "f9",
    },
    "mouse": {
        "sensitivity": 0.01,  # right-stick deflection gained per mouse count
        "decay": 10.0,  # exponential decay rate of the stick deflection (1/s)
        "deadzone": 0.12,  # radial deadzone applied to mouse movement
        "invert_y": False,
        "wheel_pulse_ms": 70,  # how long a wheel notch is held as a button press
    },
    "browser": {
        "kick_on_capture": True,  # brief right-stick pulse when capture turns ON
        "kick_on_start": True,  # ... and once shortly after startup
        "kick_strength": 0.6,  # > 0.5 so Chromium counts it as a user gesture
        "kick_ms": 60,
        "kick_start_delay_ms": 400,
        "kick_interval_ms": 2000,  # repeat discovery kick while capture is OFF (0 = never)
    },
    "bindings": {
        "a": ["space"],
        "b": ["left_shift"],
        "x": ["e"],
        "y": ["q"],
        "lb": ["r"],
        "rb": ["f"],
        "lt": ["mouse_right"],
        "rt": ["mouse_left"],
        "back": ["tab"],
        "start": ["esc", "enter"],
        "guide": ["g"],
        "l3": ["v"],
        "r3": ["mouse_middle", "c"],
        "dpad_up": ["up", WHEEL_UP],
        "dpad_down": ["down", WHEEL_DOWN],
        "dpad_left": ["left"],
        "dpad_right": ["right"],
        "ls_up": ["w"],
        "ls_down": ["s"],
        "ls_left": ["a"],
        "ls_right": ["d"],
        "rs_up": [],
        "rs_down": [],
        "rs_left": [],
        "rs_right": [],
    },
}


class ConfigError(ValueError):
    """Raised for an invalid configuration file; message is user-facing."""


# ---------------------------------------------------------------------------
# Configuration handling
# ---------------------------------------------------------------------------


def default_config() -> dict:
    """Return a deep copy of the (un-normalised) default configuration."""
    return copy.deepcopy(DEFAULT_CONFIG)


def _expect_dict(value, where: str) -> dict:
    if not isinstance(value, dict):
        raise ConfigError(f"{where} must be a JSON object")
    return value


def _expect_bool(value, where: str) -> bool:
    if not isinstance(value, bool):
        raise ConfigError(f"{where} must be true or false, got {value!r}")
    return value


def _expect_number(value, where: str, minimum=None, maximum=None, above=None) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ConfigError(f"{where} must be a number, got {value!r}")
    value = float(value)
    if above is not None and not value > above:
        raise ConfigError(f"{where} must be greater than {above}, got {value!r}")
    if minimum is not None and value < minimum:
        raise ConfigError(f"{where} must be at least {minimum}, got {value!r}")
    if maximum is not None and value > maximum:
        raise ConfigError(f"{where} must be at most {maximum}, got {value!r}")
    return value


def normalize_config(raw, resolver) -> dict:
    """Validate ``raw`` and return the fully populated canonical config.

    ``resolver`` maps a user supplied key name (e.g. ``"space"`` or
    ``"mouse_left"``) to a canonical input token (e.g. ``"KEY_SPACE"``,
    ``"BTN_LEFT"``).  Missing sections/fields are filled from
    ``DEFAULT_CONFIG``; bindings present in ``raw`` replace the default
    bindings for those actions only.
    """
    _expect_dict(raw, "configuration")
    defaults = DEFAULT_CONFIG

    version = raw.get("version", CONFIG_VERSION)
    if version != CONFIG_VERSION:
        raise ConfigError(
            f"unsupported config version {version!r} (this program understands version {CONFIG_VERSION})"
        )

    def resolve(name, where):
        try:
            return resolver(name)
        except ValueError as exc:
            raise ConfigError(f"{where}: {exc}") from None

    config = {"version": CONFIG_VERSION}
    config["notifications"] = _expect_bool(
        raw.get("notifications", defaults["notifications"]), "notifications"
    )

    # --- hotkeys ----------------------------------------------------------
    raw_hotkeys = _expect_dict(raw.get("hotkeys", {}), "hotkeys")
    hotkeys = {}
    for key in ("toggle_capture", "quit"):
        value = raw_hotkeys.get(key, defaults["hotkeys"][key])
        token = resolve(value, f"hotkeys.{key}")
        if not token.startswith("KEY_"):
            raise ConfigError(f"hotkeys.{key} must be a keyboard key, got {value!r}")
        hotkeys[key] = token
    if hotkeys["toggle_capture"] == hotkeys["quit"]:
        raise ConfigError("hotkeys.toggle_capture and hotkeys.quit must be different keys")
    config["hotkeys"] = hotkeys

    # --- mouse ------------------------------------------------------------
    raw_mouse = _expect_dict(raw.get("mouse", {}), "mouse")
    mouse_defaults = defaults["mouse"]
    mouse = {}
    mouse["sensitivity"] = _expect_number(
        raw_mouse.get("sensitivity", mouse_defaults["sensitivity"]), "mouse.sensitivity", above=0.0, maximum=1.0
    )
    mouse["decay"] = _expect_number(
        raw_mouse.get("decay", mouse_defaults["decay"]), "mouse.decay", above=0.0, maximum=200.0
    )
    mouse["deadzone"] = _expect_number(
        raw_mouse.get("deadzone", mouse_defaults["deadzone"]), "mouse.deadzone", minimum=0.0, maximum=0.9
    )
    mouse["invert_y"] = _expect_bool(raw_mouse.get("invert_y", mouse_defaults["invert_y"]), "mouse.invert_y")
    wheel_ms = _expect_number(
        raw_mouse.get("wheel_pulse_ms", mouse_defaults["wheel_pulse_ms"]),
        "mouse.wheel_pulse_ms",
        minimum=10,
        maximum=1000,
    )
    mouse["wheel_pulse_ms"] = int(wheel_ms) if wheel_ms == int(wheel_ms) else wheel_ms
    config["mouse"] = mouse

    # --- browser / Chromium visibility -------------------------------------
    raw_browser = _expect_dict(raw.get("browser", {}), "browser")
    browser_defaults = defaults["browser"]
    browser = {}
    browser["kick_on_capture"] = _expect_bool(
        raw_browser.get("kick_on_capture", browser_defaults["kick_on_capture"]), "browser.kick_on_capture"
    )
    browser["kick_on_start"] = _expect_bool(
        raw_browser.get("kick_on_start", browser_defaults["kick_on_start"]), "browser.kick_on_start"
    )
    strength = _expect_number(
        raw_browser.get("kick_strength", browser_defaults["kick_strength"]),
        "browser.kick_strength (must exceed the 0.5 Chromium gesture threshold)",
        above=0.5,
        maximum=1.0,
    )
    browser["kick_strength"] = strength
    kick_ms = _expect_number(
        raw_browser.get("kick_ms", browser_defaults["kick_ms"]), "browser.kick_ms", minimum=10, maximum=2000
    )
    browser["kick_ms"] = int(kick_ms) if kick_ms == int(kick_ms) else kick_ms
    delay_ms = _expect_number(
        raw_browser.get("kick_start_delay_ms", browser_defaults["kick_start_delay_ms"]),
        "browser.kick_start_delay_ms",
        minimum=0,
        maximum=10000,
    )
    browser["kick_start_delay_ms"] = int(delay_ms) if delay_ms == int(delay_ms) else delay_ms
    interval_ms = _expect_number(
        raw_browser.get("kick_interval_ms", browser_defaults["kick_interval_ms"]),
        "browser.kick_interval_ms",
        minimum=0,
        maximum=60000,
    )
    browser["kick_interval_ms"] = int(interval_ms) if interval_ms == int(interval_ms) else interval_ms
    config["browser"] = browser

    # --- bindings -----------------------------------------------------------
    raw_bindings = _expect_dict(raw.get("bindings", {}), "bindings")
    unknown = sorted(set(raw_bindings) - ACTION_SET)
    if unknown:
        raise ConfigError(
            "bindings: unknown action(s) "
            + ", ".join(repr(a) for a in unknown)
            + "; valid actions are: "
            + ", ".join(ACTIONS)
        )

    reserved = {hotkeys["toggle_capture"]: "hotkeys.toggle_capture", hotkeys["quit"]: "hotkeys.quit"}
    default_bindings = defaults["bindings"]
    bindings = {}
    for action in ACTIONS:
        if action in raw_bindings:
            value = raw_bindings[action]
            if isinstance(value, str):
                value = [value]
            if not isinstance(value, list):
                raise ConfigError(f"bindings.{action} must be a list of key names")
            tokens = []
            for item in value:
                token = resolve(item, f"bindings.{action}")
                if token in reserved:
                    raise ConfigError(
                        f"bindings.{action}: {item!r} ({token}) is already used by {reserved[token]}; "
                        "pick another key or change the hotkey first"
                    )
                if token not in tokens:
                    tokens.append(token)
        else:
            tokens = [resolve(item, f"bindings.{action}") for item in default_bindings[action]]
        bindings[action] = tokens
    config["bindings"] = bindings

    return config


def load_config(path, resolver) -> dict:
    """Read, parse and normalise a configuration file."""
    try:
        with open(path, "r", encoding="utf-8") as handle:
            raw = json.load(handle)
    except FileNotFoundError:
        raise
    except json.JSONDecodeError as exc:
        raise ConfigError(f"{path}: invalid JSON ({exc})") from None
    except OSError as exc:
        raise ConfigError(f"{path}: cannot read file ({exc})") from None
    return normalize_config(raw, resolver)


def save_config(path, config: dict) -> None:
    """Atomically write ``config`` as pretty-printed JSON."""
    text = json.dumps(config, indent=4, ensure_ascii=False) + "\n"
    directory = os.path.dirname(os.path.abspath(path)) or "."
    tmp_path = None
    try:
        fd, tmp_path = tempfile.mkstemp(prefix=".controller_config.", suffix=".tmp", dir=directory)
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(text)
        os.replace(tmp_path, path)
        tmp_path = None
    finally:
        if tmp_path is not None:
            try:
                os.unlink(tmp_path)
            except OSError:
                pass


def load_or_create_config(path, resolver, quiet: bool = False) -> tuple[dict, bool]:
    """Load the config at ``path``; on first run write defaults there.

    Returns ``(config, created)``.
    """
    if not os.path.exists(path):
        config = normalize_config(default_config(), resolver)
        save_config(path, config)
        return config, True
    return load_config(path, resolver), False


# ---------------------------------------------------------------------------
# Pad state and input translation
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class PadState:
    """One snapshot of the virtual pad.

    Axes follow the vgamepad float convention: x positive is right, y positive
    is up, values in [-1.0, 1.0].  Triggers are in [0.0, 1.0].  ``buttons``
    contains action names from ``vc_core.BUTTON_ACTIONS``.
    """

    lx: float = 0.0
    ly: float = 0.0
    rx: float = 0.0
    ry: float = 0.0
    lt: float = 0.0
    rt: float = 0.0
    buttons: frozenset[str] = field(default_factory=frozenset)


NEUTRAL_PAD = PadState()

_INV_SQRT2 = 1.0 / math.sqrt(2.0)
_EPSILON = 1e-4


def _clamp(value: float, low: float = -1.0, high: float = 1.0) -> float:
    if value < low:
        return low
    if value > high:
        return high
    return value


class ControllerState:
    """Thread-safe input state machine.

    Feed it events with :meth:`handle_key`, :meth:`handle_wheel` and
    :meth:`handle_motion`, advance time with :meth:`tick` and read the
    resulting pad snapshot with :meth:`pad_state`.

    The state machine itself has no notion of "capture"; the caller only
    forwards normal key/mouse input while capture is ON and calls
    :meth:`reset_inputs` whenever capture is toggled.  Hotkey edges are always
    reported by :meth:`handle_key` so the toggle/quit keys work while
    uncaptured too.
    """

    def __init__(self, config: dict):
        self.config = config
        self._lock = threading.RLock()

        self._token_actions: dict[str, tuple[str, ...]] = {}
        for action in ACTIONS:
            for token in config["bindings"].get(action, ()):
                self._token_actions.setdefault(token, ())
                self._token_actions[token] = self._token_actions[token] + (action,)

        self._hotkeys = {
            config["hotkeys"]["toggle_capture"]: "toggle_capture",
            config["hotkeys"]["quit"]: "quit",
        }
        mouse = config["mouse"]
        self._sensitivity = float(mouse["sensitivity"])
        self._decay = float(mouse["decay"])
        self._deadzone = float(mouse["deadzone"])
        self._invert_y = bool(mouse["invert_y"])

        self._pressed: set[str] = set()
        self._hotkey_down: set[str] = set()
        self._pulses: dict[str, float] = {}
        self._rs_x = 0.0
        self._rs_y = 0.0

    # -- introspection -----------------------------------------------------
    @property
    def hotkey_tokens(self) -> frozenset[str]:
        return frozenset(self._hotkeys)

    @property
    def toggle_token(self) -> str:
        return self.config["hotkeys"]["toggle_capture"]

    @property
    def quit_token(self) -> str:
        return self.config["hotkeys"]["quit"]

    def actions_for(self, token: str) -> tuple[str, ...]:
        return self._token_actions.get(token, ())

    @property
    def pressed_tokens(self) -> frozenset[str]:
        with self._lock:
            return frozenset(self._pressed)

    @property
    def mouse_accumulator(self) -> tuple[float, float]:
        with self._lock:
            return (self._rs_x, self._rs_y)

    # -- input events ------------------------------------------------------
    def handle_key(self, token: str, down: bool) -> str | None:
        """Process a key/button press (``down=True``) or release.

        Returns ``"toggle_capture"`` or ``"quit"`` when the event is a
        rising edge of the corresponding hotkey (the caller decides what to
        do); returns ``None`` otherwise.  Autorepeat must be filtered by the
        caller (only real press/release edges should be passed here).
        """
        with self._lock:
            hotkey = self._hotkeys.get(token)
            if hotkey is not None:
                if down:
                    if token in self._hotkey_down:
                        return None
                    self._hotkey_down.add(token)
                    return hotkey
                self._hotkey_down.discard(token)
                return None
            if down:
                if token in self._token_actions:
                    self._pressed.add(token)
            else:
                self._pressed.discard(token)
            return None

    def handle_wheel(self, direction: str, pulse_seconds: float) -> None:
        """Process one wheel notch; ``direction`` is ``"up"`` or ``"down"``."""
        token = WHEEL_UP if direction == "up" else WHEEL_DOWN if direction == "down" else None
        if token is None:
            raise ValueError(f"invalid wheel direction {direction!r}")
        with self._lock:
            for action in self._token_actions.get(token, ()):
                current = self._pulses.get(action, 0.0)
                if pulse_seconds > current:
                    self._pulses[action] = float(pulse_seconds)

    def handle_motion(self, dx: float, dy: float) -> None:
        """Process relative mouse movement (screen coordinates: +y is down)."""
        with self._lock:
            self._rs_x = _clamp(self._rs_x + dx * self._sensitivity)
            dy_stick = dy if self._invert_y else -dy
            self._rs_y = _clamp(self._rs_y + dy_stick * self._sensitivity)

    def reset_inputs(self) -> None:
        """Forget everything that is currently held/pulsed (capture toggle)."""
        with self._lock:
            self._pressed.clear()
            self._hotkey_down.clear()
            self._pulses.clear()
            self._rs_x = 0.0
            self._rs_y = 0.0

    def tick(self, dt: float) -> None:
        """Advance timers by ``dt`` seconds (mouse decay, wheel pulses)."""
        if dt <= 0.0:
            return
        with self._lock:
            if self._rs_x or self._rs_y:
                factor = math.exp(-self._decay * dt)
                self._rs_x *= factor
                self._rs_y *= factor
                if abs(self._rs_x) < _EPSILON:
                    self._rs_x = 0.0
                if abs(self._rs_y) < _EPSILON:
                    self._rs_y = 0.0
            if self._pulses:
                expired = []
                for action, remaining in self._pulses.items():
                    remaining -= dt
                    if remaining <= 0.0:
                        expired.append(action)
                    else:
                        self._pulses[action] = remaining
                for action in expired:
                    del self._pulses[action]

    # -- snapshot ----------------------------------------------------------
    def _mouse_deflection(self) -> tuple[float, float]:
        magnitude = math.hypot(self._rs_x, self._rs_y)
        if magnitude == 0.0 or magnitude <= self._deadzone:
            return (0.0, 0.0)
        scaled = (magnitude - self._deadzone) / (1.0 - self._deadzone)
        if scaled > 1.0:
            scaled = 1.0
        return (self._rs_x / magnitude * scaled, self._rs_y / magnitude * scaled)

    def pad_state(self) -> PadState:
        """Compute the current pad snapshot."""
        with self._lock:
            active: set[str] = set()
            for token in self._pressed:
                active.update(self._token_actions.get(token, ()))
            active.update(self._pulses)

            buttons = frozenset(action for action in active if action in BUTTON_ACTIONS)

            lx = (1.0 if "ls_right" in active else 0.0) - (1.0 if "ls_left" in active else 0.0)
            ly = (1.0 if "ls_up" in active else 0.0) - (1.0 if "ls_down" in active else 0.0)
            if lx and ly:
                lx *= _INV_SQRT2
                ly *= _INV_SQRT2

            rx = (1.0 if "rs_right" in active else 0.0) - (1.0 if "rs_left" in active else 0.0)
            ry = (1.0 if "rs_up" in active else 0.0) - (1.0 if "rs_down" in active else 0.0)
            if rx and ry:
                rx *= _INV_SQRT2
                ry *= _INV_SQRT2
            mx, my = self._mouse_deflection()
            rx = _clamp(rx + mx)
            ry = _clamp(ry + my)

            return PadState(
                lx=lx,
                ly=ly,
                rx=rx,
                ry=ry,
                lt=1.0 if "lt" in active else 0.0,
                rt=1.0 if "rt" in active else 0.0,
                buttons=buttons,
            )
