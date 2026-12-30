#!/usr/bin/env python3
"""remap.py -- friendly key-remapping helper for virtual_controller.py.

All commands edit ``controller_config.json`` (next to this script, or the file
given with ``--config``).  Input names can be written the way you think of
them: ``w``, ``space``, ``left shift``, ``f8``, ``mouse_left``, ``wheel_up``...
They are stored as canonical evdev names (``KEY_W``, ``BTN_LEFT``,
``REL_WHEEL_UP``) in the config file.

Examples
--------
  python remap.py list
  python remap.py set a space enter          # A = Space or Enter
  python remap.py add rt mouse_left          # add an extra input to RT
  python remap.py remove rt mouse_left
  python remap.py unbind guide
  python remap.py hotkeys --toggle f7 --quit f10
  python remap.py keys                       # all accepted input names
  python remap.py keys mouse                 # just names containing "mouse"
  python remap.py reset                      # back to the defaults
"""

from __future__ import annotations

import argparse
import os
import sys

from vc_core import (
    ACTION_HELP,
    ACTION_SET,
    ACTIONS,
    CONFIG_FILENAME,
    ConfigError,
    default_config,
    load_or_create_config,
    normalize_config,
    save_config,
)
from vc_keys import WHEEL_TOKENS, resolve_token, token_display

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_CONFIG_PATH = os.path.join(BASE_DIR, CONFIG_FILENAME)


def _error(message: str) -> int:
    print(f"Error: {message}", file=sys.stderr)
    return 2


def _load(path: str):
    try:
        config, created = load_or_create_config(path, resolve_token)
    except (ConfigError, OSError) as exc:
        print(f"Configuration error: {exc}", file=sys.stderr)
        return None
    if created:
        print(f"Created default configuration: {path}")
    return config


def _commit(path: str, config) -> bool:
    try:
        normalized = normalize_config(config, resolve_token)
    except ConfigError as exc:
        print(f"Configuration error: {exc}", file=sys.stderr)
        return False
    try:
        save_config(path, normalized)
    except OSError as exc:
        print(f"Error: cannot write {path}: {exc}", file=sys.stderr)
        return False
    return True


def _require_action(action: str) -> bool:
    if action in ACTION_SET:
        return True
    print(f"Error: unknown action {action!r}. Valid actions: {', '.join(ACTIONS)}", file=sys.stderr)
    return False


def _resolve_inputs(names):
    tokens = []
    for name in names:
        try:
            token = resolve_token(name)
        except ValueError as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return None
        if token not in tokens:
            tokens.append(token)
    return tokens


# ---------------------------------------------------------------------------
# Commands
# ---------------------------------------------------------------------------


def cmd_list(args) -> int:
    config = _load(args.config)
    if config is None:
        return 1
    hotkeys = config["hotkeys"]
    toggle_disp = f"{hotkeys['toggle_capture']} ({token_display(hotkeys['toggle_capture'])})"
    quit_disp = f"{hotkeys['quit']} ({token_display(hotkeys['quit'])})"
    print(f"Hotkeys: capture toggle = {toggle_disp}, quit = {quit_disp}")
    print(f"Config:  {args.config}")
    print()

    width = max(len(action) for action in ACTIONS)
    binding_width = max(
        [len(", ".join(config["bindings"][action])) for action in ACTIONS] + [len("Inputs")]
    )
    print(f"{'Action'.ljust(width)}  {'Inputs'.ljust(binding_width)}  Description")
    print(f"{'-' * width}  {'-' * binding_width}  {'-' * len('Description')}")
    for action in ACTIONS:
        inputs = ", ".join(config["bindings"][action]) or "(unbound)"
        print(f"{action.ljust(width)}  {inputs.ljust(binding_width)}  {ACTION_HELP.get(action, '')}")

    mouse = config["mouse"]
    browser = config["browser"]
    print()
    print(
        "Mouse: sensitivity={sensitivity}, decay={decay}/s, deadzone={deadzone}, invert_y={invert_y}, "
        "wheel_pulse_ms={wheel_pulse_ms}".format(**mouse)
    )
    print(
        "Browser kick: on_capture={kick_on_capture}, strength={kick_strength}, ms={kick_ms}, "
        "start_delay_ms={kick_start_delay_ms}, interval_ms={kick_interval_ms}".format(**browser)
    )
    print("Mouse motion always drives the right stick while capture is ON.")
    return 0


def cmd_actions(args) -> int:
    width = max(len(action) for action in ACTIONS)
    for action in ACTIONS:
        print(f"{action.ljust(width)}  {ACTION_HELP.get(action, '')}")
    return 0


def cmd_keys(args) -> int:
    pattern = (args.pattern or "").lower()
    compact = "".join(ch for ch in pattern if ch.isalnum())
    names_by_token = {}
    for name in _all_known_names():
        names_by_token.setdefault(resolve_token(name), set()).add(name.lower())
    tokens = sorted(set(resolve_token(name) for name in _all_known_names()))
    tokens = [t for t in tokens if t.startswith(("KEY_", "BTN_")) or t in WHEEL_TOKENS]
    lines = []
    for token in tokens:
        suffix = token.split("_", 1)[1] if "_" in token else token
        candidates = {token.lower(), suffix.lower().replace("_", " ")}
        candidates.update(names_by_token.get(token, ()))
        if pattern and not any(
            pattern in candidate or compact in candidate.replace("_", "").replace(" ", "")
            for candidate in candidates
        ):
            continue
        lines.append(token)
    width = 92
    row = ""
    for token in lines:
        if row and len(row) + 1 + len(token) > width:
            print(row)
            row = token
        else:
            row = f"{row} {token}".strip()
    if row:
        print(row)
    print(f"\n{len(lines)} input name(s). Any of these can be used with 'set', 'add' or 'remove'.")
    return 0


def _all_known_names():
    # Imported lazily so `--help` stays fast; the table lives in vc_keys.
    from vc_keys import _COMPACT_TO_TOKEN, CODE_TO_TOKEN, TOKEN_TO_CODE

    names = set(TOKEN_TO_CODE)
    names.update(CODE_TO_TOKEN.values())
    names.update(WHEEL_TOKENS)
    names.update(_COMPACT_TO_TOKEN)
    return sorted(names)


def cmd_set(args) -> int:
    if not _require_action(args.action):
        return 2
    tokens = _resolve_inputs(args.inputs)
    if tokens is None:
        return 2
    config = _load(args.config)
    if config is None:
        return 1
    config["bindings"][args.action] = tokens
    if not _commit(args.config, config):
        return 2
    print(f"{args.action} <- {', '.join(tokens) if tokens else '(unbound)'}")
    return 0


def cmd_add(args) -> int:
    if not _require_action(args.action):
        return 2
    tokens = _resolve_inputs(args.inputs)
    if tokens is None:
        return 2
    config = _load(args.config)
    if config is None:
        return 1
    current = list(config["bindings"][args.action])
    added = [token for token in tokens if token not in current]
    if not added:
        print(f"{args.action} already has {', '.join(tokens)}; nothing changed.")
        return 0
    current.extend(added)
    config["bindings"][args.action] = current
    if not _commit(args.config, config):
        return 2
    print(f"{args.action} <- {', '.join(current)}")
    return 0


def cmd_remove(args) -> int:
    if not _require_action(args.action):
        return 2
    tokens = _resolve_inputs(args.inputs)
    if tokens is None:
        return 2
    config = _load(args.config)
    if config is None:
        return 1
    current = list(config["bindings"][args.action])
    missing = [token for token in tokens if token not in current]
    if missing:
        print(
            f"Error: {', '.join(missing)} is not bound to {args.action} "
            f"(current inputs: {', '.join(current) or 'none'}).",
            file=sys.stderr,
        )
        return 1
    remaining = [token for token in current if token not in tokens]
    config["bindings"][args.action] = remaining
    if not _commit(args.config, config):
        return 2
    print(f"{args.action} <- {', '.join(remaining) if remaining else '(unbound)'}")
    return 0


def cmd_unbind(args) -> int:
    if not _require_action(args.action):
        return 2
    config = _load(args.config)
    if config is None:
        return 1
    if not config["bindings"][args.action]:
        print(f"{args.action} is already unbound.")
        return 0
    config["bindings"][args.action] = []
    if not _commit(args.config, config):
        return 2
    print(f"{args.action} <- (unbound)")
    return 0


def cmd_hotkeys(args) -> int:
    if args.toggle is None and args.quit is None:
        return _error("specify --toggle and/or --quit")
    config = _load(args.config)
    if config is None:
        return 1
    if args.toggle is not None:
        try:
            config["hotkeys"]["toggle_capture"] = resolve_token(args.toggle)
        except ValueError as exc:
            return _error(str(exc))
    if args.quit is not None:
        try:
            config["hotkeys"]["quit"] = resolve_token(args.quit)
        except ValueError as exc:
            return _error(str(exc))
    if not _commit(args.config, config):
        return 2
    print(
        f"Hotkeys: capture toggle = {config['hotkeys']['toggle_capture']}, "
        f"quit = {config['hotkeys']['quit']}"
    )
    return 0


def cmd_reset(args) -> int:
    config = default_config()
    try:
        normalized = normalize_config(config, resolve_token)
    except ConfigError as exc:  # pragma: no cover - defaults are always valid
        return _error(str(exc))
    try:
        save_config(args.config, normalized)
    except OSError as exc:
        return _error(f"cannot write {args.config}: {exc}")
    print(f"Restored default configuration in {args.config}")
    return 0


# ---------------------------------------------------------------------------
# Argument parsing
# ---------------------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="remap.py",
        description="Inspect and change the key/mouse bindings of virtual_controller.py.",
        epilog="Run 'python remap.py list' to see the current mapping, "
        "'python remap.py keys' for all accepted input names.",
    )
    parser.add_argument(
        "--config",
        default=DEFAULT_CONFIG_PATH,
        metavar="PATH",
        help="configuration file to edit (default: %(default)s)",
    )
    sub = parser.add_subparsers(dest="command", metavar="COMMAND")

    p = sub.add_parser("list", help="show all bindings and settings")
    p.set_defaults(func=cmd_list)

    p = sub.add_parser("actions", help="list the gamepad actions that can be bound")
    p.set_defaults(func=cmd_actions)

    p = sub.add_parser("keys", help="list accepted input names (optionally filtered)")
    p.add_argument("pattern", nargs="?", default=None, help="only show names containing this text")
    p.set_defaults(func=cmd_keys)

    p = sub.add_parser("set", help="replace the inputs bound to an action")
    p.add_argument("action")
    p.add_argument("inputs", nargs="+", metavar="INPUT")
    p.set_defaults(func=cmd_set)

    p = sub.add_parser("add", help="add inputs to an action")
    p.add_argument("action")
    p.add_argument("inputs", nargs="+", metavar="INPUT")
    p.set_defaults(func=cmd_add)

    p = sub.add_parser("remove", help="remove inputs from an action")
    p.add_argument("action")
    p.add_argument("inputs", nargs="+", metavar="INPUT")
    p.set_defaults(func=cmd_remove)

    p = sub.add_parser("unbind", help="remove all inputs from an action")
    p.add_argument("action")
    p.set_defaults(func=cmd_unbind)

    p = sub.add_parser("hotkeys", help="change the capture-toggle / quit hotkeys")
    p.add_argument("--toggle", metavar="KEY", help="new capture toggle key (e.g. f8)")
    p.add_argument("--quit", metavar="KEY", help="new quit key (e.g. f9)")
    p.set_defaults(func=cmd_hotkeys)

    p = sub.add_parser("reset", help="restore the default configuration")
    p.set_defaults(func=cmd_reset)

    return parser


def main(argv=None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if not getattr(args, "func", None):
        parser.print_help()
        return 0
    try:
        return args.func(args)
    except BrokenPipeError:  # e.g. `remap.py list | head`
        return 0


if __name__ == "__main__":
    sys.exit(main())
