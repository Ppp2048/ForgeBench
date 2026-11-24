"""Language adapter registry.

Support levels reported in the manifest:
  full     – Tree-sitter adapter: symbols, imports/exports, calls, references, API/DB/test facts
  detected – counted by extension only; no structural analysis
"""

from __future__ import annotations

from .base import Adapter
from .java import JavaAdapter
from .javascript import JavaScriptAdapter
from .python import PythonAdapter

ADAPTERS: list[Adapter] = [PythonAdapter(), JavaScriptAdapter(), JavaAdapter()]

_BY_EXT = {ext: a for a in ADAPTERS for ext in a.extensions}


def adapter_for(path: str) -> Adapter | None:
    lower = path.lower()
    if lower.endswith(".d.ts"):
        return _BY_EXT.get(".ts")
    dot = lower.rfind(".")
    return _BY_EXT.get(lower[dot:]) if dot >= 0 else None


# Extension -> language name for languages we only *detect*.
DETECTED_ONLY = {
    ".go": "Go", ".rs": "Rust", ".c": "C", ".h": "C/C++ header", ".cc": "C++", ".cpp": "C++",
    ".hpp": "C++", ".cs": "C#", ".kt": "Kotlin", ".kts": "Kotlin", ".scala": "Scala",
    ".rb": "Ruby", ".php": "PHP", ".swift": "Swift", ".m": "Objective-C", ".dart": "Dart",
    ".lua": "Lua", ".r": "R", ".jl": "Julia", ".ex": "Elixir", ".exs": "Elixir", ".erl": "Erlang",
    ".hs": "Haskell", ".clj": "Clojure", ".groovy": "Groovy", ".sh": "Shell", ".bash": "Shell",
    ".ps1": "PowerShell", ".sql": "SQL", ".vue": "Vue", ".svelte": "Svelte", ".html": "HTML",
    ".css": "CSS", ".scss": "SCSS", ".less": "Less", ".proto": "Protocol Buffers",
    ".graphql": "GraphQL", ".gql": "GraphQL", ".tf": "HCL (Terraform)", ".pyx": "Cython",
    ".ipynb": "Jupyter Notebook",
}
DATA_EXT = {".json", ".yaml", ".yml", ".toml", ".xml", ".ini", ".cfg", ".md", ".rst", ".txt",
            ".csv", ".lock", ".properties", ".env", ".gradle"}
