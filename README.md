# Virtual Xbox 360 Controller

A cross-platform desktop application that turns your physical **keyboard and mouse** into a **virtual Xbox 360 controller**, complete with a modern dark-themed interactive GUI, live input telemetry, customizable response curves, and multi-profile support.

## Features

* **Interactive Controller Diagram**: Click directly on any button, trigger, bumper, D-pad arm, or thumbstick direction on the visual Xbox 360 controller to rebind it on the fly.

* **Live Telemetry & Visual Feedback**:

  * Real-time button highlights, trigger fill meters, and animated thumbstick positions.

  * Bottom telemetry bar displaying exact `(X, Y)` coordinates for both sticks, trigger percentages, and the last detected input.

* **Precision Mouse-to-Right-Stick Aiming**:

  * Master sensitivity plus independent Horizontal (`X`) and Vertical (`Y`) multipliers.

  * Deadzone compensation (visualized directly on the right stick well).

  * Adjustable response curve exponent with a **live Response Curve preview graph**.

  * Exponential Moving Average (EMA) mouse smoothing and configurable auto-center delay.

  * Independent X/Y axis inversion toggles.

* **Enhanced Left Stick Movement**:

  * Circular diagonal normalization ($0.707\times$) for consistent movement speed.

  * Hold-to-walk modifier key with configurable walk speed multiplier.

* **Device Locking & Safety Hotkeys**:

  * Optional keyboard & mouse locking while active so raw inputs don't bleed into the OS or game.

  * Instant Pause/Resume (`F8`) and Emergency Quit (`F9`) hotkeys.

  * Desktop notifications when devices are locked or released.

* **Profile Management**:

  * Create, switch, delete, and reset per-game profiles.

  * All settings and bindings are automatically saved to `config.json`.

## Requirements & Prerequisites

### General

* **Python**: Python with support for `lazy import` syntax (e.g., Python 3.15+) and **Tkinter with Tk 9** (required for native SVG rendering in the UI).

* Dependencies listed in `requirements.txt` (includes `vgamepad`, `evdev` on Linux, and `pynput` on Windows).

### Windows Specific

* **ViGEmBus Driver**: Required by `vgamepad` to create a virtual Xbox 360 controller.

  * Download and install the latest release from the [ViGEmBus Releases](https://github.com/nefarius/ViGEmBus/releases) page, then reboot if prompted.

* **Administrator Privileges** *(Recommended)*: Running your terminal as Administrator ensures input hooks and device locking work reliably inside elevated/fullscreen games.

### Linux Specific

* **`uinput` & `evdev` Permissions**: Your user needs read/write access to `/dev/input/*` and `/dev/uinput` (either run with `sudo` or add your user to the `input` group and configure a `udev` rule for `/dev/uinput`).

* **Tkinter**: Ensure your system's Tk 9 package is installed (e.g., `tk` / `python3-tk`).

* **Desktop Notifications** *(Optional)*: Install `libnotify` (`notify-send`) if you want desktop lock/unlock alerts.

## Setup & Installation

### 1. Clone or Download the Project

Place `main.py` and `requirements.txt` in your project directory, then open a terminal in that folder:

```bash
cd path/to/your/project
```

### 2. Create and Activate a Virtual Environment *(Recommended)*

**Windows (PowerShell):**

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

**Windows (Command Prompt):**

```cmd
python -m venv .venv
.venv\Scripts\activate.bat
```

**Linux:**

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 3. Install Dependencies from `requirements.txt`

```bash
pip install -r requirements.txt
```

## Running the Program

### Windows

```powershell
python main.py
```

### Linux

If your user does not have direct `evdev` / `uinput` permissions, run with `sudo` (preserving your virtual environment's Python path):

```bash
sudo ./.venv/bin/python main.py
```

If you have already configured `input` group and `uinput` permissions:

```bash
python3 main.py
```

> **Note:** The application always starts in **PAUSED** mode so your keyboard and mouse remain free while you configure your bindings.

## Default Controls

| Xbox 360 Control | Default Input |
| ----- | ----- |
| **Toggle Pause / Resume** | `F8` |
| **Emergency Quit** | `F9` |
| **Walk / Slow Modifier** | `Left Alt` |
| **Left Stick (Move)** | `W` / `A` / `S` / `D` |
| **Right Stick (Aim)** | Mouse Movement |
| **Left Trigger (LT)** | Right Mouse Button (`RMB`) |
| **Right Trigger (RT)** | Left Mouse Button (`LMB`) |
| **A Button** | `Space` |
| **B Button** | `E` |
| **X Button** | `R` |
| **Y Button** | `Q` |
| **Left Bumper (LB)** | `Left Shift` |
| **Right Bumper (RB)** | `Tab` |
| **Start / Menu** | `Enter` |
| **Back / View** | `M` |
| **Xbox Guide** | `Home` |
| **Left Stick Click (L3)** | `C` |
| **Right Stick Click (R3)** | `V` |
| **D-Pad** | `Up` / `Down` / `Left` / `Right` Arrow Keys |

## Usage Guide

1. **Rebinding Controls**:

   * Make sure emulation is **PAUSED** (`F8`).

   * Click any control directly on the controller diagram (or in the **All Bindings** tab).

   * Press any keyboard key or mouse button to assign it. Press `ESC` to cancel, or click **Unbind** in the top banner to clear the binding.

2. **Tuning Mouse Aim**:

   * Open the **Aim & Mouse** tab to adjust sensitivity, deadzone, response curve, smoothing, and auto-center delay.

   * Watch the **Response Curve** graph update in real time as you adjust the sliders.

3. **Managing Profiles**:

   * Use the **Profile** dropdown in the top-right header to switch profiles.

   * Click **New** to clone the current profile under a new name, **Delete** to remove the active profile, or **Reset** to restore default settings.

4. **Activating Emulation**:

   * Press `F8` (or click **Resume**) to activate the virtual Xbox 360 controller.

   * Press `F8` again at any time to pause and unlock your keyboard/mouse, or press `F9` to immediately exit.

## Generated Files

The program automatically creates and maintains two JSON files in the working directory:

* `config.json`: Stores all user profiles, keybindings, aim settings, and preferences.

* `metadata1.json`: Stores detected OS information and (on Linux) the resolved `evdev` keyboard and mouse device paths.

## Troubleshooting

* **Controller not detected in games (Windows)**:

  * Verify that the **ViGEmBus** driver is installed and restart your computer.

* **Keyboard or mouse not detected (Linux)**:

  * Ensure you have permission to read `/dev/input/event*` (try running with `sudo`).

  * Open the **Sticks & System** tab and click **Rescan Devices**.

* **Inputs still affect the desktop while active**:

  * Open the **Sticks & System** tab and confirm **Lock Keyboard & Mouse When Active** is enabled.

* **GUI fails to render icons or stage**:

  * Ensure your Python installation is linked against **Tk 9**, as native SVG `PhotoImage` support is required.