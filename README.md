# Virtual Controller

**Status: Beta 🚧 — Linux only (Windows not supported yet)**

Keyboard + mouse → virtual **Xbox 360 controller** for **Linux**, built for
Xbox Cloud Gaming in Firefox/Chromium and for games that expect a gamepad.

The controller appears to Linux and the browser as a real
`Microsoft X-Box 360 pad` (uinput, vendor `045e`, product `028e`), so the
Gamepad API exposes it with `mapping === "standard"`. Key bindings are fully
remappable from the command line or by editing `controller_config.json`.

The main program is `virtual_controller.py`.

> **Beta notice:** this is an early beta release. It has been tested on
> Linux (Fedora 45, KDE Wayland, Python 3.15.3, Firefox 162 and Chromium 159)
> but not across every distro, desktop, kernel, or browser. Expect rough edges,
> back up your `controller_config.json`, and please report issues with your
> distro, Python version, browser, and controller log output.
>
> **Platform:** Linux only right now. Windows support (including the Xbox app
> on Windows) is planned but not implemented yet.

## Requirements

- Linux with `/dev/uinput` and `/dev/input` (X11, Wayland, or headless)
- Your user must be able to read/write `/dev/uinput` and read `/dev/input/event*`
  (usually membership in the `input` group, plus a udev rule/ACL for uinput)
- Python **3.15+** (required for the `lazy import` syntax used in `virtual_controller.py`) with the packages in `requirements.txt` (`evdev`, `libevdev`, `vgamepad`)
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

## Known limitations (beta)

- **Linux only** — no Windows or macOS support yet.
- Requires **Python 3.15+** because `virtual_controller.py` uses `lazy import`.
- Needs permission to read `/dev/input/event*` and open `/dev/uinput`; otherwise
  the program cannot see your keyboard/mouse or create the virtual pad.
- While capture is **ON**, all detected keyboards and mice are grabbed
  exclusively — you cannot type or move the desktop mouse until you press the
  capture hotkey again (or quit with the quit hotkey).
- Touchpads (absolute-coordinate devices) are intentionally ignored; the
  touchpad's emulated mouse node may still be treated as a mouse.
- Mouse buttons act as full-press triggers (LT/RT); there is no analog trigger
  travel. The right stick uses decay-based mouse movement with a deadzone.
- Config changes require restarting `virtual_controller.py`.
- Only Fedora 45 / KDE Wayland with Firefox 162 and Chromium 159 has been
  tested so far; other distros and desktop environments are untested.
- While capture is OFF, the controller sends a tiny right-stick discovery
  pulse every 2 seconds so browsers list the pad. Set
  `browser.kick_interval_ms` to `0` to disable if needed.

## Troubleshooting

**`could not create the virtual Xbox 360 pad` / permission denied on
`/dev/uinput`**
- Load the module if needed: `sudo modprobe uinput`
- Make sure your user can access `/dev/uinput` and `/dev/input/event*`
  (usually membership in the `input` group, then log out/in). On many distros
  a udev rule/ACL for `/dev/uinput` is required, for example:

  ```bash
  echo 'KERNEL=="uinput", GROUP="input", MODE="0660"' | \
    sudo tee /etc/udev/rules.d/99-uinput.rules
  sudo udevadm control --reload-rules && sudo udevadm trigger
  sudo usermod -aG input "$USER"
  ```

**No controller in Firefox/Chromium**
- Reload the page after starting the controller and wait ~2 seconds for the
  discovery pulse.
- Check the virtual pad exists: `ls -l /dev/input/js*`
- Check the controller log for `Virtual Xbox 360 pad ready`.
- In Firefox, make sure the site has permission to use gamepads if prompted.

**F8/F9 not working**
- Hotkeys work even while capture is OFF, but they are read from keyboards
  detected by the program; test with `--list-devices`.
- Avoid binding another action to the hotkey keys.

**Game doesn’t respond to keys**
- Press **F8** to enable capture; the log should show
  `[capture] ON - keyboard/mouse captured`.
- On Xbox Cloud Gaming, click inside the game/stream area once so the page has
  focus.

## Roadmap

- [ ] Windows port (low-level keyboard/mouse hooks + ViGEmBus) for browsers
      and the Xbox app on Windows
- [ ] Broader distro/browser testing and packaging
- [ ] Optional system tray / GUI for capture state and remapping
- [ ] More granular trigger/stick tuning

## Contributing

This is a beta project — bug reports, distro compatibility notes, and focused
pull requests are welcome. Please include your distro, kernel, Python version,
browser, whether you use X11 or Wayland, and relevant log output. Since the
project is beta, config format or behavior may change between versions.

## Disclaimer

This is an unofficial community project and is **not affiliated with,
endorsed by, or sponsored by Microsoft or Xbox**. Xbox is a trademark of
Microsoft. Use at your own risk; no warranty is provided (see `LICENSE`).

## License

MIT — see [LICENSE](LICENSE).
