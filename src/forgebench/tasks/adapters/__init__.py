"""Reference-implementation and test adapters, one per (framework, Phase 3 pattern).

An adapter returns a Plan (spec content, anchored edits, black-box tests, semantic defects) or raises
AdapterDecline with a reason. Adapters never run code; they only read the starting tree."""

from __future__ import annotations

from pathlib import Path

from ..edits import AdapterDecline, Plan
from . import click, fastapi_layered, fastapi_sqlmodel, spring_mvc

ADAPTERS = [fastapi_sqlmodel, spring_mvc, fastapi_layered]


def plan_for(tree: Path, ix, cand: dict) -> tuple[Plan | None, list[dict]]:
    """First adapter that produces a plan; the decline reasons of the others are returned for the record."""
    declines = []
    adapters = [click] if cand["pattern"] in click.PATTERNS else ADAPTERS
    for mod in adapters:
        repo, why = mod.applies(tree, ix, cand)
        if repo is None:
            declines.append({"adapter": mod.NAME, "reason": why})
            continue
        fn = mod.PATTERNS.get(cand["pattern"])
        if fn is None:
            declines.append({"adapter": mod.NAME, "reason": f"no generator for pattern {cand['pattern']!r}"})
            continue
        try:
            return fn(repo, cand), declines
        except AdapterDecline as e:
            declines.append({"adapter": mod.NAME, "reason": str(e)})
    return None, declines


__all__ = ["ADAPTERS", "AdapterDecline", "Plan", "plan_for"]
