"""Evidence records attached to every important fact.

The repository commit is stored once in each artifact header (``commit``); every evidence
record inside that artifact refers to that commit. This keeps artifacts small while still
binding every fact to an exact commit.
"""

from __future__ import annotations

OBSERVED = "observed"  # read directly from a parsed syntax node or file
INFERRED = "inferred"  # derived by a rule or heuristic from observed facts

HIGH, MEDIUM, LOW = "high", "medium", "low"


def ev(
    file: str | None,
    lines: tuple[int, int] | list[int] | None,
    method: str,
    confidence: str = HIGH,
    basis: str = OBSERVED,
    note: str | None = None,
) -> dict:
    rec = {
        "file": file,
        "lines": list(lines) if lines else None,
        "method": method,
        "confidence": confidence,
        "basis": basis,
    }
    if note:
        rec["note"] = note
    return rec
