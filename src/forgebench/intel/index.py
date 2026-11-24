"""Parse all files (with a content-addressed cache) and resolve imports across files.

The ``RepoIndex`` is the in-memory join of per-file facts. Import resolution is static and
rule-based; every resolved import records how it was resolved.
"""

from __future__ import annotations

import json
import re
import sys
from collections import defaultdict
from pathlib import Path, PurePosixPath

from . import ENGINE_VERSION
from .adapters import adapter_for
from .adapters.java import simple_type
from .util import sha256_bytes

PY_STDLIB = set(sys.stdlib_module_names) | {"__future__"}
NODE_BUILTINS = {
    "assert", "async_hooks", "buffer", "child_process", "cluster", "console", "constants", "crypto",
    "dgram", "diagnostics_channel", "dns", "domain", "events", "fs", "fs/promises", "http", "http2",
    "https", "inspector", "module", "net", "os", "path", "path/posix", "path/win32", "perf_hooks",
    "process", "punycode", "querystring", "readline", "repl", "stream", "stream/promises",
    "string_decoder", "sys", "timers", "tls", "trace_events", "tty", "url", "util", "v8", "vm",
    "wasi", "worker_threads", "zlib", "test",
}
JAVA_STD_PREFIXES = ("java.", "javax.", "jdk.", "sun.", "com.sun.", "org.w3c.", "org.xml.", "org.ietf.")
JS_EXTS = (".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".mts", ".cts", ".d.ts")


# --------------------------------------------------------------------------- parsing

def build_context(paths: list[str]) -> dict:
    pkg_dirs = {str(PurePosixPath(p).parent) for p in paths if PurePosixPath(p).name == "__init__.py"}
    pkg_dirs.discard(".")
    roots = {""}
    for p in paths:
        pp = PurePosixPath(p)
        if pp.name in ("pyproject.toml", "setup.py", "setup.cfg"):
            d = "" if str(pp.parent) == "." else str(pp.parent)
            roots.add(d)
            roots.add(f"{d}/src" if d else "src")
        parts = pp.parts
        if "src" in parts[:-1]:
            i = parts.index("src")
            roots.add("/".join(parts[: i + 1]))
    return {"py_package_dirs": pkg_dirs, "py_source_roots": sorted(roots)}


def parse_files(root: Path, files: list[dict], cache_dir: Path | None) -> tuple[dict, dict]:
    """Returns (facts_by_path, stats). Each file is parsed once per (content, adapter version)."""
    ctx = build_context([f["path"] for f in files])
    facts: dict[str, dict] = {}
    stats = {"parsed": 0, "cache_hits": 0, "files_with_parse_errors": 0, "failed": [],
             "unsupported": 0}
    if cache_dir:
        cache_dir.mkdir(parents=True, exist_ok=True)
    for f in files:
        rel = f["path"]
        a = adapter_for(rel)
        if a is None:
            stats["unsupported"] += 1
            continue
        try:
            data = (root / rel).read_bytes()
        except OSError as exc:
            stats["failed"].append({"path": rel, "error": f"read: {exc}"})
            continue
        key = sha256_bytes(f"{ENGINE_VERSION}|{a.name}|{a.version}|{a.language_for(rel)}|".encode() + data)
        cpath = cache_dir / key[:2] / f"{key}.json" if cache_dir else None
        ff = None
        if cpath is not None and cpath.is_file():
            try:
                ff = json.loads(cpath.read_text("utf-8"))
                stats["cache_hits"] += 1
            except (OSError, ValueError):
                ff = None
        if ff is None:
            try:
                ff = a.extract(rel, data, ctx)
            except Exception as exc:  # adapter bug or pathological input: record and move on
                stats["failed"].append({"path": rel, "error": f"{type(exc).__name__}: {exc}"[:300]})
                continue
            if cpath is not None:
                cpath.parent.mkdir(parents=True, exist_ok=True)
                cpath.write_text(json.dumps(ff, sort_keys=True), "utf-8")
        if a.name != "java":  # module names depend on repo layout, not only on content
            ff["module"] = a.module_name(rel, ctx)
        ff["path"] = rel
        ff["content_sha256"] = sha256_bytes(data)
        ff["loc"] = data.count(b"\n") + (1 if data and not data.endswith(b"\n") else 0)
        stats["parsed"] += 1
        if ff["parse_errors"]:
            stats["files_with_parse_errors"] += 1
        facts[rel] = ff
    stats["failed"].sort(key=lambda r: r["path"])
    return facts, stats


# --------------------------------------------------------------------------- index

class RepoIndex:
    def __init__(self, facts: dict[str, dict], tech: dict, root: Path):
        self.facts = facts
        self.tech = tech
        self.root = root
        self.symbols: dict[str, dict] = {}
        self.symbol_file: dict[str, str] = {}
        self.top: dict[str, dict[str, list[str]]] = defaultdict(lambda: defaultdict(list))
        self.members: dict[str, dict[str, list[str]]] = defaultdict(lambda: defaultdict(list))
        self.by_name: dict[str, list[str]] = defaultdict(list)
        self.py_modules: dict[str, list[str]] = defaultdict(list)
        self.java_classes: dict[str, str] = {}          # FQN -> file
        self.java_packages: dict[str, list[str]] = defaultdict(list)
        self.js_files: set[str] = set()
        for path, ff in sorted(facts.items()):
            lang = ff["language"]
            for s in ff["symbols"]:
                self.symbols[s["id"]] = s
                self.symbol_file[s["id"]] = path
                self.by_name[s["name"]].append(s["id"])
                if s["parent"] is None:
                    self.top[path][s["name"]].append(s["id"])
                else:
                    self.members[s["parent"]][s["name"]].append(s["id"])
                if lang == "java" and s["kind"] in ("class", "interface", "enum", "record", "annotation"):
                    pkg = ff.get("package") or ""
                    qual = s["qualname"]
                    self.java_classes[f"{pkg}.{qual}" if pkg else qual] = path
            if lang == "python":
                self.py_modules[ff["module"]].append(path)
            elif lang == "java":
                self.java_packages[ff.get("package") or ""].append(path)
            else:
                self.js_files.add(path)
        for k in self.py_modules:
            self.py_modules[k].sort(key=lambda p: (_is_testish(p), len(p), p))
        self.workspace = [w for w in tech.get("workspace_packages", []) if w.get("name")]
        self.ts_paths = _load_ts_paths(root, sorted(p for p in self.tech.get("_all_paths", [])
                                                     if PurePosixPath(p).name in ("tsconfig.json", "jsconfig.json")))
        self.imports: list[dict] = []
        self.file_bindings: dict[str, dict[str, dict]] = {}
        self._export_memo: dict[tuple[str, str], str | None] = {}
        self._resolve_all_imports()

    # ------------------------------------------------------------------ re-exports

    def export_lookup(self, f: str | None, name: str, depth: int = 0) -> str | None:
        """Symbol id that module ``f`` makes available as ``name``: its own top-level definition,
        an explicit re-import, or a star import / ``export * from`` (followed up to 8 levels)."""
        if f is None or f not in self.facts or depth > 8:
            return None
        key = (f, name)
        if key in self._export_memo:
            return self._export_memo[key]
        self._export_memo[key] = None  # cycle guard
        ff = self.facts[f]
        res = None
        top = self.top.get(f, {}).get(name)
        if top:
            res = top[0]
        else:
            b = ff["extras"].get("bindings", {}).get(name)
            if b is not None:
                res = self._follow_binding(f, ff, b, depth)
            if res is None:
                res = self._follow_star(f, ff, name, depth)
        self._export_memo[key] = res
        return res

    def _follow_binding(self, f, ff, b, depth):
        if ff["language"] == "python":
            if not b.get("name"):
                return None
            absmod = self._py_abs(ff, b["module"])
            if self._py_module_file(f"{absmod}.{b['name']}"):
                return None  # a submodule, not a symbol
            return self.export_lookup(self._py_module_file(absmod), b["name"], depth + 1)
        if ff["language"] == "java":
            return None
        f2, _ = self.js_resolve(f, b.get("module", ""))
        if f2 is None or b.get("name") in (None, "*"):
            return None
        if b["name"] == "default":
            syms = [s["id"] for s in self.facts[f2]["symbols"] if s.get("default_export")]
            return syms[0] if syms else None
        return self.export_lookup(f2, b["name"], depth + 1)

    def _follow_star(self, f, ff, name, depth):
        if ff["language"] == "python":
            for imp in ff["imports"]:
                if imp["kind"] == "from" and any(n["name"] == "*" for n in imp.get("names") or []):
                    f2 = self._py_module_file(self._py_abs(ff, imp["module"]))
                    if f2 is None:
                        continue
                    allowed = self.facts[f2]["extras"].get("dunder_all")
                    if (allowed is not None and name not in allowed) or (allowed is None and name.startswith("_")):
                        continue
                    r = self.export_lookup(f2, name, depth + 1)
                    if r:
                        return r
        elif ff["language"] != "java":
            for e in ff["exports"]:
                if e.get("kind") == "reexport" and e["name"] in (name, "*"):
                    f2, _ = self.js_resolve(f, e["source"])
                    r = self.export_lookup(f2, name, depth + 1) if f2 else None
                    if r:
                        return r
        return None

    # ------------------------------------------------------------------ imports

    def _resolve_all_imports(self) -> None:
        for path, ff in sorted(self.facts.items()):
            lang = ff["language"]
            resolved_bindings: dict[str, dict] = {}
            for imp in ff["imports"]:
                if lang == "python":
                    targets = self._py_import(path, ff, imp)
                elif lang == "java":
                    targets = self._java_import(imp)
                else:
                    targets = self._js_import(path, imp["module"])
                for t in targets:
                    self.imports.append({"file": path, "line": imp["line"], "spec": imp["module"],
                                         "kind": imp["kind"], **t})
            for name, b in ff["extras"].get("bindings", {}).items():
                resolved_bindings[name] = self._resolve_binding(path, ff, b)
            self.file_bindings[path] = resolved_bindings
        self.imports.sort(key=lambda r: (r["file"], r["line"], r["spec"], r.get("target_file") or "",
                                         r.get("symbol") or ""))

    def _py_abs(self, ff: dict, spec: str) -> str:
        level = len(spec) - len(spec.lstrip("."))
        rest = spec[level:]
        if level == 0:
            return rest
        mod = ff["module"].split(".")
        is_pkg = ff["path"].endswith("__init__.py") or ff["path"].endswith("__init__.pyi")
        base = mod if is_pkg else mod[:-1]
        base = base[: len(base) - (level - 1)] if level > 1 else base
        return ".".join([*base, rest] if rest else base)

    def _py_module_file(self, mod: str) -> str | None:
        files = self.py_modules.get(mod)
        return files[0] if files else None

    def _py_import(self, path, ff, imp) -> list[dict]:
        absmod = self._py_abs(ff, imp["module"])
        out = []
        if imp["kind"] == "import":
            f = self._py_module_file(absmod)
            if f is None:  # "import a.b.c" may only match a prefix in repo
                parts = absmod.split(".")
                for i in range(len(parts) - 1, 0, -1):
                    f = self._py_module_file(".".join(parts[:i]))
                    if f:
                        break
            return [self._target(f, None, absmod, "python", "module-path")]
        names = imp.get("names") or []
        for n in names:
            nm = n["name"]
            if nm == "*":
                out.append(self._target(self._py_module_file(absmod), None, absmod, "python", "module-path"))
                continue
            sub = self._py_module_file(f"{absmod}.{nm}")
            if sub:
                out.append(self._target(sub, None, f"{absmod}.{nm}", "python", "submodule"))
                continue
            f = self._py_module_file(absmod)
            sym = self.export_lookup(f, nm) if f else None
            out.append(self._target(f, sym, absmod, "python", "module-path+symbol" if sym else "module-path",
                                    symbol_name=nm))
        return out

    def _target(self, f, sym, spec, lang, how, symbol_name=None) -> dict:
        if f:
            d = {"target_file": f, "resolution": how, "confidence": "high"}
            if sym:
                d["symbol"] = sym
            elif symbol_name:
                d["symbol_name"] = symbol_name
                d["note"] = "name not found as a top-level definition (may be re-exported or dynamic)"
                d["confidence"] = "medium"
            return d
        ext = external_package(spec, lang)
        return {"target_file": None, "external": ext[0], "stdlib": ext[1], "resolution": "external" if ext[0] else "unresolved",
                "confidence": "high" if ext[1] else "medium"}

    def _java_import(self, imp) -> list[dict]:
        name, kind = imp["module"], imp["kind"]
        if kind.endswith("wildcard"):
            files = self.java_packages.get(name) or ([self.java_classes[name]] if name in self.java_classes else [])
            if files:
                return [{"target_file": f, "resolution": "package-wildcard", "confidence": "medium"} for f in sorted(files)]
            return [self._target(None, None, name, "java", "")]
        cls = name.rsplit(".", 1)[0] if kind.startswith("static") else name
        f = self.java_classes.get(cls)
        while f is None and "." in cls:  # nested class import a.b.Outer.Inner
            cls = cls.rsplit(".", 1)[0]
            f = self.java_classes.get(cls) if cls.rsplit(".", 1)[-1][:1].isupper() else None
            if not cls.rsplit(".", 1)[-1][:1].isupper():
                break
        return [self._target(f, None, name, "java", "fqn")]

    def _js_import(self, path: str, spec: str) -> list[dict]:
        f, how = self.js_resolve(path, spec)
        if f:
            return [{"target_file": f, "resolution": how, "confidence": "high"}]
        return [self._target(None, None, spec, "js", "")]

    def js_resolve(self, path: str, spec: str) -> tuple[str | None, str]:
        if spec.startswith((".", "/")):
            base = PurePosixPath(path).parent / spec if spec.startswith(".") else PurePosixPath(spec.lstrip("/"))
            f = self._js_try(_normpath(str(base)))
            return f, "relative-path"
        for pat, targets, base in self.ts_paths:
            m = _match_ts_pattern(pat, spec)
            if m is None:
                continue
            for t in targets:
                cand = _normpath(str(PurePosixPath(base) / t.replace("*", m)))
                f = self._js_try(cand)
                if f:
                    return f, "tsconfig-paths"
        for w in self.workspace:
            if w["ecosystem"] == "npm" and (spec == w["name"] or spec.startswith(w["name"] + "/")):
                sub = spec[len(w["name"]):].lstrip("/")
                for cand in ([f"{w['path']}/{sub}" if w['path'] else sub] if sub else
                             [f"{w['path']}/src/index" if w['path'] else "src/index",
                              f"{w['path']}/index" if w['path'] else "index"]):
                    f = self._js_try(_normpath(cand))
                    if f:
                        return f, "workspace-package"
        return None, ""

    def _js_try(self, base: str) -> str | None:
        base = base.lstrip("/")
        cands = [base]
        stem = re.sub(r"\.(m|c)?js$", "", base)
        cands += [stem + e for e in JS_EXTS] + [f"{base}/index{e}" for e in JS_EXTS]
        for c in cands:
            if c in self.js_files:
                return c
        return None

    def _resolve_binding(self, path, ff, b) -> dict:
        lang = ff["language"]
        mod = b.get("module", "")
        name = b.get("name")
        if lang == "python":
            absmod = self._py_abs(ff, mod)
            if name:
                sub = self._py_module_file(f"{absmod}.{name}")
                if sub:
                    return {"kind": "module", "file": sub}
                f = self._py_module_file(absmod)
                if f:
                    sym = self.export_lookup(f, name)
                    return {"kind": "symbol", "file": f, "symbol": sym, "name": name} if sym else \
                        {"kind": "symbol-unknown", "file": f, "name": name}
                return {"kind": "external", "package": external_package(absmod, "python")[0], "name": name}
            f = self._py_module_file(absmod)
            return {"kind": "module", "file": f, "module": absmod} if f else \
                {"kind": "external", "package": external_package(absmod, "python")[0], "module": absmod}
        if lang == "java":
            if b.get("static"):
                f = self.java_classes.get(mod)
                return {"kind": "static-member", "file": f, "class_fqn": mod, "name": name} if f else \
                    {"kind": "external", "package": external_package(mod, "java")[0], "name": name}
            f = self.java_classes.get(mod)
            return {"kind": "class", "file": f, "class_fqn": mod} if f else \
                {"kind": "external", "package": external_package(mod, "java")[0], "class_fqn": mod}
        f, _how = self.js_resolve(path, mod)
        if f is None:
            return {"kind": "external", "package": external_package(mod, "js")[0], "name": name}
        if name in (None, "*"):
            return {"kind": "module", "file": f}
        if name == "default":
            syms = [s for s in self.facts[f]["symbols"] if s.get("default_export")]
            if syms:
                return {"kind": "symbol", "file": f, "symbol": syms[0]["id"], "name": syms[0]["name"]}
            return {"kind": "symbol-unknown", "file": f, "name": "default"}
        sym = self.export_lookup(f, name)
        return {"kind": "symbol", "file": f, "symbol": sym, "name": name} if sym else \
            {"kind": "symbol-unknown", "file": f, "name": name}

    # ------------------------------------------------------------------ helpers

    def java_class_in_scope(self, path: str, name: str) -> str | None:
        """Resolve a simple Java type name used in ``path`` to a class symbol id."""
        name = simple_type(name)
        b = self.file_bindings.get(path, {}).get(name)
        if b and b.get("kind") == "class" and b.get("file"):
            return self._class_sid(b["file"], name)
        pkg = self.facts[path].get("package") or ""
        f = self.java_classes.get(f"{pkg}.{name}" if pkg else name)
        if f:
            return self._class_sid(f, name)
        for imp in self.facts[path]["imports"]:
            if imp["kind"] == "wildcard":
                f = self.java_classes.get(f"{imp['module']}.{name}")
                if f:
                    return self._class_sid(f, name)
        return None

    def _class_sid(self, f: str, name: str) -> str | None:
        for s in self.facts[f]["symbols"]:
            if s["name"] == name and s["kind"] in ("class", "interface", "enum", "record", "annotation"):
                return s["id"]
        return None

    def py_module_has_submodule(self, f: str, name: str) -> bool:
        ff = self.facts.get(f)
        return bool(ff and ff["language"] == "python" and self._py_module_file(f"{ff['module']}.{name}"))

    def is_test_file(self, path: str) -> bool:
        return _is_testish(path)


def _is_testish(p: str) -> bool:
    """Path-based test-file rule (case-sensitive for Java class-name conventions)."""
    low = p.lower()
    name = PurePosixPath(p).name
    lname = name.lower()
    if re.search(r"(^|/)(tests?|__tests__|testing|spec|specs|e2e|src/test|src/androidtest)/", low):
        return True
    if lname.endswith((".py", ".pyi")):
        return lname.startswith("test_") or lname.endswith(("_test.py", "_tests.py")) or \
            lname in ("tests.py", "conftest.py")
    if re.search(r"\.(test|spec|e2e|cy)\.[cm]?[jt]sx?$", lname):
        return True
    if name.endswith(".java"):
        return re.search(r"(Test|Tests|IT|ITCase|TestCase)\.java$", name) is not None
    return False


def external_package(spec: str, lang: str) -> tuple[str | None, bool]:
    """(package name, is_stdlib) for an import that did not resolve inside the repo."""
    if not spec or spec.startswith("."):
        return None, False
    if lang == "python":
        top = spec.split(".")[0]
        return top, top in PY_STDLIB
    if lang == "java":
        if spec.startswith(JAVA_STD_PREFIXES):
            return ".".join(spec.split(".")[:2]), True
        parts = spec.split(".")
        pkg = ".".join(p for p in parts[:3] if p[:1].islower()) or spec
        return pkg, False
    if spec.startswith("node:"):
        return spec, True
    if spec in NODE_BUILTINS or spec.split("/")[0] in NODE_BUILTINS and not spec.startswith("@"):
        return spec.split("/")[0], True
    if spec.startswith(("http:", "https:", "data:")):
        return spec, False
    parts = spec.split("/")
    return ("/".join(parts[:2]) if spec.startswith("@") else parts[0]), False


def _normpath(p: str) -> str:
    out: list[str] = []
    for part in p.split("/"):
        if part in ("", "."):
            continue
        if part == "..":
            if out:
                out.pop()
            continue
        out.append(part)
    return "/".join(out)


def _strip_jsonc(s: str) -> str:
    out, i, n, in_str = [], 0, len(s), False
    while i < n:
        c = s[i]
        if in_str:
            out.append(c)
            if c == "\\" and i + 1 < n:
                out.append(s[i + 1])
                i += 1
            elif c == '"':
                in_str = False
        elif c == '"':
            in_str = True
            out.append(c)
        elif s.startswith("//", i):
            while i < n and s[i] != "\n":
                i += 1
            continue
        elif s.startswith("/*", i):
            j = s.find("*/", i + 2)
            i = n if j < 0 else j + 2
            continue
        else:
            out.append(c)
        i += 1
    return re.sub(r",(\s*[}\]])", r"\1", "".join(out))


def _load_ts_paths(root: Path, cfgs: list[str]) -> list[tuple[str, list[str], str]]:
    out = []
    for c in cfgs:
        try:
            data = json.loads(_strip_jsonc((root / c).read_text("utf-8", "replace")))
        except (OSError, ValueError):
            continue
        co = data.get("compilerOptions") or {}
        d = str(PurePosixPath(c).parent)
        d = "" if d == "." else d
        base = _normpath(f"{d}/{co.get('baseUrl', '.')}") if d else _normpath(co.get("baseUrl", "."))
        for pat, targets in sorted((co.get("paths") or {}).items()):
            out.append((pat, list(targets), base))
        if co.get("baseUrl"):
            out.append(("*", ["*"], base))
    return out


def _match_ts_pattern(pat: str, spec: str) -> str | None:
    if "*" not in pat:
        return "" if pat == spec else None
    pre, _, post = pat.partition("*")
    if spec.startswith(pre) and spec.endswith(post) and len(spec) >= len(pre) + len(post):
        return spec[len(pre): len(spec) - len(post) if post else None]
    return None
