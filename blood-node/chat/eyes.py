#!/usr/bin/env python3
"""Offline two-eye timeline -> compact OpenClaw gpio.write params JSON.

Prints one JSON object to stdout and exits. Does not open hardware, the
network, config, or any path outside this file.

The node driver (pattern.blood Player.custom) scales both eyes by the same
factor so the brightest channel peaks at 96. This CLI sends full 24-bit
colours and does not pre-scale.

Commands (only these):

  python3 eyes.py callsign
      {"pin":8,"level":0,"waveform":"blue-eyes-v1"}

  python3 eyes.py stop
      {"pin":8,"level":0,"waveform":"blue-eyes-stop"}

  python3 eyes.py custom 'red/blue@550' '#00ff00/ff00ff@750' --repeat 2
      pin 8, level 0, waveform blue-eyes-v2, plus "frames" and "repeat".

Each custom step is LEFT/RIGHT@MS. LEFT and RIGHT are a common colour name
or a 6-digit RGB value (leading # optional, case ignored). MS is decimal
milliseconds. Frames are concatenated 16-char lowercase hex words
LLLLLLRRRRRRMMMM (left RGB, right RGB, hold in ms).

Limits, matching the driver: 1..24 frames, each hold 200..30000 ms,
repeat 1..12 (default 1), and sum(holds)*repeat <= 30000.
"""

from __future__ import annotations

import argparse
import json
import sys

PIN = 8
LEVEL = 0

# LED primaries are full-scale. Mixed names follow CSS sRGB keywords.
# green is #00ff00 (same as CSS lime), not CSS green #008000.
COLOURS = {
    "off": "000000",
    "black": "000000",
    "white": "ffffff",
    "red": "ff0000",
    "green": "00ff00",
    "lime": "00ff00",
    "blue": "0000ff",
    "orange": "ffa500",
    "yellow": "ffff00",
    "teal": "008080",
    "cyan": "00ffff",
    "aqua": "00ffff",
    "violet": "ee82ee",
    "purple": "800080",
    "magenta": "ff00ff",
    "fuchsia": "ff00ff",
    "pink": "ffc0cb",
    "grey": "808080",
    "gray": "808080",
    "navy": "000080",
    "maroon": "800000",
    "olive": "808000",
    "silver": "c0c0c0",
    "gold": "ffd700",
    "indigo": "4b0082",
    "brown": "a52a2a",
    "crimson": "dc143c",
    "coral": "ff7f50",
}

MIN_HOLD_MS = 200
MAX_HOLD_MS = 30000
MAX_TOTAL_MS = 30000
MIN_FRAMES = 1
MAX_FRAMES = 24
MIN_REPEAT = 1
MAX_REPEAT = 12


class TimelineError(ValueError):
    """A custom timeline failed validation. Nothing is printed as JSON."""


def callsign_params() -> dict:
    return {"pin": PIN, "level": LEVEL, "waveform": "blue-eyes-v1"}


def stop_params() -> dict:
    return {"pin": PIN, "level": LEVEL, "waveform": "blue-eyes-stop"}


def parse_colour(token: str) -> str:
    text = token.strip().lower()
    if not text:
        raise TimelineError("empty colour")
    named = COLOURS.get(text)
    if named is not None:
        return named
    hexpart = text[1:] if text.startswith("#") else text
    if len(hexpart) == 6 and all(c in "0123456789abcdef" for c in hexpart):
        return hexpart
    raise TimelineError(f"unknown colour: {text}")


def parse_step(step: str) -> tuple[str, str, int]:
    if not isinstance(step, str):
        raise TimelineError("bad step")
    text = step.strip()
    if text.count("@") != 1 or text.count("/") != 1:
        raise TimelineError(f"bad step: {text!r} (want LEFT/RIGHT@MS)")
    colours, ms_text = text.split("@", 1)
    left_s, right_s = colours.split("/", 1)
    ms_text = ms_text.strip()
    if (
        len(ms_text) < 1
        or len(ms_text) > 8
        or not ms_text.isascii()
        or not ms_text.isdigit()
    ):
        raise TimelineError(f"bad hold: {ms_text!r}")
    hold = int(ms_text, 10)
    if hold < MIN_HOLD_MS or hold > MAX_HOLD_MS:
        raise TimelineError(f"hold must be {MIN_HOLD_MS}..{MAX_HOLD_MS} ms")
    return parse_colour(left_s), parse_colour(right_s), hold


def custom_params(steps, repeat=1) -> dict:
    if isinstance(repeat, bool) or not isinstance(repeat, int):
        raise TimelineError(f"repeat must be {MIN_REPEAT}..{MAX_REPEAT}")
    if repeat < MIN_REPEAT or repeat > MAX_REPEAT:
        raise TimelineError(f"repeat must be {MIN_REPEAT}..{MAX_REPEAT}")
    if not isinstance(steps, (list, tuple)):
        raise TimelineError(f"need {MIN_FRAMES}..{MAX_FRAMES} frames")
    count = len(steps)
    if count < MIN_FRAMES or count > MAX_FRAMES:
        raise TimelineError(f"need {MIN_FRAMES}..{MAX_FRAMES} frames")
    words = []
    total = 0
    for step in steps:
        left, right, hold = parse_step(step)
        total += hold
        words.append(f"{left}{right}{hold:04x}")
    if total * repeat > MAX_TOTAL_MS:
        raise TimelineError(f"total must be <= {MAX_TOTAL_MS} ms")
    return {
        "pin": PIN,
        "level": LEVEL,
        "waveform": "blue-eyes-v2",
        "frames": "".join(words),
        "repeat": repeat,
    }


def dumps(payload: dict) -> str:
    return json.dumps(payload, separators=(",", ":"))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="eyes.py",
        description=(
            "Print compact gpio.write JSON for a two-eye colour timeline. "
            "Never calls hardware. The driver scales peak channel to 96."
        ),
        epilog=(
            "examples:\n"
            "  python3 eyes.py callsign\n"
            "  python3 eyes.py stop\n"
            "  python3 eyes.py custom 'red/blue@550' '#00ff00/ff00ff@750' --repeat 2\n"
            "\n"
            "steps are LEFT/RIGHT@MS (name or #RRGGBB). frames pack as\n"
            "LLLLLLRRRRRRMMMM lowercase hex. 1..24 frames, hold 200..30000,\n"
            "repeat 1..12, sum(holds)*repeat <= 30000."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("callsign", help="print blue-eyes-v1 params")
    sub.add_parser("stop", help="print blue-eyes-stop params")
    custom = sub.add_parser("custom", help="print blue-eyes-v2 params")
    custom.add_argument(
        "steps",
        nargs="+",
        metavar="LEFT/RIGHT@MS",
        help="one frame: left/right colour @ hold milliseconds",
    )
    custom.add_argument(
        "--repeat",
        type=int,
        default=1,
        help="play count 1..12 (default 1)",
    )
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.cmd == "callsign":
            payload = callsign_params()
        elif args.cmd == "stop":
            payload = stop_params()
        elif args.cmd == "custom":
            payload = custom_params(args.steps, args.repeat)
        else:
            raise TimelineError("unknown command")
    except TimelineError as exc:
        sys.stderr.write(f"eyes: {exc}\n")
        return 1
    sys.stdout.write(dumps(payload) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
