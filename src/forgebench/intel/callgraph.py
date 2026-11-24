"""Static call graph with per-edge confidence and evidence type.

All edges are *inferred from syntax* (evidence_type ``static-syntactic``); none is
compiler-confirmed. Resolution rules, strongest first:

  high    lexical-scope, same-file, import-binding, module-attribute, class-attribute,
          static-call (Java ``Type.m()``), constructor (``new T()`` / ``T()`` of a known class)
  medium  self-method / super-method (receiver is ``self``/``this``/``super``; dynamic dispatch
          may pick an override), declared-type (Java/TS variable or field type), same-class overload
  low     unique-name (the only repo definition with that name; receiver unknown)

Calls that cannot be tied to one definition go to ``unresolved`` with a reason; calls into
packages outside the repository go to ``external``.
"""

from __future__ import annotations

import builtins
import re
from collections import defaultdict

from .adapters.java import simple_type
from .index import RepoIndex, external_package

CLASS_KINDS = ("class", "interface", "enum", "record", "annotation")
CALLABLE_KINDS = ("function", "method", "constructor")
PY_BUILTINS = set(dir(builtins))
JS_GLOBALS = {
    "console", "JSON", "Object", "Array", "Promise", "Math", "Number", "String", "Boolean", "Date",
    "Error", "TypeError", "RangeError", "Map", "Set", "WeakMap", "WeakSet", "Symbol", "RegExp",
    "parseInt", "parseFloat", "isNaN", "setTimeout", "clearTimeout", "setInterval", "clearInterval",
    "require", "fetch", "process", "Buffer", "encodeURIComponent", "decodeURIComponent", "Reflect",
    "Proxy", "BigInt", "structuredClone", "queueMicrotask", "describe", "it", "test", "expect",
    "beforeEach", "afterEach", "beforeAll", "afterAll", "jest", "vi", "window", "document",
    "URL", "URLSearchParams", "AbortController", "TextEncoder", "TextDecoder", "alert",
}
CONF_RANK = {"high": 3, "medium": 2, "low": 1}
_GEN = re.compile(r"<.*>|\[.*\]|\(.*\)")


class CallGraphBuilder:
    def __init__(self, ix: RepoIndex):
        self.ix = ix
        self.edges: dict[tuple[str, str], dict] = {}
        self.external: dict[tuple[str, str], dict] = {}
        self.unresolved: dict[tuple[str, str], dict] = {}
        self._class_cache: dict[tuple[str, str], str | None] = {}

    # ------------------------------------------------------------------ build

    def build(self) -> dict:
        ix = self.ix
        for path, ff in sorted(ix.facts.items()):
            lang = ff["language"]
            for c in ff["calls"]:
                caller = c.get("caller") or f"{path}#<module>"
                res = self._resolve(path, lang, c)
                kind, payload = res
                if kind == "edge":
                    callee, how, conf = payload
                    self._add_edge(caller, callee, path, c, how, conf)
                elif kind == "external":
                    key = (caller, payload)
                    e = self.external.setdefault(key, {"caller": caller, "package": payload,
                                                       "file": path, "lines": [], "calls": set()})
                    e["lines"].append(c["line"])
                    e["calls"].add(c.get("callee", c["name"])[:80])
                else:
                    reason, ncand = payload
                    key = (caller, c.get("callee", c["name"]))
                    u = self.unresolved.setdefault(key, {"caller": caller, "call": c.get("callee", c["name"])[:120],
                                                         "name": c["name"], "file": path, "lines": [],
                                                         "reason": reason, "candidates": ncand})
                    u["lines"].append(c["line"])
        inheritance, overrides = self._inheritance()
        edges = sorted(self.edges.values(), key=lambda e: (e["caller"], e["callee"]))
        for e in edges:
            e["lines"] = sorted(set(e["lines"]))
        external = sorted(({**e, "lines": sorted(set(e["lines"]))[:20], "count": len(e["lines"]),
                            "calls": sorted(e["calls"])[:10]} for e in self.external.values()),
                          key=lambda e: (e["caller"], e["package"]))
        unresolved = sorted(({**u, "lines": sorted(set(u["lines"]))} for u in self.unresolved.values()),
                            key=lambda u: (u["caller"], u["call"]))
        by_conf = defaultdict(int)
        by_how = defaultdict(int)
        for e in edges:
            by_conf[e["confidence"]] += 1
            by_how[e["resolution"]] += 1
        reasons = defaultdict(int)
        for u in unresolved:
            reasons[u["reason"]] += 1
        total_sites = sum(len(e["lines"]) for e in edges) + sum(e["count"] for e in external) + \
            sum(len(u["lines"]) for u in unresolved)
        return {
            "edges": edges, "external": external, "unresolved": unresolved,
            "inheritance": inheritance, "overrides": overrides,
            "stats": {
                "call_sites": total_sites,
                "internal_edges": len(edges),
                "internal_call_sites": sum(len(e["lines"]) for e in edges),
                "external_call_sites": sum(e["count"] for e in external),
                "unresolved_call_sites": sum(len(u["lines"]) for u in unresolved),
                "edges_by_confidence": dict(sorted(by_conf.items())),
                "edges_by_resolution": dict(sorted(by_how.items())),
                "unresolved_by_reason": dict(sorted(reasons.items())),
            },
        }

    def _add_edge(self, caller, callee, path, c, how, conf):
        key = (caller, callee)
        e = self.edges.get(key)
        if e is None:
            self.edges[key] = {"caller": caller, "callee": callee, "file": path, "lines": [c["line"]],
                               "call": c.get("callee", c["name"])[:120], "kind": c.get("kind", "call"),
                               "resolution": how, "confidence": conf, "basis": "inferred",
                               "evidence_type": "static-syntactic",
                               "cross_file": self.ix.symbol_file.get(callee) != path}
        else:
            e["lines"].append(c["line"])
            if CONF_RANK[conf] > CONF_RANK[e["confidence"]]:
                e["confidence"], e["resolution"] = conf, how

    # ------------------------------------------------------------------ resolution

    def _resolve(self, path, lang, c):
        name = c["name"]
        obj = c.get("object")
        scope = c.get("caller")
        if c.get("kind") == "dynamic":
            return ("unresolved", ("dynamic-callee", 0))
        if not obj:
            return self._resolve_bare(path, lang, scope, name, c.get("kind") == "new", c)
        return self._resolve_member(path, lang, scope, obj, name)

    def _ancestors(self, sid):
        while sid:
            yield sid
            sid = self.ix.symbols.get(sid, {}).get("parent")

    def _enclosing_class(self, sid):
        for a in self._ancestors(sid):
            if self.ix.symbols[a]["kind"] in CLASS_KINDS:
                return a
        return None

    def _callable_target(self, sid):
        """For a class, point at its constructor/__init__ when one exists."""
        s = self.ix.symbols.get(sid)
        if s and s["kind"] in CLASS_KINDS:
            for nm in ("__init__", "constructor", s["name"]):
                for m in self.ix.members.get(sid, {}).get(nm, []):
                    if self.ix.symbols[m]["kind"] in ("method", "constructor"):
                        return m
        return sid

    def _resolve_bare(self, path, lang, scope, name, is_new, c):
        ix = self.ix
        if lang == "java" and is_new:
            cls = ix.java_class_in_scope(path, c.get("callee") or name)
            if cls:
                return ("edge", (self._callable_target(cls), "constructor", "high"))
            return self._external_or_unresolved(path, lang, simple_type(c.get("callee") or name))
        # lexical scopes (nested functions), and for Java/TS the enclosing class
        for a in self._ancestors(scope):
            a_kind = ix.symbols[a]["kind"]
            hits = [m for m in ix.members.get(a, {}).get(name, []) if ix.symbols[m]["kind"] in CALLABLE_KINDS + CLASS_KINDS]
            if hits and (a_kind not in CLASS_KINDS or lang == "java"):
                if len(hits) == 1:
                    return ("edge", (self._callable_target(hits[0]), "lexical-scope" if a_kind not in CLASS_KINDS else "same-class", "high"))
                return ("edge", (hits[0], "same-class-overload", "medium"))
            if a_kind in CLASS_KINDS and lang == "java":
                inh = self._lookup_member(a, name, skip_self=True)
                if inh:
                    return ("edge", (inh, "inherited-method", "medium"))
        top = ix.top.get(path, {}).get(name)
        if top:
            return ("edge", (self._callable_target(top[0]), "same-file", "high"))
        b = ix.file_bindings.get(path, {}).get(name)
        if b:
            if b["kind"] == "symbol" and b.get("symbol"):
                return ("edge", (self._callable_target(b["symbol"]), "import-binding", "high"))
            if b["kind"] == "static-member" and b.get("file"):
                cls = ix._class_sid(b["file"], b["class_fqn"].rsplit(".", 1)[-1])
                m = self._lookup_member(cls, name) if cls else None
                if m:
                    return ("edge", (m, "static-import", "high"))
            if b["kind"] == "class" and b.get("file"):
                cls = ix._class_sid(b["file"], b["class_fqn"].rsplit(".", 1)[-1])
                if cls:
                    return ("edge", (self._callable_target(cls), "constructor", "high"))
            if b["kind"] == "external":
                return ("external", b.get("package") or "?")
            if b["kind"] == "symbol-unknown":
                return ("unresolved", ("imported-name-not-found", 0))
        if (lang == "python" and name in PY_BUILTINS) or (lang in ("javascript", "typescript", "tsx") and name in JS_GLOBALS):
            return ("unresolved", ("builtin", 0))
        for a in self._ancestors(scope):
            if any(p.get("name", "").lstrip("*") == name for p in ix.symbols[a].get("params") or []):
                return ("unresolved", ("call-of-parameter", 0))
        if lang in ("javascript", "typescript", "tsx") and is_new and name in JS_GLOBALS:
            return ("unresolved", ("builtin", 0))
        return self._unique_name(name, path, prefer=("function", "class"))

    def _resolve_member(self, path, lang, scope, obj, name):
        ix = self.ix
        obj_clean = _GEN.sub("", obj).strip()
        # self / this / super
        if obj_clean in ("self", "cls", "this") or obj_clean.startswith("super"):
            cls = self._enclosing_class(scope)
            if cls:
                m = self._lookup_member(cls, name, skip_self=obj_clean.startswith("super"))
                if m:
                    return ("edge", (m, "super-method" if obj_clean.startswith("super") else "self-method", "medium"))
                ext = self._external_base(cls)
                if ext:
                    return ("external", ext)
                return ("unresolved", ("member-not-found-on-self", 0))
        # this.field.m() / self.field.m() with a declared field type (TS / Java / annotated Python)
        mfield = re.match(r"^(?:this|self)\.(\w+)$", obj_clean)
        if mfield:
            cls = self._enclosing_class(scope)
            if cls:
                for f in ix.members.get(cls, {}).get(mfield.group(1), []):
                    t = ix.symbols[f].get("type")
                    tcls = self._class_ref(ix.symbol_file[f], t) if t else None
                    if tcls:
                        m = self._lookup_member(tcls, name)
                        if m:
                            return ("edge", (m, "declared-type", "medium"))
        first = obj_clean.split(".")[0]
        # Java: declared local/param/field types, then static Type.m()
        if lang == "java":
            t = None
            for a in self._ancestors(scope):
                lt = ix.symbols[a].get("local_types") or {}
                if obj_clean in lt:
                    t = lt[obj_clean]
                    break
            if t is None:
                cls = self._enclosing_class(scope)
                while cls and t is None:
                    for f in ix.members.get(cls, {}).get(obj_clean, []):
                        if ix.symbols[f]["kind"] == "field":
                            t = simple_type(ix.symbols[f].get("type", ""))
                    cls = ix.symbols[cls].get("parent")
            if t:
                tcls = ix.java_class_in_scope(path, t)
                if tcls:
                    m = self._lookup_member(tcls, name)
                    if m:
                        return ("edge", (m, "declared-type", "medium"))
                    return ("unresolved", ("member-not-found-on-type", 0))
                return self._external_or_unresolved(path, lang, t)
            if obj_clean[:1].isupper() and "." not in obj_clean:
                tcls = ix.java_class_in_scope(path, obj_clean)
                if tcls:
                    m = self._lookup_member(tcls, name)
                    if m:
                        return ("edge", (m, "static-call", "high"))
                else:
                    return self._external_or_unresolved(path, lang, obj_clean)
        # module / class bindings
        b = ix.file_bindings.get(path, {}).get(first)
        rest = obj_clean.split(".")[1:]
        if b:
            if b["kind"] == "module" and b.get("file"):
                f = b["file"]
                if rest and ff_lang(ix, f) == "python":  # import pkg.mod ; pkg.mod.f()
                    mod = ".".join([ix.facts[f]["module"], *rest])
                    f = ix._py_module_file(mod) or None
                    if f is None:
                        return ("unresolved", ("unknown-receiver", 0))
                elif rest:
                    return self._unique_member(name, path)
                sym = ix.export_lookup(f, name)
                if sym:
                    return ("edge", (self._callable_target(sym), "module-attribute", "high"))
                if ix.py_module_has_submodule(f, name):
                    return ("unresolved", ("submodule-object", 0))
                return ("unresolved", ("module-attribute-not-found", 0))
            if b["kind"] == "symbol" and b.get("symbol") and not rest:
                s = ix.symbols[b["symbol"]]
                if s["kind"] in CLASS_KINDS:
                    m = self._lookup_member(b["symbol"], name)
                    if m:
                        return ("edge", (m, "class-attribute", "high"))
            if b["kind"] in ("class",) and b.get("file") and not rest:
                cls = ix._class_sid(b["file"], b["class_fqn"].rsplit(".", 1)[-1])
                m = self._lookup_member(cls, name) if cls else None
                if m:
                    return ("edge", (m, "static-call", "high"))
            if b["kind"] == "external":
                return ("external", b.get("package") or "?")
        top = ix.top.get(path, {}).get(first)
        if top and not rest and ix.symbols[top[0]]["kind"] in CLASS_KINDS:
            m = self._lookup_member(top[0], name)
            if m:
                return ("edge", (m, "class-attribute", "high"))
        if lang == "python" and first in PY_BUILTINS:
            return ("unresolved", ("builtin", 0))
        if lang != "python" and lang != "java" and first in JS_GLOBALS:
            return ("unresolved", ("builtin", 0))
        return self._unique_member(name, path)

    def _unique_name(self, name, path, prefer):
        cands = [s for s in self.ix.by_name.get(name, []) if self.ix.symbols[s]["kind"] in prefer
                 and self.ix.symbols[s]["parent"] is None]
        if len(cands) == 1:
            return ("edge", (self._callable_target(cands[0]), "unique-name", "low"))
        if cands:
            return ("unresolved", ("ambiguous-name", len(cands)))
        return ("unresolved", ("not-found", 0))

    def _unique_member(self, name, path):
        cands = [s for s in self.ix.by_name.get(name, []) if self.ix.symbols[s]["kind"] in ("method",)]
        if len(cands) == 1:
            return ("edge", (cands[0], "unique-name", "low"))
        if cands:
            return ("unresolved", ("ambiguous-method", len(cands)))
        return ("unresolved", ("unknown-receiver", 0))

    def _external_or_unresolved(self, path, lang, type_name):
        b = self.ix.file_bindings.get(path, {}).get(type_name)
        if b and b["kind"] == "external":
            return ("external", b.get("package") or "?")
        if lang == "java":
            for imp in self.ix.facts[path]["imports"]:
                if imp["kind"] == "wildcard" and not self.ix.java_packages.get(imp["module"]):
                    return ("external", external_package(imp["module"] + "." + type_name, "java")[0])
            if type_name in JAVA_LANG:
                return ("external", "java.lang")
        return ("unresolved", ("unknown-type", 0))

    # ------------------------------------------------------------------ classes

    def _class_ref(self, path, ref_text):
        """Resolve a base-class / type reference written in ``path`` to a class symbol id."""
        if not ref_text:
            return None
        key = (path, ref_text)
        if key in self._class_cache:
            return self._class_cache[key]
        ix = self.ix
        txt = _GEN.sub("", ref_text).strip().split("|")[0].strip()
        lang = ix.facts[path]["language"]
        res = None
        if lang == "java":
            res = ix.java_class_in_scope(path, txt)
        else:
            parts = txt.split(".")
            top = ix.top.get(path, {}).get(parts[0])
            if top and len(parts) == 1 and ix.symbols[top[0]]["kind"] in CLASS_KINDS:
                res = top[0]
            else:
                b = ix.file_bindings.get(path, {}).get(parts[0])
                if b and b["kind"] == "symbol" and b.get("symbol") and len(parts) == 1:
                    res = b["symbol"] if ix.symbols[b["symbol"]]["kind"] in CLASS_KINDS else None
                elif b and b["kind"] == "module" and b.get("file") and len(parts) == 2:
                    t = ix.top.get(b["file"], {}).get(parts[1])
                    res = t[0] if t and ix.symbols[t[0]]["kind"] in CLASS_KINDS else None
        self._class_cache[key] = res
        return res

    def _bases(self, cls):
        s = self.ix.symbols[cls]
        f = self.ix.symbol_file[cls]
        return [self._class_ref(f, b) for b in (s.get("bases") or []) + (s.get("implements") or [])]

    def _external_base(self, cls, depth=0):
        """Package of the first base class (anywhere up the hierarchy) that is not in the repo."""
        if cls is None or depth > 12:
            return None
        s = self.ix.symbols[cls]
        f = self.ix.symbol_file[cls]
        for b in (s.get("bases") or []) + (s.get("implements") or []):
            r = self._class_ref(f, b)
            if r is None:
                root = _GEN.sub("", b).strip().split(".")[0]
                bind = self.ix.file_bindings.get(f, {}).get(root)
                if bind and bind.get("kind") == "external":
                    return bind.get("package") or root
                if bind and bind.get("kind") == "class" and not bind.get("file"):
                    return external_package(bind.get("class_fqn", root), "java")[0]
                if self.ix.facts[f]["language"] == "java" and root in JAVA_LANG:
                    return "java.lang"
                continue
            up = self._external_base(r, depth + 1)
            if up:
                return up
        return None

    def _lookup_member(self, cls, name, skip_self=False, depth=0):
        if cls is None or depth > 12:
            return None
        if not skip_self:
            hits = [m for m in self.ix.members.get(cls, {}).get(name, [])
                    if self.ix.symbols[m]["kind"] in CALLABLE_KINDS + ("field", "attribute")]
            if hits:
                return hits[0]
        for b in self._bases(cls):
            m = self._lookup_member(b, name, False, depth + 1)
            if m:
                return m
        return None

    def _inheritance(self):
        inh, ovr = [], []
        for sid, s in sorted(self.ix.symbols.items()):
            if s["kind"] not in CLASS_KINDS:
                continue
            f = self.ix.symbol_file[sid]
            for rel, lst in (("extends", s.get("bases") or []), ("implements", s.get("implements") or [])):
                for b in lst:
                    target = self._class_ref(f, b)
                    rec = {"class": sid, "relation": rel, "base": b, "target": target,
                           "file": f, "lines": s["lines"], "confidence": "high" if target else None,
                           "resolution": "resolved" if target else "external-or-unresolved"}
                    inh.append(rec)
            for mname, mids in sorted(self.ix.members.get(sid, {}).items()):
                for m in mids:
                    if self.ix.symbols[m]["kind"] != "method":
                        continue
                    parent = self._lookup_member(sid, mname, skip_self=True)
                    if parent and self.ix.symbols[parent]["kind"] in ("method",):
                        ovr.append({"method": m, "overrides": parent, "confidence": "medium",
                                    "basis": "inferred", "evidence_type": "name-match-in-base-class"})
        return inh, ovr


JAVA_LANG = {"String", "Integer", "Long", "Double", "Float", "Boolean", "Character", "Byte", "Short",
             "Object", "Math", "System", "Thread", "StringBuilder", "Class", "Enum", "Exception",
             "RuntimeException", "IllegalArgumentException", "IllegalStateException", "Iterable",
             "Runnable", "Number", "Void", "Record", "Throwable", "Error", "CharSequence", "Comparable"}


def ff_lang(ix: RepoIndex, f: str) -> str:
    return ix.facts[f]["language"]


def build_callgraph(ix: RepoIndex) -> dict:
    return CallGraphBuilder(ix).build()
