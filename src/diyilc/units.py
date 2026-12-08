"""Parse common engineering prefixes into SI values."""

import math
import re

_FACTORS = {"": 1, "p": 1e-12, "n": 1e-9, "u": 1e-6, "m": 1e-3,
            "k": 1e3, "K": 1e3, "M": 1e6, "G": 1e9}


def parse_value(text: str, unit: str) -> float:
    text = text.strip().replace("µ", "u").replace("μ", "u")
    match = re.fullmatch(
        r"([+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?)\s*([pnumkKMG]?)\s*([A-Za-zΩ]*)",
        text,
    )
    if not match:
        raise ValueError(f"Enter a value in {unit} with an optional SI prefix")
    number, prefix, suffix = match.groups()
    accepted = {"", unit}
    if unit == "Ω":
        accepted.update({"ohm", "ohms"})
    if suffix not in accepted:
        raise ValueError(f"Expected {unit}, got {suffix}")
    value = float(number) * _FACTORS[prefix]
    if not math.isfinite(value) or value < 0:
        raise ValueError("Enter a finite, nonnegative value")
    return value
