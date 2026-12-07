"""Box specs (`bridge spec`), build parameters and generated command files (`bridge run`).
"""

import json
import re
import sys
from pathlib import Path

from .common import BLOCK_ID
from .geometry import Box, check_command, fill_edge, shape_boxes, world_command

def parse_params(pairs: list[str]) -> dict:
    params = {}
    for pair in pairs:
        key, sep, value = pair.partition("=")
        if not sep:
            raise SystemExit(f"Expected key=value, got '{pair}'")
        if re.fullmatch(r"-?\d+", value):
            params[key] = int(value)
        elif BLOCK_ID.fullmatch(value):
            params[key] = value
        else:
            raise SystemExit(f"'{value}' is not a number or a block id")
    return params


FILL_MODE = re.compile(r"hollow|outline|keep|destroy|replace [a-z0-9_:]+(\[[a-z0-9_=,]+\])?")


def spec_box(lo, hi, block: str, mode: str = "") -> Box:
    block = block.removeprefix("minecraft:")
    if len(lo) != 3 or len(hi) != 3 or not all(type(v) is int for v in [*lo, *hi]):
        raise ValueError("from/to must be three whole numbers")
    if not BLOCK_ID.fullmatch(block):
        raise ValueError(f"'{block}' is not a block id")
    if mode:
        if not FILL_MODE.fullmatch(mode):
            raise ValueError(f"'{mode}' is not hollow, outline, keep, destroy or replace <block>")
        if max(abs(a - b) for a, b in zip(lo, hi)) >= (edge := fill_edge()):
            raise ValueError(f"a box with '{mode}' must be at most {edge} blocks a side")
        block = f"{block} {mode}"
    return Box(*lo, *hi, block)


SHAPES = ("cyl", "sphere", "dome", "pyramid", "line")


def parse_spec(text: str, name: str = "build") -> tuple[str, list[Box]]:
    """Boxes from a spec. Positions are whole numbers in the player's frame
    (right, up, forward from the build origin). Two forms:

    Lines, the short one, one box or shape per line. A first line starting
    with # is the name.
        r1 u1 f1 r2 u2 f2 block [mode]   mode: hollow, outline, keep, destroy, replace <block>
        cyl r u f radius height block [hollow]
        sphere r u f radius block [hollow]      dome ... is its upper half
        pyramid r1 u f1 r2 f2 block [hollow]    a stepped roof over that rectangle
        line r1 u1 f1 r2 u2 f2 block

    JSON: {"name": "...", "boxes": [{"from": [r, u, f], "to": [r, u, f],
    "m": "stone", "mode": "hollow"}]}.
    """
    boxes = []
    if text.lstrip().startswith("{"):
        spec = json.loads(text)
        name = str(spec.get("name", name))
        for b in spec["boxes"]:
            boxes.append(spec_box(b["from"], b["to"], b["m"], b.get("mode", "")))
    else:
        for n, line in enumerate(text.splitlines(), 1):
            line = line.strip()
            if line.startswith("#"):
                if not boxes and n == 1:
                    name = line.lstrip("# ") or name
                continue
            if not line:
                continue
            try:
                parts = line.split()
                if parts[0] in SHAPES:
                    kind, *rest = parts
                    hollow = rest[-1] == "hollow"
                    *nums, block = rest[:-1] if hollow else rest
                    block = block.removeprefix("minecraft:")
                    if not BLOCK_ID.fullmatch(block):
                        raise ValueError(f"'{block}' is not a block id")
                    boxes += shape_boxes(kind, [int(v) for v in nums], block, hollow)
                    continue
                if len(parts) < 7:
                    raise ValueError("expected: r1 u1 f1 r2 u2 f2 block [mode]")
                nums = [int(v) for v in parts[:6]]
                boxes.append(spec_box(nums[:3], nums[3:], parts[6], " ".join(parts[7:])))
            except ValueError as e:
                raise ValueError(f"line {n}: {e}") from e
    if not boxes:
        raise ValueError("no boxes")
    return name, boxes


def spec_boxes(path: str) -> tuple[str, str, list[Box]]:
    """Read a box spec from a file, or from stdin when `path` is "-".
    Returns (name, the spec's text, boxes)."""
    try:
        text = sys.stdin.read() if path == "-" else Path(path).read_text()
        name, boxes = parse_spec(text, "build" if path == "-" else Path(path).stem)
    except (OSError, ValueError, KeyError, TypeError) as e:
        raise SystemExit(f"{path}: {e}") from e
    return name, text, boxes


def read_commands(path: str) -> list[str]:
    """Commands from a generated file, refusing anything but fill/setblock."""
    cmds = []
    for n, line in enumerate(Path(path).read_text().splitlines(), 1):
        line = line.strip().removeprefix("/")
        if not line or line.startswith("#"):
            continue
        problem = check_command(line)
        try:
            line = world_command(line) if not problem else line
        except ValueError as e:
            problem = str(e)
        if problem:
            raise SystemExit(f"{path}:{n}: {problem}: {line[:80]}")
        cmds.append(line)
    return cmds
