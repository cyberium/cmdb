"""Floating-point values: float32 view and the D30 writing.

The cores and the client hold every floating-point field in 32 bits. cmdb stores
REAL / DOUBLE (D30), so a value read from a source FLOAT column is written as the
shortest decimal that gives back the same float32 (`-7710.2456`, not
`-7710.24560546875`). Two values are the same for the game when their float32 are
equal: merges compare with `f32_key`.
"""
from __future__ import annotations

import math
import struct

_F32 = struct.Struct("<f")
_U32 = struct.Struct("<I")


def f32(value: float) -> float:
    """The float32 nearest to `value`, as a Python float (exact)."""
    try:
        return _F32.unpack(_F32.pack(value))[0]
    except OverflowError:          # beyond the float32 range: not a float32 value
        return value


def _round_trips(text: str, x: float) -> bool:
    return f32(float(text)) == x


def _shortest(x: float) -> float:
    if x == 0 or math.isnan(x) or math.isinf(x):
        return x
    # The rounding interval of x is symmetric except when x is a power of two (lower half
    # narrower): there the correctly rounded p-digit decimal may miss while a neighbour of
    # the same length round-trips, so the neighbours are tried too.
    edge = _U32.unpack(_F32.pack(x))[0] & 0x7FFFFF == 0
    for p in range(1, 10):
        text = f"{x:.{p - 1}e}"
        if _round_trips(text, x):
            return float(text)
        if edge:
            mant, exp = text.split("e")
            digits = int(mant.replace(".", ""))
            scale = int(exp) - (p - 1)
            hits = [f"{d}e{scale}" for d in (digits - 1, digits + 1) if d and _round_trips(f"{d}e{scale}", x)]
            if hits:
                return float(min(hits, key=lambda t: abs(float(t) - x)))
    return x                       # 9 significant digits always round-trip: not reached


_MEMO: dict[float, float] = {}


def shortest_f32(value) -> float:
    """D30: shortest decimal writing of the float32 of `value`, as a float64.
    `f32(shortest_f32(v)) == f32(v)`; ints and floats accepted."""
    x = f32(float(value))
    if x == 0:                     # keeps the sign of -0.0 (0.0 and -0.0 share a dict key)
        return x
    y = _MEMO.get(x)
    if y is None:
        y = _MEMO[x] = _shortest(x)
    return y


def f32_key(value):
    """Comparison key: floats compared as float32, everything else as is."""
    return f32(value) if type(value) is float else value
