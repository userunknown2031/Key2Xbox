"""End-to-end tests: virtual_controller.py + uinput test keyboard/mouse + real pad.

These tests run the real program against the real Linux input stack:

* a uinput keyboard and mouse (named "VC Test ...") are created after the
  program starts, so hot-plug discovery is exercised;
* the program is started with ``--device "vc test"`` so it only opens/grabs
  those synthetic devices -- the real keyboard and mouse of the desktop are
  never grabbed and every injected key press reaches the program;
* the resulting virtual Xbox 360 pad is inspected through its evdev node.
"""

from __future__ import annotations

import os
import tempfile
import time
import unittest

import evdev
from evdev import ecodes

from tests._support import (
    AppProcess,
    make_test_config,
    make_test_keyboard,
    make_test_mouse,
    move_mouse,
    is_centred_axis,
    is_neutral_pad,
    read_pad,
    key_down,
    key_up,
    tap_key,
    virtual_pad_paths,
    wait_for_pad_node,
    wait_pad,
    wait_until,
)


class ControllerIntegrationTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="vc-it-")
        self.addCleanup(self._cleanup)
        config_path = os.path.join(self._tmp.name, "controller_config.json")
        make_test_config(config_path)

        self.process = AppProcess(
            ["--config", config_path, "--device", "vc test", "--no-notify"]
        )
        mark = self.process.mark()
        self.pad_path = wait_for_pad_node(6.0)
        self.process.wait_for("Virtual Xbox 360 pad ready", 6.0, since=mark)

        # Create the test devices only after the program is up (hot-plug path).
        mark = self.process.mark()
        self.kb = make_test_keyboard("VC Test Keyboard")
        self.mouse = make_test_mouse("VC Test Mouse")
        self.process.wait_for("[keyboard] using 'VC Test Keyboard'", 6.0, since=mark)
        self.process.wait_for("[mouse] using 'VC Test Mouse'", 6.0, since=mark)

    def _cleanup(self):
        if getattr(self, "process", None) is not None:
            self.process.stop()
        for name in ("kb", "mouse", "kb2"):
            ui = getattr(self, name, None)
            if ui is not None:
                try:
                    ui.close()
                except Exception:
                    pass
                setattr(self, name, None)
        self._tmp.cleanup()

    # -- helpers -----------------------------------------------------------
    def capture_on(self):
        mark = self.process.mark()
        tap_key(self.kb, ecodes.KEY_F8, hold=0.08)
        self.process.wait_for("[capture] ON", 4.0, since=mark)
        self.process.wait_for("[keyboard] grabbed 'VC Test Keyboard'", 4.0, since=mark)
        self.process.wait_for("[mouse] grabbed 'VC Test Mouse'", 4.0, since=mark)

    def capture_off(self):
        mark = self.process.mark()
        tap_key(self.kb, ecodes.KEY_F8, hold=0.08)
        self.process.wait_for("[capture] OFF", 4.0, since=mark)
        self.process.wait_for("[mouse] released 'VC Test Mouse'", 4.0, since=mark)

    def assert_grab(self, ui, should_succeed: bool):
        probe = evdev.InputDevice(ui.device.path, readonly=True)
        try:
            if should_succeed:
                probe.grab()
                probe.ungrab()
            else:
                with self.assertRaises(OSError):
                    probe.grab()
        finally:
            probe.close()

    def assert_neutral(self, timeout=2.0):
        values, keys = wait_pad(
            self.pad_path,
            is_neutral_pad,
            timeout=timeout,
            what="neutral pad",
        )
        self.assertEqual(keys, set())
        for axis, value in values.items():
            self.assertTrue(
                is_centred_axis(axis, value), f"{axis}={value} is not centred"
            )

    # -- tests -------------------------------------------------------------
    def test_capture_grab_left_stick_buttons_and_release(self):
        self.assert_neutral()
        self.assert_grab(self.kb, True)  # not captured yet

        self.capture_on()
        self.assert_grab(self.kb, False)
        self.assert_grab(self.mouse, False)

        # W -> left stick up (raw evdev ABS_Y is negative for up)
        key_down(self.kb, ecodes.KEY_W)
        values, _ = wait_pad(self.pad_path, lambda v, k: v["ABS_Y"] <= -30000, what="W -> stick up")
        self.assertEqual(values["ABS_X"], 0)
        key_up(self.kb, ecodes.KEY_W)
        self.assert_neutral()

        # D -> left stick right
        key_down(self.kb, ecodes.KEY_D)
        values, _ = wait_pad(self.pad_path, lambda v, k: v["ABS_X"] >= 30000, what="D -> stick right")
        self.assertIn(values["ABS_Y"], (-1, 0))
        key_up(self.kb, ecodes.KEY_D)
        self.assert_neutral()

        # W + D -> normalised diagonal
        key_down(self.kb, ecodes.KEY_W)
        key_down(self.kb, ecodes.KEY_D)
        wait_pad(
            self.pad_path,
            lambda v, k: abs(abs(v["ABS_X"]) - 23170) <= 5 and abs(abs(v["ABS_Y"]) - 23170) <= 5,
            what="W+D -> diagonal",
        )
        key_up(self.kb, ecodes.KEY_W)
        key_up(self.kb, ecodes.KEY_D)
        self.assert_neutral()

        # Space -> A button
        key_down(self.kb, ecodes.KEY_SPACE)
        wait_pad(self.pad_path, lambda v, k: ecodes.BTN_SOUTH in k, what="Space -> A")
        key_up(self.kb, ecodes.KEY_SPACE)
        wait_pad(self.pad_path, lambda v, k: ecodes.BTN_SOUTH not in k, what="A released")

        # Left mouse button -> RT (ABS_RZ), right mouse button -> LT (ABS_Z)
        self.mouse.write(ecodes.EV_KEY, ecodes.BTN_LEFT, 1)
        self.mouse.syn()
        wait_pad(self.pad_path, lambda v, k: v["ABS_RZ"] == 255 and v["ABS_Z"] == 0, what="LMB -> RT")
        self.mouse.write(ecodes.EV_KEY, ecodes.BTN_LEFT, 0)
        self.mouse.syn()
        wait_pad(self.pad_path, lambda v, k: v["ABS_RZ"] == 0, what="RT released")

        self.mouse.write(ecodes.EV_KEY, ecodes.BTN_RIGHT, 1)
        self.mouse.syn()
        wait_pad(self.pad_path, lambda v, k: v["ABS_Z"] == 255 and v["ABS_RZ"] == 0, what="RMB -> LT")
        self.mouse.write(ecodes.EV_KEY, ecodes.BTN_RIGHT, 0)
        self.mouse.syn()
        wait_pad(self.pad_path, lambda v, k: v["ABS_Z"] == 0, what="LT released")

        # F8 again -> capture OFF, grabs released, pad neutral
        self.capture_off()
        self.assert_grab(self.kb, True)
        self.assert_grab(self.mouse, True)
        self.assert_neutral()

        # and capture can be enabled again
        self.capture_on()
        key_down(self.kb, ecodes.KEY_W)
        wait_pad(self.pad_path, lambda v, k: v["ABS_Y"] <= -30000, what="W after re-capture")
        key_up(self.kb, ecodes.KEY_W)
        self.assert_neutral()

    def test_mouse_right_stick_decay_wheel_and_dpad(self):
        self.capture_on()

        # Mouse right/up -> right stick right/up, then decays back to centre.
        move_mouse(self.mouse, dx=60, dy=-50)
        values, _ = wait_pad(
            self.pad_path,
            lambda v, k: v["ABS_RX"] > 3000 and v["ABS_RY"] < -1000,
            what="mouse motion -> right stick",
        )
        self.assertLess(values["ABS_RX"], 32767)
        wait_pad(
            self.pad_path,
            lambda v, k: is_centred_axis("ABS_RX", v["ABS_RX"])
            and is_centred_axis("ABS_RY", v["ABS_RY"]),
            timeout=2.5,
            what="right stick decay to centre",
        )

        # Downward mouse motion -> right stick down (raw ABS_RY positive).
        move_mouse(self.mouse, dy=80)
        wait_pad(self.pad_path, lambda v, k: v["ABS_RY"] > 3000, what="mouse down -> stick down")
        wait_pad(
            self.pad_path,
            lambda v, k: is_centred_axis("ABS_RY", v["ABS_RY"]),
            timeout=2.5,
            what="decay (down)",
        )

        # Wheel up -> D-pad up (pulse), then released.
        move_mouse(self.mouse, wheel=1)
        wait_pad(self.pad_path, lambda v, k: v["ABS_HAT0Y"] == -1, what="wheel up -> D-pad up")
        wait_pad(self.pad_path, lambda v, k: v["ABS_HAT0Y"] == 0, timeout=2.0, what="D-pad up released")

        # Wheel down -> D-pad down (pulse).
        move_mouse(self.mouse, wheel=-1)
        wait_pad(self.pad_path, lambda v, k: v["ABS_HAT0Y"] == 1, what="wheel down -> D-pad down")
        wait_pad(self.pad_path, lambda v, k: v["ABS_HAT0Y"] == 0, timeout=2.0, what="D-pad down released")

        # Arrow keys -> D-pad, D-pad left/right on HAT0X.
        key_down(self.kb, ecodes.KEY_LEFT)
        wait_pad(self.pad_path, lambda v, k: v["ABS_HAT0X"] == -1, what="Left arrow -> D-pad left")
        key_up(self.kb, ecodes.KEY_LEFT)
        wait_pad(self.pad_path, lambda v, k: v["ABS_HAT0X"] == 0, what="D-pad left released")

        key_down(self.kb, ecodes.KEY_RIGHT)
        wait_pad(self.pad_path, lambda v, k: v["ABS_HAT0X"] == 1, what="Right arrow -> D-pad right")
        key_up(self.kb, ecodes.KEY_RIGHT)

        key_down(self.kb, ecodes.KEY_UP)
        wait_pad(self.pad_path, lambda v, k: v["ABS_HAT0Y"] == -1, what="Up arrow -> D-pad up")
        key_up(self.kb, ecodes.KEY_UP)

        key_down(self.kb, ecodes.KEY_DOWN)
        wait_pad(self.pad_path, lambda v, k: v["ABS_HAT0Y"] == 1, what="Down arrow -> D-pad down")
        key_up(self.kb, ecodes.KEY_DOWN)
        self.assert_neutral()

    def test_button_bindings_hotplug_and_quit_hotkey(self):
        self.capture_on()

        # Default keyboard bindings (raw joydev/evdev button codes on the pad).
        bindings = {
            ecodes.KEY_LEFTSHIFT: ecodes.BTN_EAST,  # B
            ecodes.KEY_E: ecodes.BTN_NORTH,  # X
            ecodes.KEY_Q: ecodes.BTN_WEST,  # Y
            ecodes.KEY_R: ecodes.BTN_TL,  # LB
            ecodes.KEY_F: ecodes.BTN_TR,  # RB
            ecodes.KEY_V: ecodes.BTN_THUMBL,  # L3
            ecodes.KEY_C: ecodes.BTN_THUMBR,  # R3
            ecodes.KEY_G: ecodes.BTN_MODE,  # Guide
            ecodes.KEY_TAB: ecodes.BTN_SELECT,  # Back
            ecodes.KEY_ENTER: ecodes.BTN_START,  # Start
            ecodes.KEY_ESC: ecodes.BTN_START,  # Start
        }
        for key, button in bindings.items():
            with self.subTest(key=key):
                key_down(self.kb, key)
                wait_pad(self.pad_path, lambda v, k, b=button: b in k, what=f"{key} -> {button}")
                key_up(self.kb, key)
                wait_pad(self.pad_path, lambda v, k, b=button: b not in k, what=f"{button} released")

        # Middle mouse button -> R3
        self.mouse.write(ecodes.EV_KEY, ecodes.BTN_MIDDLE, 1)
        self.mouse.syn()
        wait_pad(self.pad_path, lambda v, k: ecodes.BTN_THUMBR in k, what="MMB -> R3")
        self.mouse.write(ecodes.EV_KEY, ecodes.BTN_MIDDLE, 0)
        self.mouse.syn()
        wait_pad(self.pad_path, lambda v, k: ecodes.BTN_THUMBR not in k, what="R3 released")

        # Hot-plug a second keyboard while capture is ON: grabbed and mapped.
        mark = self.process.mark()
        self.kb2 = make_test_keyboard("VC Test Keyboard 2")
        self.process.wait_for("[keyboard] using 'VC Test Keyboard 2'", 5.0, since=mark)
        self.process.wait_for("[keyboard] grabbed 'VC Test Keyboard 2'", 4.0, since=mark)
        key_down(self.kb2, ecodes.KEY_SPACE)
        wait_pad(self.pad_path, lambda v, k: ecodes.BTN_SOUTH in k, what="Space on second keyboard -> A")
        key_up(self.kb2, ecodes.KEY_SPACE)
        wait_pad(self.pad_path, lambda v, k: ecodes.BTN_SOUTH not in k, what="A released")

        # Unplug the second keyboard: dropped without killing the controller.
        mark = self.process.mark()
        self.kb2.close()
        self.kb2 = None
        self.process.wait_for("dropped 'VC Test Keyboard 2'", 5.0, since=mark)
        key_down(self.kb, ecodes.KEY_SPACE)
        wait_pad(self.pad_path, lambda v, k: ecodes.BTN_SOUTH in k, what="first keyboard still works")
        key_up(self.kb, ecodes.KEY_SPACE)

        # F9 quits while captured: grabs released, pad removed, exit code 0.
        mark = self.process.mark()
        tap_key(self.kb, ecodes.KEY_F9, hold=0.08)
        rc = self.process.wait(6.0)
        self.assertEqual(rc, 0, self.process.output())
        self.process.wait_for("Virtual controller stopped.", 2.0, since=mark)
        wait_until(lambda: not virtual_pad_paths(), 3.0, "virtual pad removal")
        self.assert_grab(self.kb, True)
        self.assert_grab(self.mouse, True)

    def test_quit_hotkey_while_uncaptured(self):
        values, keys = read_pad(self.pad_path)
        self.assertTrue(is_neutral_pad(values, keys), (values, keys))
        self.assert_grab(self.kb, True)

        tap_key(self.kb, ecodes.KEY_F9, hold=0.08)
        rc = self.process.wait(6.0)
        self.assertEqual(rc, 0, self.process.output())
        self.assertIn("Virtual controller stopped.", self.process.output())
        wait_until(lambda: not virtual_pad_paths(), 3.0, "virtual pad removal")
        self.assert_grab(self.kb, True)

    def test_sigterm_shuts_down_cleanly(self):
        self.capture_on()
        mark = self.process.mark()
        self.process.proc.terminate()  # SIGTERM -> handled like quit hotkey
        rc = self.process.wait(6.0)
        self.assertEqual(rc, 0, self.process.output())
        self.process.wait_for("Virtual controller stopped.", 2.0, since=mark)
        wait_until(lambda: not virtual_pad_paths(), 3.0, "virtual pad removal")
        self.assert_grab(self.kb, True)
        self.assert_grab(self.mouse, True)


if __name__ == "__main__":
    unittest.main()
