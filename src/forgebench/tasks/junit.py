"""JUnit XML parsing (pytest --junitxml, Maven surefire, jest-junit all emit this format)."""

from __future__ import annotations

import xml.etree.ElementTree as ET
from pathlib import Path


def parse_dir(d: Path) -> dict[str, dict]:
    """{test_id: {"outcome": passed|failed|error|skipped, "seconds": float, "message": str}} for all XML files in d."""
    out: dict[str, dict] = {}
    for f in sorted(Path(d).glob("*.xml")):
        try:
            root = ET.parse(f).getroot()
        except ET.ParseError:
            continue
        for tc in root.iter("testcase"):
            cls = tc.get("classname") or ""
            name = tc.get("name") or ""
            tid = f"{cls}::{name}" if cls else name
            outcome, msg = "passed", ""
            for tag in ("failure", "error", "skipped"):
                el = tc.find(tag)
                if el is not None:
                    outcome = {"failure": "failed", "error": "error", "skipped": "skipped"}[tag]
                    msg = (el.get("message") or el.text or "").strip()[:300]
                    break
            prev = out.get(tid)
            if prev and prev["outcome"] != "passed":
                continue  # keep the failing record when a test id repeats (reruns, parametrisation collisions)
            out[tid] = {"outcome": outcome, "seconds": float(tc.get("time") or 0), "message": msg}
    return dict(sorted(out.items()))


def summary(results: dict[str, dict]) -> dict:
    s = {"total": len(results), "passed": 0, "failed": 0, "error": 0, "skipped": 0}
    for r in results.values():
        s[r["outcome"]] += 1
    return s
