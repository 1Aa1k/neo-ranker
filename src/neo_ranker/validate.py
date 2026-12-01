"""Bounds/type helpers shared by the parsers. Missing (None/"") stays None;
anything present but unparseable or out of range raises ParseError."""
from __future__ import annotations

import math

from .errors import ParseError


def num(value, name: str, lo: float, hi: float, *, lo_open: bool = False):
    """Parse an optional number. None/"" -> None. Bad text or out of range -> raise."""
    if value is None:
        return None
    if isinstance(value, bool):
        raise ParseError(f"{name}: boolean is not a number")
    if isinstance(value, str):
        s = value.strip()
        if s == "":
            return None
        try:
            x = float(s)
        except ValueError as e:
            raise ParseError(f"{name}: not a number: {value!r}") from e
    elif isinstance(value, (int, float)):
        x = float(value)
    else:
        raise ParseError(f"{name}: unexpected type {type(value).__name__}")
    if not math.isfinite(x):
        raise ParseError(f"{name}: non-finite value")
    if x < lo or x > hi or (lo_open and x == lo):
        raise ParseError(f"{name}: {x} outside [{lo}, {hi}]")
    return x


def text(value, name: str, max_len: int = 200):
    """Parse an optional string (stripped). Non-string -> raise."""
    if value is None:
        return None
    if not isinstance(value, str):
        raise ParseError(f"{name}: expected string, got {type(value).__name__}")
    s = value.strip()
    if len(s) > max_len:
        raise ParseError(f"{name}: string longer than {max_len}")
    return s or None
