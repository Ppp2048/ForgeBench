"""Anchor-based source edits.

A reference implementation is a list of small edits, each pinned to text that must exist exactly as
expected in the starting tree. If an anchor is missing or ambiguous the adapter declines instead of
guessing, so a reference patch is never produced from a misunderstood file.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path


class AdapterDecline(Exception):
    """The adapter cannot produce this task for this repository (reason is recorded, nothing is written)."""


@dataclass
class Edit:
    path: str
    op: str                      # insert_after | insert_before | replace | create | append_before_last_brace
    anchor: str | None = None    # exact text (or regex when `regex`) that must be present
    text: str = ""
    count: int = 1               # expected number of anchor occurrences inside `within`
    regex: bool = False
    within: tuple[str, str] | None = None  # (start marker, end marker) restricting the search region
    note: str = ""

    def to_json(self) -> dict:
        return {"path": self.path, "op": self.op, "anchor": self.anchor, "count": self.count, "regex": self.regex,
                "within": list(self.within) if self.within else None, "note": self.note}


def _region(text: str, within: tuple[str, str] | None, path: str) -> tuple[int, int]:
    if not within:
        return 0, len(text)
    start_m, end_m = within
    s = text.find(start_m)
    if s < 0 or text.find(start_m, s + 1) >= 0:
        raise AdapterDecline(f"{path}: region start {start_m!r} not found exactly once")
    e = text.find(end_m, s + len(start_m)) if end_m else -1
    return s, (e if e >= 0 else len(text))


def apply(tree: Path, edits: list[Edit]) -> list[str]:
    """Apply edits in order; returns the touched paths. Raises AdapterDecline on any anchor mismatch."""
    touched = []
    for ed in edits:
        p = tree / ed.path
        if ed.op == "create":
            if p.exists():
                raise AdapterDecline(f"{ed.path} already exists")
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(ed.text.encode("utf-8"))
            touched.append(ed.path)
            continue
        if not p.exists():
            raise AdapterDecline(f"{ed.path} not found")
        text = p.read_bytes().decode("utf-8")
        if "\r\n" in text:
            raise AdapterDecline(f"{ed.path} uses CRLF line endings; anchors are LF-only")
        lo, hi = _region(text, ed.within, ed.path)
        region = text[lo:hi]
        if ed.op == "append_before_last_brace":
            i = region.rstrip().rfind("}")
            if i < 0:
                raise AdapterDecline(f"{ed.path}: no closing brace")
            region = region[:i] + ed.text + region[i:]
        else:
            pat = re.compile(ed.anchor if ed.regex else re.escape(ed.anchor), re.M)
            hits = list(pat.finditer(region))
            if len(hits) != ed.count:
                raise AdapterDecline(f"{ed.path}: anchor {ed.anchor!r} found {len(hits)}x, expected {ed.count}x")
            out, last = [], 0
            for m in hits:
                out.append(region[last:m.start()])
                if ed.op == "insert_after":
                    out.append(m.group(0) + _expand(ed.text, m))
                elif ed.op == "insert_before":
                    out.append(_expand(ed.text, m) + m.group(0))
                elif ed.op == "replace":
                    out.append(_expand(ed.text, m))
                else:
                    raise ValueError(ed.op)
                last = m.end()
            out.append(region[last:])
            region = "".join(out)
        text = text[:lo] + region + text[hi:]
        p.write_bytes(text.encode("utf-8"))
        touched.append(ed.path)
    return sorted(set(touched))


def _expand(text: str, m: re.Match) -> str:
    """`{indent}` in edit text is replaced by the leading whitespace of the anchor's line."""
    s = m.string
    line_start = s.rfind("\n", 0, m.start()) + 1
    indent = re.match(r"[ \t]*", s[line_start:]).group(0)
    out = text.replace("{indent}", indent)
    for k, v in (m.groupdict() or {}).items():
        out = out.replace("{" + k + "}", v or "")
    return out


@dataclass
class Plan:
    """Everything an adapter decides for one feature candidate."""
    adapter: str
    spec: dict                                   # Module A input (see spec.build)
    edits: list[Edit]                            # Module B
    test_files: dict[str, str]                   # Module C: new test files (path -> text)
    feature_selection: list[str]                 # how the native runner selects the feature tests
    ac_tests: dict[str, list[str]]               # acceptance criterion id -> test function names
    base_pass_justified: dict[str, str] = field(default_factory=dict)  # test name -> why it passes on base
    defects: list[dict] = field(default_factory=list)  # hand-written semantic defects (Module D)
    assumptions: list[str] = field(default_factory=list)
    test_kinds: dict[str, list[str]] = field(default_factory=dict)  # test name -> kinds (feature, api, regression, negative, edge)
