"""Language adapter interface and shared Tree-sitter helpers.

An adapter turns one file's bytes into a *FileFacts* dict. It is pure and deterministic:
same bytes + same adapter version -> same output, which is what makes per-file caching
(incremental indexing) safe. Adapters never resolve anything across files.

FileFacts keys (all lists sorted by line, then name):
  language, module, package, parse_errors[], symbols[], imports[], exports[], calls[],
  refs[], extras{}
Lines are 1-based and inclusive.
"""

from __future__ import annotations

from typing import Any

import tree_sitter as ts


class Adapter:
    name: str = ""
    version: str = "1"
    extensions: tuple[str, ...] = ()
    grammar_package: str = ""

    def language_for(self, path: str) -> str:  # e.g. "typescript" vs "tsx"
        return self.name

    def parser_for(self, path: str) -> ts.Parser:
        raise NotImplementedError

    def module_name(self, path: str, ctx: dict) -> str:
        raise NotImplementedError

    def extract(self, path: str, data: bytes, ctx: dict) -> dict:
        tree = self.parser_for(path).parse(data)
        facts = {
            "language": self.language_for(path),
            "module": self.module_name(path, ctx),
            "package": None,
            "parse_errors": collect_errors(tree.root_node),
            "symbols": [],
            "imports": [],
            "exports": [],
            "calls": [],
            "refs": [],
            "extras": {},
        }
        self._extract(tree.root_node, path, facts, ctx)
        _finalise(facts)
        return facts

    def _extract(self, root: ts.Node, path: str, facts: dict, ctx: dict) -> None:
        raise NotImplementedError


# ---------------------------------------------------------------- helpers

def text(node: ts.Node | None, limit: int | None = None) -> str:
    if node is None:
        return ""
    s = node.text.decode("utf-8", "replace")
    if limit and len(s) > limit:
        return s[:limit] + "…"
    return s


def span(node: ts.Node) -> list[int]:
    return [node.start_point[0] + 1, node.end_point[0] + 1]


def line(node: ts.Node) -> int:
    return node.start_point[0] + 1


def field(node: ts.Node, name: str) -> ts.Node | None:
    return node.child_by_field_name(name)


def collect_errors(root: ts.Node, limit: int = 50) -> list[dict]:
    """Report ERROR and MISSING nodes. Extraction continues on the rest of the tree."""
    if not root.has_error:
        return []
    out: list[dict] = []
    stack = [root]
    while stack and len(out) < limit:
        n = stack.pop()
        if n.is_error or n.is_missing:
            out.append({"lines": span(n), "kind": "missing" if n.is_missing else "error",
                        "text": text(n, 60)})
            continue
        if n.has_error:
            stack.extend(reversed(n.children))
    return sorted(out, key=lambda e: e["lines"])


def walk(node: ts.Node):
    """Pre-order traversal without recursion limits."""
    stack = [node]
    while stack:
        n = stack.pop()
        yield n
        stack.extend(reversed(n.children))


class SymbolTable:
    """Assigns stable, unique symbol ids: ``<path>#<qualname>`` (+ ``~N`` for duplicates such
    as overloads or redefinitions, numbered in source order)."""

    def __init__(self, path: str, facts: dict):
        self.path = path
        self.facts = facts
        self.seen: dict[str, int] = {}

    def add(self, name: str, qualname: str, kind: str, node: ts.Node, parent: str | None,
            **attrs: Any) -> str:
        base = f"{self.path}#{qualname}"
        n = self.seen.get(base, 0) + 1
        self.seen[base] = n
        sid = base if n == 1 else f"{base}~{n}"
        rec = {"id": sid, "name": name, "qualname": qualname, "kind": kind,
               "lines": span(node), "parent": parent}
        rec.update({k: v for k, v in attrs.items() if v not in (None, [], {}, "")})
        self.facts["symbols"].append(rec)
        return sid


def _finalise(facts: dict) -> None:
    key = lambda r: (r.get("line") or (r.get("lines") or [0])[0], r.get("name") or r.get("id") or "")
    for k in ("symbols", "imports", "exports", "calls", "refs"):
        facts[k].sort(key=key)
