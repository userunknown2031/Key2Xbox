"""Key / button names and input-device classification (Linux evdev).

Canonical input tokens are the evdev names of keys and buttons, e.g.
``KEY_W``, ``KEY_F8``, ``BTN_LEFT``, plus two wheel pseudo tokens:
``REL_WHEEL_UP`` and ``REL_WHEEL_DOWN``.

Users do not have to type the canonical names in ``controller_config.json``
or in ``remap.py``: friendly spellings such as ``w``, ``space``, ``shift``,
``f8``, ``mouse_left``, ``wheel_up`` or ``left shift`` all resolve to the same
canonical token.  ``remap.py`` always writes canonical names back.
"""

from __future__ import annotations

import re

from evdev import ecodes

WHEEL_UP = "REL_WHEEL_UP"
WHEEL_DOWN = "REL_WHEEL_DOWN"
WHEEL_TOKENS = (WHEEL_UP, WHEEL_DOWN)

# Mouse buttons we are willing to map (real mouse hardware and uinput mice).
MOUSE_BUTTON_TOKENS = (
    "BTN_LEFT",
    "BTN_RIGHT",
    "BTN_MIDDLE",
    "BTN_SIDE",
    "BTN_EXTRA",
    "BTN_FORWARD",
    "BTN_BACK",
)


class TokenError(ValueError):
    """Raised when a key/button name cannot be resolved."""


def _compact(text: str) -> str:
    """Lower-case ``text`` and drop everything that is not a letter or digit."""
    return re.sub(r"[^a-z0-9]", "", text.lower())


def _build_tables():
    code_to_token: dict[int, str] = {}
    token_to_code: dict[str, int] = {}

    for code, names in ecodes.bytype[ecodes.EV_KEY].items():
        if isinstance(names, str):
            names = (names,)
        key_names = [n for n in names if n.startswith("KEY_")]
        btn_names = [n for n in names if n.startswith("BTN_")]
        if key_names:
            preferred = key_names[0]
        elif btn_names:
            # Prefer the plain name (BTN_LEFT over BTN_MOUSE, BTN_A over BTN_SOUTH)
            preferred = btn_names[0]
        else:  # pragma: no cover - evdev always provides KEY_* or BTN_* names
            preferred = names[0]
        code_to_token[code] = preferred
        token_to_code[preferred] = code
        for name in names:
            token_to_code.setdefault(name, code)

    # Friendly spellings that are not simply a sanitised evdev name.
    aliases = {
        # mouse buttons / wheel
        "mouseleft": "BTN_LEFT",
        "leftclick": "BTN_LEFT",
        "leftmouse": "BTN_LEFT",
        "lmb": "BTN_LEFT",
        "leftbutton": "BTN_LEFT",
        "mouseright": "BTN_RIGHT",
        "rightclick": "BTN_RIGHT",
        "rightmouse": "BTN_RIGHT",
        "rmb": "BTN_RIGHT",
        "rightbutton": "BTN_RIGHT",
        "mousemiddle": "BTN_MIDDLE",
        "middleclick": "BTN_MIDDLE",
        "middlemouse": "BTN_MIDDLE",
        "mmb": "BTN_MIDDLE",
        "middlebutton": "BTN_MIDDLE",
        "mouseside": "BTN_SIDE",
        "sidebutton": "BTN_SIDE",
        "mouseextra": "BTN_EXTRA",
        "extrabutton": "BTN_EXTRA",
        "mouseforward": "BTN_FORWARD",
        "forwardbutton": "BTN_FORWARD",
        "mouseback": "BTN_BACK",
        "backbutton": "BTN_BACK",
        "wheelup": WHEEL_UP,
        "scrollup": WHEEL_UP,
        "mousewheelup": WHEEL_UP,
        "wheeldown": WHEEL_DOWN,
        "scrolldown": WHEEL_DOWN,
        "mousewheeldown": WHEEL_DOWN,
        # common keyboard aliases
        "shift": "KEY_LEFTSHIFT",
        "ctrl": "KEY_LEFTCTRL",
        "control": "KEY_LEFTCTRL",
        "alt": "KEY_LEFTALT",
        "altgr": "KEY_RIGHTALT",
        "meta": "KEY_LEFTMETA",
        "super": "KEY_LEFTMETA",
        "win": "KEY_LEFTMETA",
        "windows": "KEY_LEFTMETA",
        "cmd": "KEY_LEFTMETA",
        "return": "KEY_ENTER",
        "escape": "KEY_ESC",
        "del": "KEY_DELETE",
        "ins": "KEY_INSERT",
        "pgup": "KEY_PAGEUP",
        "pgdn": "KEY_PAGEDOWN",
        "pgdown": "KEY_PAGEDOWN",
        "caps": "KEY_CAPSLOCK",
        "bksp": "KEY_BACKSPACE",
        "prtsc": "KEY_SYSRQ",
        "printscreen": "KEY_SYSRQ",
        "context": "KEY_COMPOSE",
        "apps": "KEY_COMPOSE",
    }

    # Index every evdev name (KEY_*/BTN_*) by its compact spelling.  KEY_*
    # names win over BTN_* names when both collide (KEY_A vs BTN_A, KEY_LEFT
    # vs BTN_LEFT): keyboard names are what users expect for bare words.
    compact_to_token: dict[str, str] = {}
    for prefix in ("KEY_", "BTN_"):
        for token in code_to_token.values():
            if not token.startswith(prefix):
                continue
            keys = {_compact(token[len(prefix):]), _compact(token)}
            for key in keys:
                if key:
                    compact_to_token.setdefault(key, token)

    # Explicit aliases always win, even over an earlier compact entry.
    for alias, token in aliases.items():
        compact_to_token[alias] = token

    return code_to_token, token_to_code, compact_to_token


CODE_TO_TOKEN, TOKEN_TO_CODE, _COMPACT_TO_TOKEN = _build_tables()

_CANONICAL_TOKENS = frozenset(TOKEN_TO_CODE) | frozenset(WHEEL_TOKENS)

# Single-character punctuation keys cannot go through the alphanumeric index.
_PUNCTUATION = {
    "-": "KEY_MINUS",
    "=": "KEY_EQUAL",
    "[": "KEY_LEFTBRACE",
    "{": "KEY_LEFTBRACE",
    "]": "KEY_RIGHTBRACE",
    "}": "KEY_RIGHTBRACE",
    ";": "KEY_SEMICOLON",
    ":": "KEY_SEMICOLON",
    "'": "KEY_APOSTROPHE",
    '"': "KEY_APOSTROPHE",
    ",": "KEY_COMMA",
    "<": "KEY_COMMA",
    ".": "KEY_DOT",
    ">": "KEY_DOT",
    "/": "KEY_SLASH",
    "?": "KEY_SLASH",
    "\\": "KEY_BACKSLASH",
    "|": "KEY_BACKSLASH",
    "`": "KEY_GRAVE",
    "~": "KEY_GRAVE",
}


def resolve_token(name: str) -> str:
    """Resolve a user supplied key/button/wheel name to its canonical token.

    Raises :class:`TokenError` with a helpful message when the name is unknown.
    """
    if not isinstance(name, str):
        raise TokenError(f"key name must be a string, got {type(name).__name__}")
    text = name.strip()
    if not text:
        raise TokenError("empty key name")

    # 1. Exact canonical token ("KEY_W", "BTN_LEFT", "REL_WHEEL_UP").
    if text in _CANONICAL_TOKENS:
        return text

    # 2. Exact evdev name in another case ("key_w", "btn_left").
    upper = text.upper()
    if upper in TOKEN_TO_CODE:
        return CODE_TO_TOKEN[TOKEN_TO_CODE[upper]]
    if upper in WHEEL_TOKENS:
        return upper

    # 3. Single punctuation characters ("-", "=", "[", ...).
    if text in _PUNCTUATION:
        return _PUNCTUATION[text]

    # 4. Friendly spelling ("w", "space", "left shift", "mouse_left", "f8").
    compact = _compact(text)
    if compact in _COMPACT_TO_TOKEN:
        return _COMPACT_TO_TOKEN[compact]

    raise TokenError(f"unknown key/button {name!r}")


def token_display(token: str) -> str:
    """Short, human friendly label for a canonical token (for logs/docs)."""
    if token == WHEEL_UP:
        return "Wheel up"
    if token == WHEEL_DOWN:
        return "Wheel down"
    for prefix in ("KEY_", "BTN_"):
        if token.startswith(prefix):
            return token[len(prefix):] or token
    return token


def is_keyboard_token(token: str) -> bool:
    return token.startswith("KEY_")


def is_mouse_button_token(token: str) -> bool:
    return token in MOUSE_BUTTON_TOKENS


# ---------------------------------------------------------------------------
# Device classification
# ---------------------------------------------------------------------------

# Our own vgamepad device must never be picked up as an input source.
VIRTUAL_PAD_VENDOR = 0x045E
VIRTUAL_PAD_PRODUCT = 0x028E
VIRTUAL_PAD_NAME = "microsoft x-box 360 pad"

_GAMEPAD_BUTTONS = frozenset(
    {
        ecodes.BTN_SOUTH,
        ecodes.BTN_EAST,
        ecodes.BTN_NORTH,
        ecodes.BTN_WEST,
        ecodes.BTN_TL,
        ecodes.BTN_TR,
        ecodes.BTN_MODE,
        ecodes.BTN_THUMBL,
        ecodes.BTN_THUMBR,
    }
)


def is_virtual_pad(device) -> bool:
    """True for the virtual Xbox 360 pad created by vgamepad (and clones)."""
    name = (device.name or "").lower()
    info = device.info
    if "x-box 360 pad" in name and info.vendor == VIRTUAL_PAD_VENDOR and info.product == VIRTUAL_PAD_PRODUCT:
        return True
    return name == VIRTUAL_PAD_NAME and info.vendor == VIRTUAL_PAD_VENDOR


def classify_device(device) -> str | None:
    """Return ``"keyboard"``, ``"mouse"`` or ``None`` for an evdev device.

    * keyboards are recognised by capability (full alphabet + space), not by
      their name -- wireless receivers often do not say "keyboard";
    * mice need relative X/Y movement and a left button.  Touchpads (absolute
      axes) and tablets are deliberately not treated as mice;
    * gamepads, joysticks and the virtual pad itself are excluded.
    """
    try:
        caps = device.capabilities(absinfo=False)
    except OSError:
        return None

    if is_virtual_pad(device):
        return None

    keys = set(caps.get(ecodes.EV_KEY, ()))
    rel = set(caps.get(ecodes.EV_REL, ()))

    if keys & _GAMEPAD_BUTTONS:
        return None

    if ecodes.KEY_A in keys and ecodes.KEY_Z in keys and ecodes.KEY_SPACE in keys:
        return "keyboard"

    if ecodes.REL_X in rel and ecodes.REL_Y in rel and ecodes.BTN_LEFT in keys:
        return "mouse"

    return None
