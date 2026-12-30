# Virtual Controller

Keyboard + mouse → virtual **Xbox 360 controller** for **Linux**, built for
Xbox Cloud Gaming in Firefox/Chromium and for games that expect a gamepad.

The controller appears to Linux and the browser as a real
`Microsoft X-Box 360 pad` (uinput, vendor `045e`, product `028e`), so the
Gamepad API exposes it with `mapping === "standard"`. Key bindings are fully
remappable from the command line or by editing `controller_config.json`.

The main program is `virtual_controller.py`.

## Requirements

- Linux with `/dev/uinput` and `/dev/input` (X11, Wayland, or headless)
- Your user must be able to read/write `/dev/uinput` and read `/dev/input/event*`
  (usually membership in the `input` group, plus a udev rule/ACL for uinput)
- Python 3.10+ with the packages in `requirements.txt` (`evdev`, `libevdev`, `vgamepad`)
- Optional: `notify-send` for capture on/off desktop notifications

Install dependencies with:

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

A local virtual environment is already available at `.venv`:

```bash
.venv/bin/python virtual_controller.py
```

## Quick start

```bash
# 1. start the controller (capture starts OFF)
.venv/bin/python virtual_controller.py

# 2. open Xbox Cloud Gaming in Firefox/Chromium; the pad appears automatically
#    within about 2 seconds (a small discovery pulse is sent while capture is OFF)

# 3. press F8 to send keyboard/mouse input to the game
#    press F8 again to release keyboard/mouse back to the desktop
#    press F9 to quit
```

- **Capture OFF**: keyboard and mouse work normally; only F8/F9 are watched.
- **Capture ON**: all keyboards and mice are grabbed exclusively
  (`EVIOCGRAB`) and translated to the virtual pad.
- Hotkeys work both while grabbed and ungrabbed. Capture state is reset and
  grabs/pad are released cleanly on quit, `SIGINT`, `SIGTERM`, or `SIGHUP`.

## Current key mapping

The active mapping lives in `controller_config.json`; run
`.venv/bin/python remap.py list` to see it at any time. The repository's
current configuration is:

| Xbox control | Keyboard / mouse |
|---|---|
| Left stick | `W` `A` `S` `D` |
| Right stick | Mouse movement |
| A / B / X / Y | `Space` / `F` / `E` / Left click |
| LB / RB | `Caps Lock` / `Left Shift` |
| LT / RT | `Q` / `R` |
| L3 / R3 | `V` / Middle click or `C` |
| Back / Start | `Tab` / `Esc` or `Enter` |
| Guide | `G` |
| D-pad up / down | Up arrow, wheel up, `1` / Down arrow, wheel down, `3` |
| D-pad left / right | Left arrow / Right arrow, `2` |

The built-in **default** mapping (restore with `.venv/bin/python remap.py reset`)
uses Space/Left Shift/E/Q for A/B/X/Y, R/F for LB/RB, right mouse/left mouse
for LT/RT, and plain arrow keys + mouse wheel for the D-pad.

### Hotkeys

| Key | Action |
|---|---|
| `F8` | Toggle capture ON/OFF |
| `F9` | Quit (releases input grabs and removes the virtual pad) |

Change them with `remap.py hotkeys --toggle <key> --quit <key>`.

## Remapping keys

Use `remap.py` (it edits `controller_config.json` and validates every change):

```bash
.venv/bin/python remap.py list                 # current bindings + settings
.venv/bin/python remap.py actions              # list bindable Xbox actions
.venv/bin/python remap.py keys                 # all accepted input names
.venv/bin/python remap.py keys mouse           # filter input names by text

.venv/bin/python remap.py set a j enter        # A = J or Enter (replaces inputs)
.venv/bin/python remap.py add dpad_up 1        # add extra input to an action
.venv/bin/python remap.py remove dpad_up 1     # remove one input
.venv/bin/python remap.py unbind guide         # remove all inputs for an action
.venv/bin/python remap.py hotkeys --toggle f7 --quit f10
.venv/bin/python remap.py reset                # restore built-in defaults
```

- Input names are friendly: `w`, `space`, `left shift`, `f8`, `capslock`,
  `mouse_left`, `lmb`, `right click`, `wheel_up`, `q`, `1`, etc.
- One action can have several inputs (e.g. `dpad_up` = arrow up, wheel up, `1`).
- The same keyboard key is not limited to one action, but `remap.py set`
  replaces the action's inputs and validation blocks conflicts with hotkeys.
- Use `--config PATH` (global option, before the subcommand) to edit another
  config file.
- **Restart** `virtual_controller.py` after changing bindings or settings.

You can also edit `controller_config.json` directly; it accepts friendly names
and normalizes them to evdev names on load. Invalid values produce a clear
error instead of starting with a broken config.

## Configuration reference

`controller_config.json` is created automatically with defaults if missing.

| Section | Key | Meaning |
|---|---|---|
| top | `version` | Config format version (currently `1`) |
| top | `notifications` | Show desktop notifications on capture changes (`true`/`false`) |
| `hotkeys` | `toggle_capture`, `quit` | Hotkey tokens (default `f8`, `f9`) |
| `mouse` | `sensitivity` | Right-stick deflection per mouse count (default `0.01`) |
| `mouse` | `decay` | Exponential decay rate in 1/s (default `10.0`) |
| `mouse` | `deadzone` | Radial deadzone 0–0.9 (default `0.12`) |
| `mouse` | `invert_y` | Invert mouse Y for the right stick (default `false`) |
| `mouse` | `wheel_pulse_ms` | How long a wheel notch holds a D-pad press (default `70`) |
| `browser` | `kick_on_capture` | Brief right-stick pulse when capture turns ON (default `true`) |
| `browser` | `kick_on_start` | Pulse shortly after startup (default `true`) |
| `browser` | `kick_strength` | Pulse deflection, > 0.5 for Chromium (default `0.6`) |
| `browser` | `kick_ms` | Pulse duration in ms (default `60`) |
| `browser` | `kick_start_delay_ms` | Delay before the startup pulse (default `400`) |
| `browser` | `kick_interval_ms` | Repeat discovery pulse while capture OFF; `0` disables (default `2000`) |
| `bindings` | action → list | Inputs bound to each Xbox action |

### Why the discovery pulse?

Firefox and Chromium on Linux only expose a virtual gamepad after receiving an
input event from it — an idle pad that existed before the browser page opened
is not listed. While capture is OFF, the controller briefly twitches the right
stick every `kick_interval_ms` (default 2 s), so a newly opened browser or
Xbox Cloud Gaming tab finds the pad automatically. Turning capture ON also
sends a pulse so the pad is definitely visible before you play.

## Command-line options

```text
.venv/bin/python virtual_controller.py [options]

  --config PATH      configuration file (default: ./controller_config.json)
  --device SUBSTR    only use devices whose name contains SUBSTR (repeatable)
  --list-devices     list detected keyboards/mice and exit
  --print-config     print the effective configuration and exit
  --no-notify        disable desktop notifications for this run
  --version          show version
```

Device detection is capability-based (keyboard = key capabilities; mouse =
relative X/Y + mouse buttons), so wireless receivers without "keyboard" or
"mouse" in their name are still found, while touchpads and the virtual pad
itself are excluded. Hot-plugging and unplugging keyboards/mice is handled
while running.

## Testing

Tests use the standard library `unittest` (no pytest needed) and require
access to uinput/input; they use synthetic test devices named `VC Test ...`
so the real keyboard and mouse are never grabbed:

```bash
.venv/bin/python -m unittest discover -s tests -v
```

- `tests/test_vc_core.py` — key-name resolution, config validation, mapping,
  mouse deadzone/decay, wheel pulses, hotkeys.
- `tests/test_integration.py` — real `uinput` test keyboard/mouse + virtual
  pad inspected through evdev: capture/grab, sticks, buttons, triggers, D-pad,
  hot-plugging, quit hotkey, `SIGTERM` cleanup.
- `tests/test_browser_gamepad.py` — end-to-end Chromium test verifying the
  pad appears with `mapping === "standard"`, 4 axes, 17 buttons and responds to
  keyboard/mouse input (skipped if Chromium is not installed).

## Project layout

| File | Purpose |
|---|---|
| `virtual_controller.py` | Main program: device discovery, capture threads, pad loop, CLI |
| `vc_core.py` | Pure-Python config validation and input→pad state machine |
| `vc_keys.py` | Friendly key/button/wheel token tables + device classification |
| `remap.py` | Friendly key-remapping CLI |
| `controller_config.json` | Active bindings and settings |
| `tests/` | Unit, integration, and browser tests |

## Platform support

This version is **Linux-only** (evdev + uinput via `vgamepad`). It does not run
on Windows or macOS as-is. A future Windows port would replace evdev/EVIOCGRAB
with Windows low-level input hooks and use the `vgamepad` ViGEmBus backend,
which should make the virtual Xbox 360 pad visible to games, browsers, and the
Xbox app on Windows.

## License

MIT — see [LICENSE](LICENSE).
