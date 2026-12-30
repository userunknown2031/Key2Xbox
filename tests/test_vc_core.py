"""Unit tests for the pure-Python core (config handling, key names, mapping)."""

from __future__ import annotations

import copy
import json
import math
import os
import tempfile
import unittest

from tests._support import PROJECT_DIR  # noqa: F401  (puts project on sys.path)

from vc_core import (
    ACTIONS,
    ConfigError,
    ControllerState,
    DEFAULT_CONFIG,
    NEUTRAL_PAD,
    PadState,
    default_config,
    load_config,
    load_or_create_config,
    normalize_config,
    save_config,
)
from vc_keys import (
    CODE_TO_TOKEN,
    TOKEN_TO_CODE,
    TokenError,
    resolve_token,
    token_display,
)


def normalized(**sections):
    raw = default_config()
    raw.update(copy.deepcopy(sections))
    return normalize_config(raw, resolve_token)


def state_with(bindings=None, mouse=None, hotkeys=None):
    raw = default_config()
    if bindings is not None:
        base = dict(raw["bindings"])
        base.update(bindings)
        raw["bindings"] = base
    if mouse is not None:
        raw["mouse"] = {**raw["mouse"], **mouse}
    if hotkeys is not None:
        raw["hotkeys"] = {**raw["hotkeys"], **hotkeys}
    config = normalize_config(raw, resolve_token)
    return ControllerState(config), config


def down(state: ControllerState, token: str):
    return state.handle_key(token, True)


def up(state: ControllerState, token: str):
    return state.handle_key(token, False)


# ---------------------------------------------------------------------------
# Key / button name resolution
# ---------------------------------------------------------------------------


class TokenResolutionTests(unittest.TestCase):
    def test_friendly_names(self):
        cases = {
            "w": "KEY_W",
            "W": "KEY_W",
            "a": "KEY_A",
            "1": "KEY_1",
            "0": "KEY_0",
            "f8": "KEY_F8",
            "F9": "KEY_F9",
            "space": "KEY_SPACE",
            "enter": "KEY_ENTER",
            "return": "KEY_ENTER",
            "esc": "KEY_ESC",
            "escape": "KEY_ESC",
            "tab": "KEY_TAB",
            "shift": "KEY_LEFTSHIFT",
            "left shift": "KEY_LEFTSHIFT",
            "right shift": "KEY_RIGHTSHIFT",
            "ctrl": "KEY_LEFTCTRL",
            "control": "KEY_LEFTCTRL",
            "alt": "KEY_LEFTALT",
            "alt gr": "KEY_RIGHTALT",
            "win": "KEY_LEFTMETA",
            "super": "KEY_LEFTMETA",
            "up": "KEY_UP",
            "down": "KEY_DOWN",
            "left": "KEY_LEFT",
            "right": "KEY_RIGHT",
            "page up": "KEY_PAGEUP",
            "pgdn": "KEY_PAGEDOWN",
            "delete": "KEY_DELETE",
            "del": "KEY_DELETE",
            "capslock": "KEY_CAPSLOCK",
            "kp5": "KEY_KP5",
            "kp enter": "KEY_KPENTER",
            "mouse_left": "BTN_LEFT",
            "mouse left": "BTN_LEFT",
            "LMB": "BTN_LEFT",
            "left click": "BTN_LEFT",
            "mouse_right": "BTN_RIGHT",
            "rmb": "BTN_RIGHT",
            "right click": "BTN_RIGHT",
            "mouse_middle": "BTN_MIDDLE",
            "mmb": "BTN_MIDDLE",
            "middle click": "BTN_MIDDLE",
            "mouse_side": "BTN_SIDE",
            "mouse_extra": "BTN_EXTRA",
            "wheel_up": "REL_WHEEL_UP",
            "wheel up": "REL_WHEEL_UP",
            "scroll down": "REL_WHEEL_DOWN",
            "-": "KEY_MINUS",
            "=": "KEY_EQUAL",
            "[": "KEY_LEFTBRACE",
            "]": "KEY_RIGHTBRACE",
            ";": "KEY_SEMICOLON",
            "'": "KEY_APOSTROPHE",
            ",": "KEY_COMMA",
            ".": "KEY_DOT",
            "/": "KEY_SLASH",
            "\\": "KEY_BACKSLASH",
            "`": "KEY_GRAVE",
        }
        for name, expected in cases.items():
            with self.subTest(name=name):
                self.assertEqual(resolve_token(name), expected)

    def test_canonical_names_and_case(self):
        self.assertEqual(resolve_token("KEY_W"), "KEY_W")
        self.assertEqual(resolve_token("key_w"), "KEY_W")
        self.assertEqual(resolve_token("BTN_LEFT"), "BTN_LEFT")
        self.assertEqual(resolve_token("btn_mouse"), "BTN_LEFT")
        self.assertEqual(resolve_token("REL_WHEEL_UP"), "REL_WHEEL_UP")
        self.assertEqual(resolve_token("rel_wheel_down"), "REL_WHEEL_DOWN")
        self.assertEqual(resolve_token("  space  "), "KEY_SPACE")

    def test_keyboard_names_win_compact_collisions(self):
        # "a" is the A key, not gamepad BTN_A; "left" is the arrow, not BTN_LEFT.
        self.assertEqual(resolve_token("a"), "KEY_A")
        self.assertEqual(resolve_token("left"), "KEY_LEFT")
        self.assertEqual(resolve_token("BTN_A"), "BTN_A")
        self.assertEqual(resolve_token("BTN_LEFT"), "BTN_LEFT")

    def test_unknown_names_raise(self):
        for bad in ("", "   ", "notakey", "f99", "banana", "mouse_9", 42, None):
            with self.subTest(bad=bad):
                with self.assertRaises(TokenError):
                    resolve_token(bad)

    def test_every_evdev_key_code_resolves_to_canonical_token(self):
        for code, token in CODE_TO_TOKEN.items():
            self.assertEqual(TOKEN_TO_CODE[token], code)
            self.assertEqual(resolve_token(token), token)
            self.assertTrue(token.startswith(("KEY_", "BTN_")))

    def test_token_display(self):
        self.assertEqual(token_display("KEY_F8"), "F8")
        self.assertEqual(token_display("KEY_LEFTSHIFT"), "LEFTSHIFT")
        self.assertEqual(token_display("REL_WHEEL_UP"), "Wheel up")
        self.assertEqual(token_display("REL_WHEEL_DOWN"), "Wheel down")


# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------


class ConfigTests(unittest.TestCase):
    def test_defaults_normalize_to_canonical_config(self):
        config = normalize_config(default_config(), resolve_token)
        self.assertEqual(config["version"], 1)
        self.assertTrue(config["notifications"])
        self.assertEqual(config["hotkeys"], {"toggle_capture": "KEY_F8", "quit": "KEY_F9"})
        self.assertEqual(config["bindings"]["a"], ["KEY_SPACE"])
        self.assertEqual(config["bindings"]["b"], ["KEY_LEFTSHIFT"])
        self.assertEqual(config["bindings"]["x"], ["KEY_E"])
        self.assertEqual(config["bindings"]["y"], ["KEY_Q"])
        self.assertEqual(config["bindings"]["lb"], ["KEY_R"])
        self.assertEqual(config["bindings"]["rb"], ["KEY_F"])
        self.assertEqual(config["bindings"]["lt"], ["BTN_RIGHT"])
        self.assertEqual(config["bindings"]["rt"], ["BTN_LEFT"])
        self.assertEqual(config["bindings"]["l3"], ["KEY_V"])
        self.assertEqual(config["bindings"]["r3"], ["BTN_MIDDLE", "KEY_C"])
        self.assertEqual(config["bindings"]["back"], ["KEY_TAB"])
        self.assertEqual(config["bindings"]["start"], ["KEY_ESC", "KEY_ENTER"])
        self.assertEqual(config["bindings"]["guide"], ["KEY_G"])
        self.assertEqual(config["bindings"]["dpad_up"], ["KEY_UP", "REL_WHEEL_UP"])
        self.assertEqual(config["bindings"]["dpad_down"], ["KEY_DOWN", "REL_WHEEL_DOWN"])
        self.assertEqual(config["bindings"]["dpad_left"], ["KEY_LEFT"])
        self.assertEqual(config["bindings"]["dpad_right"], ["KEY_RIGHT"])
        self.assertEqual(config["bindings"]["ls_up"], ["KEY_W"])
        self.assertEqual(config["bindings"]["ls_down"], ["KEY_S"])
        self.assertEqual(config["bindings"]["ls_left"], ["KEY_A"])
        self.assertEqual(config["bindings"]["ls_right"], ["KEY_D"])
        for action in ("rs_up", "rs_down", "rs_left", "rs_right"):
            self.assertEqual(config["bindings"][action], [])
        self.assertEqual(set(config["bindings"]), set(ACTIONS))
        for tokens in config["bindings"].values():
            for token in tokens:
                self.assertEqual(resolve_token(token), token)
        self.assertEqual(config["mouse"]["deadzone"], 0.12)
        self.assertEqual(config["browser"]["kick_strength"], 0.6)

    def test_default_config_constant_not_mutated(self):
        before = copy.deepcopy(DEFAULT_CONFIG)
        normalize_config(default_config(), resolve_token)
        self.assertEqual(DEFAULT_CONFIG, before)

    def test_partial_bindings_keep_defaults_and_empty_list_is_respected(self):
        config = normalize_config(
            {"bindings": {"a": ["enter"], "guide": [], "dpad_up": ["e"]}}, resolve_token
        )
        self.assertEqual(config["bindings"]["a"], ["KEY_ENTER"])
        self.assertEqual(config["bindings"]["guide"], [])
        self.assertEqual(config["bindings"]["dpad_up"], ["KEY_E"])  # default wheel binding replaced
        self.assertEqual(config["bindings"]["b"], ["KEY_LEFTSHIFT"])  # untouched default
        self.assertEqual(config["hotkeys"]["toggle_capture"], "KEY_F8")
        self.assertEqual(config["mouse"]["sensitivity"], DEFAULT_CONFIG["mouse"]["sensitivity"])

    def test_single_string_binding_and_duplicates(self):
        config = normalize_config({"bindings": {"a": "j", "b": ["k", "k", "KEY_K"]}}, resolve_token)
        self.assertEqual(config["bindings"]["a"], ["KEY_J"])
        self.assertEqual(config["bindings"]["b"], ["KEY_K"])

    def test_unknown_action_rejected(self):
        with self.assertRaises(ConfigError) as ctx:
            normalize_config({"bindings": {"jump": ["space"]}}, resolve_token)
        self.assertIn("jump", str(ctx.exception))
        self.assertIn("valid actions", str(ctx.exception))

    def test_unknown_key_rejected(self):
        with self.assertRaises(ConfigError) as ctx:
            normalize_config({"bindings": {"a": ["nope"]}}, resolve_token)
        message = str(ctx.exception)
        self.assertIn("bindings.a", message)
        self.assertIn("nope", message)

    def test_binding_value_type_checked(self):
        with self.assertRaises(ConfigError):
            normalize_config({"bindings": {"a": 5}}, resolve_token)
        with self.assertRaises(ConfigError):
            normalize_config({"bindings": []}, resolve_token)
        with self.assertRaises(ConfigError):
            normalize_config({"bindings": {"a": [5]}}, resolve_token)

    def test_hotkey_validation(self):
        for raw in (
            {"hotkeys": {"toggle_capture": "mouse_left"}},
            {"hotkeys": {"quit": "wheel_up"}},
            {"hotkeys": {"toggle_capture": "f8", "quit": "f8"}},
            {"hotkeys": {"toggle_capture": "nope"}},
            {"hotkeys": "f8"},
        ):
            with self.subTest(raw=raw):
                with self.assertRaises(ConfigError):
                    normalize_config(raw, resolve_token)

    def test_cannot_bind_a_hotkey_key_to_an_action(self):
        with self.assertRaises(ConfigError) as ctx:
            normalize_config({"bindings": {"a": ["f8"]}}, resolve_token)
        self.assertIn("hotkeys.toggle_capture", str(ctx.exception))
        with self.assertRaises(ConfigError) as ctx:
            normalize_config({"bindings": {"a": ["f10"]}, "hotkeys": {"quit": "f10"}}, resolve_token)
        self.assertIn("hotkeys.quit", str(ctx.exception))
        # moving the hotkey away frees the old key for bindings
        config = normalize_config({"bindings": {"a": ["f9"]}, "hotkeys": {"quit": "f10"}}, resolve_token)
        self.assertEqual(config["bindings"]["a"], ["KEY_F9"])

    def test_hotkeys_can_be_changed_and_freed_key_reused(self):
        config = normalize_config(
            {"hotkeys": {"toggle_capture": "f7", "quit": "f10"}, "bindings": {"a": ["f8"]}},
            resolve_token,
        )
        self.assertEqual(config["hotkeys"], {"toggle_capture": "KEY_F7", "quit": "KEY_F10"})
        self.assertEqual(config["bindings"]["a"], ["KEY_F8"])

    def test_mouse_section_validation(self):
        bad_values = [
            {"sensitivity": 0},
            {"sensitivity": -0.1},
            {"sensitivity": 2.0},
            {"sensitivity": True},
            {"sensitivity": "fast"},
            {"decay": 0},
            {"decay": -1},
            {"decay": 500},
            {"deadzone": -0.01},
            {"deadzone": 0.95},
            {"invert_y": "yes"},
            {"wheel_pulse_ms": 5},
            {"wheel_pulse_ms": 5000},
        ]
        for mouse in bad_values:
            with self.subTest(mouse=mouse):
                with self.assertRaises(ConfigError):
                    normalize_config({"mouse": mouse}, resolve_token)
        config = normalize_config({"mouse": {"sensitivity": 0.02, "deadzone": 0, "invert_y": True}}, resolve_token)
        self.assertEqual(config["mouse"]["sensitivity"], 0.02)
        self.assertEqual(config["mouse"]["deadzone"], 0.0)
        self.assertTrue(config["mouse"]["invert_y"])
        self.assertEqual(config["mouse"]["decay"], DEFAULT_CONFIG["mouse"]["decay"])

    def test_browser_section_validation(self):
        for browser in (
            {"kick_strength": 0.5},
            {"kick_strength": 0.4},
            {"kick_strength": 1.2},
            {"kick_strength": "strong"},
            {"kick_on_capture": 1},
            {"kick_on_start": "yes"},
            {"kick_ms": 5},
            {"kick_ms": 5000},
            {"kick_start_delay_ms": -1},
            {"kick_start_delay_ms": 20000},
            {"kick_interval_ms": -1},
            {"kick_interval_ms": 70000},
            {"kick_interval_ms": "often"},
        ):
            with self.subTest(browser=browser):
                with self.assertRaises(ConfigError):
                    normalize_config({"browser": browser}, resolve_token)
        config = normalize_config(
            {"browser": {"kick_strength": 0.55, "kick_on_capture": False, "kick_on_start": False}},
            resolve_token,
        )
        self.assertEqual(config["browser"]["kick_strength"], 0.55)
        self.assertFalse(config["browser"]["kick_on_capture"])
        self.assertFalse(config["browser"]["kick_on_start"])
        default_browser = normalize_config(default_config(), resolve_token)["browser"]
        self.assertEqual(default_browser["kick_interval_ms"], 2000)
        off = normalize_config({"browser": {"kick_interval_ms": 0}}, resolve_token)
        self.assertEqual(off["browser"]["kick_interval_ms"], 0)

    def test_version_and_notifications_validation(self):
        with self.assertRaises(ConfigError):
            normalize_config({"version": 2}, resolve_token)
        with self.assertRaises(ConfigError):
            normalize_config({"notifications": "yes"}, resolve_token)
        with self.assertRaises(ConfigError):
            normalize_config([], resolve_token)

    def test_load_create_save_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "controller_config.json")
            config, created = load_or_create_config(path, resolve_token)
            self.assertTrue(created)
            self.assertTrue(os.path.exists(path))
            with open(path, "r", encoding="utf-8") as handle:
                on_disk = json.load(handle)
            self.assertEqual(on_disk, config)
            self.assertEqual(on_disk["hotkeys"]["toggle_capture"], "KEY_F8")

            config2, created2 = load_or_create_config(path, resolve_token)
            self.assertFalse(created2)
            self.assertEqual(config2, config)

            config2["bindings"]["a"] = ["KEY_ENTER"]
            save_config(path, config2)
            self.assertEqual(load_config(path, resolve_token), config2)
            # no temp files left behind
            self.assertEqual(sorted(os.listdir(tmp)), ["controller_config.json"])

    def test_load_friendly_user_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "config.json")
            with open(path, "w", encoding="utf-8") as handle:
                json.dump({"bindings": {"a": ["j", "enter"]}, "hotkeys": {"quit": "f10"}}, handle)
            config = load_config(path, resolve_token)
            self.assertEqual(config["bindings"]["a"], ["KEY_J", "KEY_ENTER"])
            self.assertEqual(config["hotkeys"], {"toggle_capture": "KEY_F8", "quit": "KEY_F10"})

    def test_load_errors(self):
        with tempfile.TemporaryDirectory() as tmp:
            missing = os.path.join(tmp, "nope.json")
            with self.assertRaises(FileNotFoundError):
                load_config(missing, resolve_token)
            broken = os.path.join(tmp, "broken.json")
            with open(broken, "w", encoding="utf-8") as handle:
                handle.write("{not json")
            with self.assertRaises(ConfigError):
                load_config(broken, resolve_token)


# ---------------------------------------------------------------------------
# ControllerState
# ---------------------------------------------------------------------------


class ControllerStateTests(unittest.TestCase):
    def test_neutral_state(self):
        state, _ = state_with()
        self.assertEqual(state.pad_state(), NEUTRAL_PAD)
        self.assertEqual(state.pressed_tokens, frozenset())
        self.assertEqual(state.mouse_accumulator, (0.0, 0.0))

    def test_left_stick_wasd(self):
        state, _ = state_with()
        down(state, "KEY_W")
        self.assertEqual(state.pad_state().ly, 1.0)
        self.assertEqual(state.pad_state().lx, 0.0)
        up(state, "KEY_W")
        self.assertEqual(state.pad_state().ly, 0.0)

        down(state, "KEY_S")
        self.assertEqual(state.pad_state().ly, -1.0)
        up(state, "KEY_S")
        down(state, "KEY_A")
        self.assertEqual(state.pad_state().lx, -1.0)
        self.assertEqual(state.pad_state().ly, 0.0)
        up(state, "KEY_A")
        down(state, "KEY_D")
        self.assertEqual(state.pad_state().lx, 1.0)
        up(state, "KEY_D")
        self.assertEqual(state.pad_state(), NEUTRAL_PAD)

    def test_left_stick_diagonal_is_normalised(self):
        state, _ = state_with()
        down(state, "KEY_W")
        down(state, "KEY_D")
        pad = state.pad_state()
        self.assertAlmostEqual(pad.lx, math.sqrt(0.5), places=6)
        self.assertAlmostEqual(pad.ly, math.sqrt(0.5), places=6)
        self.assertAlmostEqual(math.hypot(pad.lx, pad.ly), 1.0, places=6)
        # opposite directions cancel out (up + down cancel -> pure right)
        down(state, "KEY_S")
        pad = state.pad_state()
        self.assertEqual((pad.lx, pad.ly), (1.0, 0.0))

    def test_default_buttons(self):
        cases = {
            "KEY_SPACE": {"a"},
            "KEY_LEFTSHIFT": {"b"},
            "KEY_E": {"x"},
            "KEY_Q": {"y"},
            "KEY_R": {"lb"},
            "KEY_F": {"rb"},
            "KEY_TAB": {"back"},
            "KEY_ESC": {"start"},
            "KEY_ENTER": {"start"},
            "KEY_G": {"guide"},
            "KEY_V": {"l3"},
            "KEY_C": {"r3"},
            "BTN_MIDDLE": {"r3"},
            "KEY_UP": {"dpad_up"},
            "KEY_DOWN": {"dpad_down"},
            "KEY_LEFT": {"dpad_left"},
            "KEY_RIGHT": {"dpad_right"},
        }
        state, _ = state_with()
        for token, expected in cases.items():
            with self.subTest(token=token):
                down(state, token)
                pad = state.pad_state()
                self.assertEqual(set(pad.buttons), expected)
                self.assertEqual((pad.lt, pad.rt), (0.0, 0.0))
                self.assertEqual((pad.lx, pad.ly, pad.rx, pad.ry), (0.0, 0.0, 0.0, 0.0))
                up(state, token)
                self.assertEqual(state.pad_state(), NEUTRAL_PAD)

    def test_triggers(self):
        state, _ = state_with()
        down(state, "BTN_LEFT")
        pad = state.pad_state()
        self.assertEqual(pad.rt, 1.0)
        self.assertEqual(pad.lt, 0.0)
        self.assertEqual(pad.buttons, frozenset())
        up(state, "BTN_LEFT")
        down(state, "BTN_RIGHT")
        pad = state.pad_state()
        self.assertEqual(pad.lt, 1.0)
        self.assertEqual(pad.rt, 0.0)
        up(state, "BTN_RIGHT")
        self.assertEqual(state.pad_state(), NEUTRAL_PAD)

    def test_wheel_pulses_dpad_up_and_down(self):
        state, _ = state_with()
        state.handle_wheel("up", 0.07)
        self.assertIn("dpad_up", state.pad_state().buttons)
        self.assertNotIn("dpad_down", state.pad_state().buttons)
        state.tick(0.03)
        self.assertIn("dpad_up", state.pad_state().buttons)
        state.tick(0.05)
        self.assertEqual(state.pad_state(), NEUTRAL_PAD)

        state.handle_wheel("down", 0.07)
        self.assertIn("dpad_down", state.pad_state().buttons)
        state.tick(0.08)
        self.assertEqual(state.pad_state(), NEUTRAL_PAD)

    def test_wheel_pulse_extends_not_resets_downwards(self):
        state, _ = state_with()
        state.handle_wheel("up", 0.10)
        state.tick(0.06)
        state.handle_wheel("up", 0.02)  # shorter than the remaining 0.04
        state.tick(0.03)
        self.assertIn("dpad_up", state.pad_state().buttons)
        state.tick(0.02)
        self.assertNotIn("dpad_up", state.pad_state().buttons)

    def test_wheel_can_be_pulsed_to_any_action(self):
        state, _ = state_with(
            bindings={"dpad_up": [], "dpad_down": [], "a": ["REL_WHEEL_UP"], "b": ["wheel_down"]}
        )
        state.handle_wheel("up", 0.05)
        self.assertEqual(set(state.pad_state().buttons), {"a"})
        state.tick(0.06)
        state.handle_wheel("down", 0.05)
        self.assertEqual(set(state.pad_state().buttons), {"b"})
        with self.assertRaises(ValueError):
            state.handle_wheel("sideways", 0.05)

    def test_unbound_wheel_does_nothing(self):
        state, _ = state_with(bindings={"dpad_up": ["up"]})
        state.handle_wheel("up", 0.1)
        down(state, "KEY_UP")
        self.assertEqual(set(state.pad_state().buttons), {"dpad_up"})
        up(state, "KEY_UP")
        self.assertEqual(state.pad_state(), NEUTRAL_PAD)

    def test_multiple_inputs_per_action(self):
        state, _ = state_with(bindings={"a": ["j", "k"]})
        down(state, "KEY_J")
        self.assertIn("a", state.pad_state().buttons)
        down(state, "KEY_K")
        up(state, "KEY_J")
        self.assertIn("a", state.pad_state().buttons)  # K still held
        up(state, "KEY_K")
        self.assertEqual(state.pad_state(), NEUTRAL_PAD)

    def test_one_input_can_trigger_multiple_actions(self):
        state, _ = state_with(bindings={"a": ["j"], "b": ["j"], "lb": ["j"]})
        down(state, "KEY_J")
        self.assertEqual(set(state.pad_state().buttons), {"a", "b", "lb"})
        up(state, "KEY_J")
        self.assertEqual(state.pad_state(), NEUTRAL_PAD)

    def test_custom_remap(self):
        state, _ = state_with(bindings={"a": ["j"], "ls_up": ["i"], "rs_left": ["k"], "lt": ["mouse_left"]})
        down(state, "KEY_SPACE")  # no longer bound
        self.assertEqual(state.pad_state(), NEUTRAL_PAD)
        up(state, "KEY_SPACE")
        down(state, "KEY_J")
        self.assertEqual(set(state.pad_state().buttons), {"a"})
        up(state, "KEY_J")
        down(state, "KEY_I")
        self.assertEqual(state.pad_state().ly, 1.0)
        up(state, "KEY_I")
        down(state, "KEY_K")
        self.assertEqual(state.pad_state().rx, -1.0)
        up(state, "KEY_K")
        down(state, "BTN_LEFT")
        self.assertEqual(state.pad_state().lt, 1.0)
        up(state, "BTN_LEFT")
        self.assertEqual(state.pad_state(), NEUTRAL_PAD)

    def test_mouse_motion_right_stick(self):
        state, _ = state_with()
        state.handle_motion(50, 0)  # 0.5 stick units before deadzone
        pad = state.pad_state()
        expected = (0.5 - 0.12) / (1.0 - 0.12)
        self.assertAlmostEqual(pad.rx, expected, places=6)
        self.assertAlmostEqual(pad.ry, 0.0, places=6)
        self.assertEqual(state.mouse_accumulator, (0.5, 0.0))

        # mouse down (+dy) pushes the stick down (negative ry)
        state.reset_inputs()
        state.handle_motion(0, 50)
        self.assertAlmostEqual(state.pad_state().ry, -expected, places=6)
        self.assertAlmostEqual(state.pad_state().rx, 0.0, places=6)

    def test_mouse_invert_y(self):
        state, _ = state_with(mouse={"invert_y": True})
        state.handle_motion(0, 50)
        self.assertGreater(state.pad_state().ry, 0.4)

    def test_mouse_deadzone(self):
        state, _ = state_with()
        state.handle_motion(11, 0)  # 0.11 sticks units < 0.12 deadzone
        self.assertEqual((state.pad_state().rx, state.pad_state().ry), (0.0, 0.0))
        state.handle_motion(2, 0)  # 0.13 > deadzone
        self.assertGreater(state.pad_state().rx, 0.0)
        self.assertLess(state.pad_state().rx, 0.02)

    def test_mouse_radial_deadzone_and_direction(self):
        state, _ = state_with()
        state.handle_motion(30, -40)  # accum (0.3, +0.4) => mag 0.5, direction (0.6, +0.8)
        pad = state.pad_state()
        scale = (0.5 - 0.12) / 0.88
        self.assertAlmostEqual(pad.rx, 0.6 * scale, places=6)
        self.assertAlmostEqual(pad.ry, 0.8 * scale, places=6)

    def test_mouse_accumulator_clamped(self):
        state, _ = state_with()
        state.handle_motion(10_000, 0)
        self.assertEqual(state.mouse_accumulator, (1.0, 0.0))
        self.assertAlmostEqual(state.pad_state().rx, 1.0, places=6)
        state.handle_motion(-10_000, 0)
        self.assertEqual(state.mouse_accumulator, (-1.0, 0.0))
        self.assertAlmostEqual(state.pad_state().rx, -1.0, places=6)

    def test_mouse_decay(self):
        state, _ = state_with(mouse={"decay": 10.0, "sensitivity": 0.01, "deadzone": 0.12})
        state.handle_motion(50, 0)  # accum 0.5
        state.tick(0.1)
        accum = 0.5 * math.exp(-1.0)
        self.assertAlmostEqual(state.mouse_accumulator[0], accum, places=6)
        self.assertAlmostEqual(state.pad_state().rx, (accum - 0.12) / 0.88, places=6)
        state.tick(0.8)
        self.assertEqual(state.mouse_accumulator, (0.0, 0.0))  # snapped below epsilon
        self.assertEqual(state.pad_state().rx, 0.0)
        # non-positive dt is ignored
        state.handle_motion(50, 0)
        state.tick(0.0)
        state.tick(-1.0)
        self.assertEqual(state.mouse_accumulator, (0.5, 0.0))

    def test_mouse_plus_keyboard_right_stick(self):
        state, _ = state_with(bindings={"rs_left": ["j"]})
        down(state, "KEY_J")
        state.handle_motion(50, 0)  # +0.4318 deflection
        self.assertAlmostEqual(state.pad_state().rx, -1.0 + (0.5 - 0.12) / 0.88, places=6)
        state.handle_motion(-10_000, 0)
        self.assertEqual(state.pad_state().rx, -1.0)  # clamped
        up(state, "KEY_J")
        self.assertAlmostEqual(state.pad_state().rx, -1.0, places=6)

    def test_hotkeys_are_reported_on_edges_only(self):
        state, _ = state_with()
        self.assertEqual(state.hotkey_tokens, frozenset({"KEY_F8", "KEY_F9"}))
        self.assertEqual(state.toggle_token, "KEY_F8")
        self.assertEqual(state.quit_token, "KEY_F9")

        self.assertEqual(down(state, "KEY_F8"), "toggle_capture")
        self.assertIsNone(down(state, "KEY_F8"))  # still held: no second toggle
        self.assertIsNone(up(state, "KEY_F8"))
        self.assertIsNone(up(state, "KEY_F8"))  # stray release
        self.assertEqual(down(state, "KEY_F8"), "toggle_capture")
        up(state, "KEY_F8")

        self.assertEqual(down(state, "KEY_F9"), "quit")
        self.assertIsNone(down(state, "KEY_F9"))
        self.assertIsNone(up(state, "KEY_F9"))

        # hotkeys never trigger pad actions or show up as pressed
        self.assertEqual(state.pad_state(), NEUTRAL_PAD)
        self.assertEqual(state.pressed_tokens, frozenset())

    def test_custom_hotkeys(self):
        state, _ = state_with(hotkeys={"toggle_capture": "f7", "quit": "f11"})
        self.assertIsNone(down(state, "KEY_F8"))
        self.assertEqual(down(state, "KEY_F7"), "toggle_capture")
        up(state, "KEY_F7")
        self.assertEqual(down(state, "KEY_F11"), "quit")

    def test_unbound_and_unknown_tokens_are_ignored(self):
        state, _ = state_with()
        down(state, "KEY_Z")
        down(state, "NOT_A_TOKEN")
        self.assertEqual(state.pad_state(), NEUTRAL_PAD)
        self.assertEqual(state.pressed_tokens, frozenset())

    def test_reset_inputs_clears_everything(self):
        state, _ = state_with()
        down(state, "KEY_W")
        down(state, "KEY_SPACE")
        state.handle_motion(80, 20)
        state.handle_wheel("up", 0.2)
        self.assertEqual(down(state, "KEY_F8"), "toggle_capture")
        self.assertNotEqual(state.pad_state(), NEUTRAL_PAD)

        state.reset_inputs()
        self.assertEqual(state.pad_state(), NEUTRAL_PAD)
        self.assertEqual(state.pressed_tokens, frozenset())
        self.assertEqual(state.mouse_accumulator, (0.0, 0.0))
        # hotkey edge state was cleared too: a fresh press reports the edge again
        self.assertEqual(down(state, "KEY_F8"), "toggle_capture")

    def test_tick_pulses_survive_levels(self):
        state, _ = state_with()
        state.handle_wheel("up", 0.1)
        for _ in range(5):
            state.tick(0.01)
            self.assertIn("dpad_up", state.pad_state().buttons)
        state.tick(0.06)
        self.assertNotIn("dpad_up", state.pad_state().buttons)

    def test_pad_state_is_immutable_snapshot(self):
        state, _ = state_with()
        down(state, "KEY_SPACE")
        first = state.pad_state()
        self.assertIsInstance(first, PadState)
        up(state, "KEY_SPACE")
        self.assertEqual(first.buttons, frozenset({"a"}))
        self.assertEqual(state.pad_state(), NEUTRAL_PAD)


if __name__ == "__main__":
    unittest.main()
