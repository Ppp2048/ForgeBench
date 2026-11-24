"""API endpoint and external-client discovery from extracted facts (no re-parsing).

Supported route styles:
  Python  FastAPI / Starlette routers (incl. include_router prefixes), Flask (route/verb decorators,
          blueprints), Django urls.py (path/re_path/include), DRF router.register
  JS/TS   Express / Fastify / Koa-router style ``x.get('/p', ...)`` (incl. ``use('/prefix', r)``),
          NestJS controllers, Next.js app-router ``route.ts`` and ``pages/api``
  Java    Spring MVC/WebFlux annotations, JAX-RS
  Other   .proto gRPC services, GraphQL SDL root types, OpenAPI/Swagger documents (listed)
"""

from __future__ import annotations

import json
import re
from collections import defaultdict
from pathlib import PurePosixPath

from .callgraph import CLASS_KINDS, CallGraphBuilder
from .evidence import HIGH, INFERRED, LOW, MEDIUM, OBSERVED, ev
from .index import RepoIndex

VERBS = ("get", "post", "put", "patch", "delete", "head", "options")
AUTH_RE = re.compile(r"(auth|jwt|oauth2?(?!PasswordRequestForm)|permission|perm_|roles?\b|admin|secur|guard|"
                     r"current_?user|currentuser|api_?key|protected|superuser|login_required|logged_in|bearer)", re.I)
# credential-issuing inputs (login forms) are evidence of an auth *endpoint*, not of a protected one
CREDENTIAL_INPUT_RE = re.compile(r"PasswordRequestForm|LoginForm|Credentials", re.I)
DOC_AUTH_RE = re.compile(r"^Api(BearerAuth|Security|OAuth2|BasicAuth|CookieAuth)$")  # Swagger docs only
PUBLIC_RE = re.compile(r"(AllowAny|Public|permitAll|anonymous)", re.I)
PY_APP_FACTORIES = {"FastAPI": "FastAPI", "APIRouter": "FastAPI", "Flask": "Flask", "Blueprint": "Flask",
                    "Starlette": "Starlette", "Sanic": "Sanic", "Quart": "Quart"}
JS_APP_FACTORIES = {"express": "Express", "Router": "Express", "express.Router": "Express",
                    "fastify": "Fastify", "Fastify": "Fastify", "Koa": "Koa", "KoaRouter": "Koa", "Hono": "Hono"}
SPRING_MAP = {"GetMapping": ["GET"], "PostMapping": ["POST"], "PutMapping": ["PUT"], "PatchMapping": ["PATCH"],
              "DeleteMapping": ["DELETE"], "RequestMapping": None}
JAXRS = {"GET", "POST", "PUT", "DELETE", "PATCH", "HEAD", "OPTIONS"}
NEST = {"Get": "GET", "Post": "POST", "Put": "PUT", "Patch": "PATCH", "Delete": "DELETE", "Options": "OPTIONS",
        "Head": "HEAD", "All": "*"}
HTTP_CLIENT_PKGS = {"requests", "httpx", "aiohttp", "urllib3", "urllib", "http", "axios", "got", "superagent",
                    "node-fetch", "ky", "undici", "okhttp3", "org.springframework.web", "java.net",
                    "org.apache.http", "feign"}


def _lit(v):
    if not v:
        return None
    if "str" in v:
        return v["str"]
    return None


def _lits(v):
    if not v:
        return []
    if "str" in v:
        return [v["str"]]
    if "list" in v:
        return v["list"]
    return []


def _join(*parts):
    out = "/".join(p.strip("/") for p in parts if p and p.strip("/"))
    return "/" + out if out else "/"


def _path_params(path):
    found = re.findall(r"\{(\w+)[^}]*\}|/:(\w+)|<(?:\w+:)?(\w+)>", path or "")
    return sorted({a or b or c for a, b, c in found})


class ApiDiscovery:
    def __init__(self, ix: RepoIndex, cg: CallGraphBuilder):
        self.ix = ix
        self.cg = cg
        self.endpoints: list[dict] = []
        self.mounts: list[dict] = []
        self.notes: list[str] = []

    def run(self) -> dict:
        self._python()
        self._js()
        self._java()
        other = self._other_specs()
        clients = self._clients()
        for i, e in enumerate(sorted(self.endpoints, key=lambda e: (e["path"], ",".join(e["methods"]), e["file"], e["lines"][0]))):
            e["id"] = f"ep{i + 1:04d}"
        eps = sorted(self.endpoints, key=lambda e: e["id"])
        by_fw = defaultdict(int)
        for e in eps:
            by_fw[e["framework"]] += 1
        return {"endpoints": eps, "mounts": sorted(self.mounts, key=lambda m: (m["file"], m["line"])),
                **other, "http_client_calls": clients,
                "stats": {"endpoints": len(eps), "by_framework": dict(sorted(by_fw.items())),
                          "with_auth_evidence": sum(1 for e in eps if e["auth"]["required"]),
                          "with_request_model": sum(1 for e in eps if e["request_models"]),
                          "with_response_model": sum(1 for e in eps if e["response_model"]),
                          "paths_incomplete": sum(1 for e in eps if not e["path_complete"]),
                          "http_client_calls": len(clients)},
                "notes": sorted(set(self.notes))}

    # ================================================================== Python
    def _py_router_vars(self):
        """module-level variables created by FastAPI()/APIRouter()/Flask()/Blueprint()."""
        out = {}
        for path, ff in self.ix.facts.items():
            if ff["language"] != "python":
                continue
            for s in ff["symbols"]:
                if s["kind"] == "variable" and s.get("value", {}).get("callee"):
                    callee = s["value"]["callee"].rsplit(".", 1)[-1]
                    if callee in PY_APP_FACTORIES:
                        pv = s["value"].get("kwargs", {}).get("prefix") or s["value"].get("kwargs", {}).get("url_prefix")
                        out[s["id"]] = {"framework": PY_APP_FACTORIES[callee], "symbol": s, "file": path,
                                        "prefix": self._py_value(path, pv)[0],
                                        "deps": s["value"].get("kwargs", {}).get("dependencies")}
        return out

    def _py_value(self, path, v):
        """(text, is_literal, how) for a captured argument. ``NAME`` and ``obj.ATTR`` are resolved
        when they name a module constant or a class-level default of a module-level instance
        (e.g. ``settings = Settings()`` with ``API_V1_STR: str = "/api/v1"``)."""
        if not v:
            return "", True, "absent"
        if "str" in v:
            return v["str"], True, "literal"
        expr = v.get("expr", "")
        lit = self._py_const(path, expr)
        if lit is not None:
            return lit, True, "constant-resolution"
        return "{" + expr + "}", False, "unresolved-expression"

    def _py_const(self, path, expr, depth=0):
        if depth > 3 or not re.match(r"^[A-Za-z_][\w.]*$", expr or ""):
            return None
        parts = expr.split(".")
        sid = self._py_resolve_obj(path, parts[0])
        if sid is None:
            return None
        s = self.ix.symbols[sid]
        f = self.ix.symbol_file[sid]
        val = (s.get("value") or {})
        if len(parts) == 1:
            m = re.match(r"""^[rRbBuU]?["']([^"']*)["']$""", val.get("expr", ""))
            return m.group(1) if m else None
        if len(parts) == 2 and val.get("callee"):
            cls = self.cg._class_ref(f, val["callee"])
            for attr in self.ix.members.get(cls, {}).get(parts[1], []) if cls else []:
                m = re.match(r"""^[rRbBuU]?["']([^"']*)["']$""", (self.ix.symbols[attr].get("value") or {}).get("expr", ""))
                if m:
                    return m.group(1)
        return None

    def _py_resolve_obj(self, path, expr):
        """``router`` / ``items.router`` / ``app`` -> variable symbol id."""
        expr = (expr or "").strip()
        parts = expr.split(".")
        top = self.ix.top.get(path, {}).get(parts[0])
        if top and len(parts) == 1:
            return top[0]
        b = self.ix.file_bindings.get(path, {}).get(parts[0])
        if not b:
            return None
        if b["kind"] == "symbol" and len(parts) == 1:
            return b.get("symbol")
        if b["kind"] == "module" and len(parts) == 2 and b.get("file"):
            t = self.ix.top.get(b["file"], {}).get(parts[1])
            return t[0] if t else None
        return None

    def _python(self):
        routers = self._py_router_vars()
        # mounts: x.include_router(r, prefix=..) / app.register_blueprint(bp, url_prefix=..)
        parent: dict[str, list[tuple[str | None, str, bool, dict]]] = defaultdict(list)
        for path, ff in self.ix.facts.items():
            if ff["language"] != "python":
                continue
            for c in ff["calls"]:
                if c["name"] not in ("include_router", "register_blueprint", "mount"):
                    continue
                args, kw = c.get("args", []), c.get("kwargs", {})
                if c["name"] == "mount":
                    continue
                child = self._py_resolve_obj(path, (args[0].get("expr") if args else "") or "")
                par = self._py_resolve_obj(path, c.get("object", ""))
                pv = kw.get("prefix") or kw.get("url_prefix")
                prefix, literal, how = self._py_value(path, pv)
                self.mounts.append({"file": path, "line": c["line"], "parent": par, "child": child,
                                    "prefix": prefix, "prefix_literal": literal, "prefix_resolution": how,
                                    "evidence": ev(path, (c["line"], c["line"]), "call:" + c["name"])})
                if child:
                    parent[child].append((par, prefix, literal, kw))

        def full_prefix(sid, depth=0):
            r = routers.get(sid)
            own = r["prefix"] if r else ""
            ps = parent.get(sid)
            if not ps or depth > 8:
                return [(own, True, [])]
            out = []
            for par, pref, literal, kw in ps:
                deps = [kw["dependencies"]] if "dependencies" in kw else []
                for up, lit_ok, up_deps in full_prefix(par, depth + 1) if par else [("", True, [])]:
                    out.append((_join(up, pref, own), lit_ok and literal, up_deps + deps))
            return out

        for path, ff in self.ix.facts.items():
            if ff["language"] != "python":
                continue
            for s in ff["symbols"]:
                if s["kind"] not in ("function", "method"):
                    continue
                for d in s.get("decorators", []):
                    name = d["name"]
                    obj, _, verb = name.rpartition(".")
                    if not obj or verb not in VERBS + ("route", "api_route", "websocket"):
                        continue
                    rsid = self._py_resolve_obj(path, obj)
                    r = routers.get(rsid)
                    fw = r["framework"] if r else ("Flask" if verb == "route" else "FastAPI-like")
                    conf = HIGH if r else MEDIUM
                    route = _lit((d.get("args") or [None])[0]) or _lit(d.get("kwargs", {}).get("path")) or \
                        _lit(d.get("kwargs", {}).get("rule"))
                    if route is None:
                        continue
                    if verb in ("route", "api_route"):
                        methods = [m.upper() for m in _lits(d.get("kwargs", {}).get("methods"))] or ["GET"]
                    elif verb == "websocket":
                        methods = ["WEBSOCKET"]
                    else:
                        methods = [verb.upper()]
                    prefixes = full_prefix(rsid) if rsid else [("", True, [])]
                    for pfx, literal, mount_deps in prefixes:
                        full = _join(pfx, route) if route != "" else _join(pfx)
                        if route.endswith("/") and not full.endswith("/"):
                            full += "/"
                        self.endpoints.append(self._py_endpoint(path, s, d, fw, methods, full, literal and conf == HIGH,
                                                                conf, r, mount_deps))
        self._django()

    def _py_endpoint(self, path, s, d, fw, methods, full, complete, conf, router, mount_deps):
        req, auth_ev = [], []
        pp = set(_path_params(full))
        for p in s.get("params", []):
            nm, typ, default = p.get("name", ""), p.get("type", ""), p.get("default", "")
            if nm in ("self", "cls", "request") or nm in pp:
                continue
            if CREDENTIAL_INPUT_RE.search(typ + default):
                continue
            if AUTH_RE.search(default) or (AUTH_RE.search(typ) and not self._is_model(path, typ)):
                auth_ev.append(ev(path, s["lines"], "parameter-dependency", MEDIUM, INFERRED, f"{nm}: {typ} = {default}"[:160]))
                continue
            if typ and "Depends" not in default:
                cls = self._model_class(path, typ)
                if cls:
                    req.append({"name": typ, "symbol": cls, "param": nm, "source": "parameter-annotation"})
        kw = d.get("kwargs", {})
        deps_src = [("route dependencies=", kw.get("dependencies")), ("router dependencies=", (router or {}).get("deps"))] + \
            [("include_router dependencies=", x) for x in mount_deps]
        for label, dv in deps_src:
            txt = (dv or {}).get("expr") or "" if isinstance(dv, dict) else ""
            if AUTH_RE.search(txt):
                auth_ev.append(ev(path, (d["line"], d["line"]), "dependencies-argument", MEDIUM, INFERRED, (label + txt)[:160]))
        for dd in s.get("decorators", []):
            if dd is not d and AUTH_RE.search(dd["name"]):
                auth_ev.append(ev(path, (dd["line"], dd["line"]), "decorator", MEDIUM, INFERRED, dd["name"]))
        resp = None
        rm = kw.get("response_model")
        if rm:
            txt = rm.get("expr") or rm.get("str")
            resp = {"name": txt, "symbol": self._model_class(path, txt), "source": "response_model"}
        elif "->" in (s.get("signature") or ""):
            txt = s["signature"].rsplit("->", 1)[1].strip()
            resp = {"name": txt, "symbol": self._model_class(path, txt), "source": "return-annotation"}
        return {"framework": fw, "methods": methods, "path": full, "path_params": sorted(pp),
                "path_complete": complete, "handler": s["id"], "file": path, "lines": s["lines"],
                "request_models": req, "response_model": resp,
                "auth": {"required": True if auth_ev else None, "evidence": auth_ev},
                "evidence": ev(path, (d["line"], s["lines"][1]), f"decorator:{d['name']}", conf, OBSERVED)}

    def _model_class(self, path, typ):
        if not typ:
            return None
        inner = re.findall(r"[A-Za-z_][\w.]*", typ)
        for name in inner:
            if name in ("list", "List", "Optional", "dict", "Dict", "Union", "None", "Annotated", "Sequence", "Any", "str", "int"):
                continue
            c = self.cg._class_ref(path, name)
            if c:
                return c
        return None

    def _is_model(self, path, typ):
        return self._model_class(path, typ) is not None

    def _django(self):
        # module -> prefix via include('app.urls')
        url_files = {p: ff for p, ff in self.ix.facts.items()
                     if ff["language"] == "python" and any(c["name"] in ("path", "re_path", "url") and not c.get("object")
                                                          for c in ff["calls"]) and PurePosixPath(p).name.startswith("urls")}
        if not url_files:
            return
        prefix_of: dict[str, list[str]] = defaultdict(list)
        children = []
        for p, ff in url_files.items():
            for c in ff["calls"]:
                if c["name"] in ("path", "re_path", "url") and not c.get("object"):
                    args = c.get("args", [])
                    route = _lit(args[0]) if args else None
                    target = args[1].get("expr", "") if len(args) > 1 else ""
                    m = re.match(r"include\(\s*['\"]([\w.]+)['\"]", target)
                    if route is not None and m:
                        children.append((p, route, m.group(1)))
        mod_file = {ff["module"]: p for p, ff in url_files.items()}
        for p, route, mod in children:
            f = mod_file.get(mod) or next((x for m, x in mod_file.items() if m.endswith("." + mod) or m == mod), None)
            if f:
                prefix_of[f].append((p, route))
                self.mounts.append({"file": p, "line": 0, "parent": p, "child": f, "prefix": route,
                                    "prefix_literal": True, "evidence": ev(p, None, "django-include")})

        def pref(f, depth=0):
            if not prefix_of.get(f) or depth > 6:
                return [""]
            return [a + r for parent, r in prefix_of[f] for a in pref(parent, depth + 1)]

        for p, ff in sorted(url_files.items()):
            for c in ff["calls"]:
                if c["name"] not in ("path", "re_path", "url") or c.get("object"):
                    continue
                args = c.get("args", [])
                route = _lit(args[0]) if args else None
                target = args[1].get("expr", "") if len(args) > 1 else ""
                if route is None or target.startswith("include("):
                    continue
                view = target.split(".as_view")[0]
                handler = self._py_resolve_obj(p, view) or (self.cg._class_ref(p, view))
                methods = ["*"]
                if handler and self.ix.symbols[handler]["kind"] in CLASS_KINDS:
                    ms = [m.upper() for m in self.ix.members.get(handler, {}) if m in VERBS]
                    methods = sorted(ms) or ["*"]
                for pre in pref(p):
                    full = "/" + (pre + route).lstrip("^").rstrip("$").lstrip("/")
                    self.endpoints.append({
                        "framework": "Django", "methods": methods, "path": full, "path_params": _path_params(full),
                        "path_complete": True, "handler": handler, "file": p, "lines": [c["line"], c["line"]],
                        "request_models": [], "response_model": None,
                        "auth": {"required": None, "evidence": []},
                        "evidence": ev(p, (c["line"], c["line"]), f"call:{c['name']}", HIGH, OBSERVED)})

    # ================================================================== JS / TS
    def _js(self):
        router_vars = {}
        for path, ff in self.ix.facts.items():
            if ff["language"] not in ("javascript", "typescript", "tsx"):
                continue
            for s in ff["symbols"]:
                if s["kind"] == "variable" and s.get("value", {}).get("callee"):
                    callee = s["value"]["callee"]
                    if callee in JS_APP_FACTORIES or callee.rsplit(".", 1)[-1] in JS_APP_FACTORIES:
                        router_vars[(path, s["name"])] = JS_APP_FACTORIES.get(callee) or JS_APP_FACTORIES[callee.rsplit(".", 1)[-1]]
        # app.use('/prefix', routerModule)
        file_prefix: dict[str, list[str]] = defaultdict(list)
        for path, ff in self.ix.facts.items():
            if ff["language"] not in ("javascript", "typescript", "tsx"):
                continue
            for c in ff["calls"]:
                if c["name"] != "use" or not c.get("args") or len(c["args"]) < 2:
                    continue
                pre = _lit(c["args"][0])
                tgt = c["args"][-1].get("expr", "")
                if pre is None or not tgt:
                    continue
                b = self.ix.file_bindings.get(path, {}).get(tgt.split(".")[0].split("(")[0])
                if b and b.get("file"):
                    file_prefix[b["file"]].append(pre)
                    self.mounts.append({"file": path, "line": c["line"], "parent": path, "child": b["file"],
                                        "prefix": pre, "prefix_literal": True,
                                        "evidence": ev(path, (c["line"], c["line"]), "call:use")})
        for path, ff in sorted(self.ix.facts.items()):
            if ff["language"] not in ("javascript", "typescript", "tsx"):
                continue
            for c in ff["calls"]:
                verb = c["name"]
                if verb not in VERBS + ("all",) or not c.get("object") or not c.get("args"):
                    continue
                route = _lit(c["args"][0])
                if route is None or not route.startswith("/"):
                    continue
                obj = c["object"]
                fw = router_vars.get((path, obj))
                conf = HIGH if fw else (MEDIUM if obj in ("app", "router", "server", "api", "routes", "fastify") else None)
                if conf is None:
                    continue
                handler_args = c["args"][1:]
                auth_ev = [ev(path, (c["line"], c["line"]), "middleware-argument", MEDIUM, INFERRED, a.get("expr"))
                           for a in handler_args[:-1] if AUTH_RE.search(a.get("expr", ""))]
                h = handler_args[-1].get("expr") if handler_args else None
                handler = None
                if h and re.match(r"^[\w.]+$", h):
                    parts = h.split(".")
                    t = self.ix.top.get(path, {}).get(parts[0])
                    handler = t[0] if t and len(parts) == 1 else None
                    if handler is None:
                        b = self.ix.file_bindings.get(path, {}).get(parts[0])
                        if b and b.get("kind") == "symbol" and len(parts) == 1:
                            handler = b.get("symbol")
                        elif b and b.get("kind") == "module" and b.get("file") and len(parts) == 2:
                            t2 = self.ix.top.get(b["file"], {}).get(parts[1])
                            handler = t2[0] if t2 else None
                for pre in (file_prefix.get(path) or [""]):
                    full = _join(pre, route)
                    self.endpoints.append({
                        "framework": fw or "Express-like", "methods": [verb.upper() if verb != "all" else "*"],
                        "path": full, "path_params": _path_params(full), "path_complete": True,
                        "handler": handler, "handler_expr": h, "file": path, "lines": [c["line"], c["line"]],
                        "request_models": [], "response_model": None,
                        "auth": {"required": True if auth_ev else None, "evidence": auth_ev},
                        "evidence": ev(path, (c["line"], c["line"]), f"call:{obj}.{verb}", conf, OBSERVED)})
        self._nest()
        self._next()

    def _nest(self):
        global_prefix = ""
        for path, ff in self.ix.facts.items():
            for c in ff["calls"]:
                if c["name"] == "setGlobalPrefix" and c.get("args") and _lit(c["args"][0]):
                    global_prefix = _lit(c["args"][0])
                    self.notes.append(f"NestJS global prefix '{global_prefix}' from {path}:{c['line']}")
        middleware = self._nest_middleware()
        for path, ff in sorted(self.ix.facts.items()):
            if ff["language"] not in ("typescript", "tsx", "javascript"):
                continue
            for s in ff["symbols"]:
                if s["kind"] != "class":
                    continue
                cdec = next((d for d in s.get("decorators", []) if d["name"] == "Controller"), None)
                if not cdec:
                    continue
                a0 = (cdec.get("args") or [None])[0]
                cpre = _lit(a0) or ""
                if a0 and "expr" in a0:
                    m = re.search(r"path\s*:\s*['\"]([^'\"]+)", a0["expr"])
                    cpre = m.group(1) if m else cpre
                class_auth = [d for d in s.get("decorators", []) if not DOC_AUTH_RE.match(d["name"])
                              and AUTH_RE.search(d["name"] + json.dumps(d.get("args", "")))]
                class_doc = [d for d in s.get("decorators", []) if DOC_AUTH_RE.match(d["name"])]
                for mid in sorted(x for xs in self.ix.members.get(s["id"], {}).values() for x in xs):
                    m = self.ix.symbols[mid]
                    for d in m.get("decorators", []):
                        if d["name"] not in NEST:
                            continue
                        route = _lit((d.get("args") or [None])[0]) or ""
                        full = _join(global_prefix, cpre, route)
                        auth = [ev(path, (x["line"], x["line"]), "decorator", MEDIUM, INFERRED, x["name"])
                                for x in class_auth + [x for x in m.get("decorators", []) if not DOC_AUTH_RE.match(x["name"])
                                                       and AUTH_RE.search(x["name"] + json.dumps(x.get("args", "")))]]
                        doc = [ev(path, (x["line"], x["line"]), "api-doc-decorator", MEDIUM, OBSERVED, x["name"])
                               for x in class_doc + [x for x in m.get("decorators", []) if DOC_AUTH_RE.match(x["name"])]]
                        for mw_path, mw_methods, mw_ev in middleware:
                            if _join(global_prefix, mw_path) == full and ("*" in mw_methods or NEST[d["name"]] in mw_methods):
                                auth.append(mw_ev)
                        public = any(PUBLIC_RE.search(x["name"]) for x in m.get("decorators", []))
                        req = []
                        for p in m.get("params", []):
                            if any(x["name"] == "Body" for x in p.get("decorators", [])) and p.get("type"):
                                req.append({"name": p["type"], "symbol": self._model_class(path, p["type"]),
                                            "param": p["name"], "source": "@Body"})
                        sig = m.get("signature") or ""
                        rt = sig.rsplit(")", 1)[-1].lstrip(": ").strip() if ")" in sig else ""
                        self.endpoints.append({
                            "framework": "NestJS", "methods": [NEST[d["name"]]], "path": full,
                            "path_params": _path_params(full), "path_complete": True, "handler": mid, "file": path,
                            "lines": m["lines"], "request_models": req,
                            "response_model": {"name": rt, "symbol": self._model_class(path, rt), "source": "return-type"} if rt else None,
                            "auth": {"required": False if public else (True if auth else None), "evidence": auth,
                                     "documented": doc or None},
                            "evidence": ev(path, (d["line"], m["lines"][1]), f"decorator:@{d['name']}", HIGH, OBSERVED)})

    def _nest_middleware(self):
        """``consumer.apply(AuthMiddleware).forRoutes({path, method}, ...)`` -> [(path, methods, evidence)]."""
        out = []
        for path, ff in sorted(self.ix.facts.items()):
            for c in ff["calls"]:
                if c["name"] != "forRoutes" or not AUTH_RE.search(re.sub(r"\s+", "", c.get("callee", ""))):
                    continue
                for a in c.get("args", []):
                    txt = a.get("expr") or a.get("str") or ""
                    pm = re.search(r"path\s*:\s*['\"]([^'\"]+)", txt) if "expr" in a else None
                    route = pm.group(1) if pm else a.get("str")
                    if route is None:
                        continue
                    mm = re.search(r"RequestMethod\.(\w+)", txt)
                    meth = {"*"} if not mm or mm.group(1) == "ALL" else {mm.group(1)}
                    out.append((route, meth, ev(path, (c["line"], c["line"]), "middleware:forRoutes", HIGH, OBSERVED,
                                                re.sub(r"\s+", "", c.get("callee", ""))[:80] + " " + txt[:80])))
        return out

    def _next(self):
        for path, ff in sorted(self.ix.facts.items()):
            p = PurePosixPath(path)
            parts = p.parts
            if p.stem == "route" and "app" in parts:
                i = len(parts) - 1 - parts[::-1].index("app")
                segs = [s for s in parts[i + 1:-1] if not (s.startswith("(") and s.endswith(")"))]
                route = "/" + "/".join(re.sub(r"^\[(?:\.\.\.)?(\w+)\]$", r"{\1}", s) for s in segs)
                for s in ff["symbols"]:
                    if s["parent"] is None and s["name"] in [v.upper() for v in VERBS] and s.get("exported"):
                        self.endpoints.append({
                            "framework": "Next.js", "methods": [s["name"]], "path": route, "path_params": _path_params(route),
                            "path_complete": True, "handler": s["id"], "file": path, "lines": s["lines"],
                            "request_models": [], "response_model": None, "auth": {"required": None, "evidence": []},
                            "evidence": ev(path, s["lines"], "file-convention:app-router", HIGH, INFERRED)})
            elif "pages" in parts and "api" in parts and parts.index("api") == parts.index("pages") + 1:
                i = parts.index("api")
                segs = list(parts[i + 1:-1]) + ([] if p.stem == "index" else [p.stem])
                route = "/api/" + "/".join(re.sub(r"^\[(?:\.\.\.)?(\w+)\]$", r"{\1}", s) for s in segs)
                h = next((s["id"] for s in ff["symbols"] if s.get("default_export")), None)
                self.endpoints.append({
                    "framework": "Next.js", "methods": ["*"], "path": route.rstrip("/") or "/api",
                    "path_params": _path_params(route), "path_complete": True, "handler": h, "file": path,
                    "lines": [1, ff.get("loc", 1)], "request_models": [], "response_model": None,
                    "auth": {"required": None, "evidence": []},
                    "evidence": ev(path, None, "file-convention:pages-api", HIGH, INFERRED)})

    # ================================================================== Java
    def _java(self):
        for path, ff in sorted(self.ix.facts.items()):
            if ff["language"] != "java":
                continue
            for s in ff["symbols"]:
                if s["kind"] != "class":
                    continue
                anns = {d["name"]: d for d in s.get("decorators", [])}
                is_spring = "RestController" in anns or "Controller" in anns
                is_jaxrs = "Path" in anns
                if not (is_spring or is_jaxrs or "RequestMapping" in anns):
                    continue
                if is_spring or "RequestMapping" in anns:
                    rm = anns.get("RequestMapping")
                    cpaths = self._spring_paths(rm) if rm else [""]
                else:
                    cpaths = self._spring_paths(anns["Path"])
                class_auth = [d for d in s.get("decorators", []) if d["name"] in ("PreAuthorize", "Secured", "RolesAllowed")]
                for mid in sorted(x for xs in self.ix.members.get(s["id"], {}).values() for x in xs):
                    m = self.ix.symbols[mid]
                    if m["kind"] != "method":
                        continue
                    manns = {d["name"]: d for d in m.get("decorators", [])}
                    hit = None
                    if is_jaxrs or "Path" in manns:
                        verbs = [v for v in manns if v in JAXRS]
                        if verbs:
                            hit = (verbs, self._spring_paths(manns["Path"]) if "Path" in manns else [""], manns.get(verbs[0]), "JAX-RS")
                    for an, methods in SPRING_MAP.items():
                        if an in manns:
                            d = manns[an]
                            if methods is None:
                                mt = d.get("kwargs", {}).get("method")
                                txt = json.dumps(mt) if mt else ""
                                methods = sorted(set(re.findall(r"\b(GET|POST|PUT|PATCH|DELETE|HEAD|OPTIONS)\b", txt))) or ["*"]
                            hit = (methods, self._spring_paths(d), d, "Spring")
                    if not hit:
                        continue
                    methods, mpaths, d, fw = hit
                    auth = [ev(path, (x["line"], x["line"]), "annotation", HIGH, OBSERVED, x["name"])
                            for x in class_auth + [x for x in m.get("decorators", []) if x["name"] in ("PreAuthorize", "Secured", "RolesAllowed")]]
                    req = [{"name": p["type"], "symbol": self.ix.java_class_in_scope(path, p["type"]), "param": p["name"],
                            "source": "@RequestBody"} for p in m.get("params", [])
                           if any(x["name"] == "RequestBody" for x in p.get("decorators", []))]
                    form = [{"name": p["type"], "symbol": self.ix.java_class_in_scope(path, p["type"]), "param": p["name"],
                             "source": "@ModelAttribute/@Valid"} for p in m.get("params", [])
                            if any(x["name"] in ("ModelAttribute", "Valid") for x in p.get("decorators", []))]
                    rt = m.get("return_type")
                    resp = None
                    if rt and rt != "void":
                        resp = {"name": rt, "symbol": self.ix.java_class_in_scope(path, rt), "source": "return-type"}
                        if "Controller" in anns and "RestController" not in anns and rt == "String" and "ResponseBody" not in manns:
                            resp["source"] = "view-name (MVC controller returns a template name)"
                    for cp in cpaths:
                        for mp in mpaths:
                            full = _join(cp, mp)
                            self.endpoints.append({
                                "framework": fw, "methods": methods, "path": full, "path_params": _path_params(full),
                                "path_complete": True, "handler": mid, "file": path, "lines": m["lines"],
                                "request_models": req + form, "response_model": resp,
                                "auth": {"required": True if auth else None, "evidence": auth},
                                "evidence": ev(path, (d["line"], m["lines"][1]), f"annotation:@{d['name']}", HIGH, OBSERVED)})

    @staticmethod
    def _spring_paths(d):
        if not d:
            return [""]
        vals = []
        for a in d.get("args", []) or []:
            vals += _lits(a)
        for k in ("value", "path"):
            vals += _lits(d.get("kwargs", {}).get(k))
        return vals or [""]

    # ================================================================== other API kinds
    def _other_specs(self):
        rpc, gql, specs = [], [], []
        for path in sorted(self.ix.tech.get("_all_paths", [])):
            low = path.lower()
            try:
                if low.endswith(".proto"):
                    txt = (self.ix.root / path).read_text("utf-8", "replace")
                    for sm in re.finditer(r"service\s+(\w+)\s*\{(.*?)\n\}", txt, re.S):
                        start = txt[: sm.start()].count("\n") + 1
                        for rm in re.finditer(r"rpc\s+(\w+)\s*\(\s*(stream\s+)?([\w.]+)\s*\)\s*returns\s*\(\s*(stream\s+)?([\w.]+)", sm.group(2)):
                            ln = start + sm.group(0)[: rm.start() + len(sm.group(0)) - len(sm.group(2))].count("\n")
                            rpc.append({"kind": "grpc", "service": sm.group(1), "method": rm.group(1),
                                        "request": rm.group(3), "response": rm.group(5),
                                        "streaming": {"client": bool(rm.group(2)), "server": bool(rm.group(4))},
                                        "evidence": ev(path, (ln, ln), "regex:proto", MEDIUM, OBSERVED)})
                elif low.endswith((".graphql", ".gql")):
                    txt = (self.ix.root / path).read_text("utf-8", "replace")
                    for tm in re.finditer(r"(?:extend\s+)?type\s+(Query|Mutation|Subscription)\s*\{(.*?)\}", txt, re.S):
                        ln = txt[: tm.start()].count("\n") + 1
                        for fm in re.finditer(r"^\s*(\w+)\s*(\(|:)", tm.group(2), re.M):
                            gql.append({"kind": "graphql", "root": tm.group(1), "field": fm.group(1),
                                        "evidence": ev(path, (ln, ln), "regex:graphql-sdl", MEDIUM, OBSERVED)})
                elif re.search(r"(^|/)(openapi|swagger)[^/]*\.(json|ya?ml)$", low):
                    specs.append({"path": path, "evidence": ev(path, None, "file-name", MEDIUM, INFERRED)})
            except OSError:
                continue
        return {"rpc_services": rpc, "graphql_operations": gql, "openapi_documents": specs}

    def _clients(self):
        out = []
        for e in self.cg.external.values():
            pkg = e["package"]
            if pkg.split(".")[0] in HTTP_CLIENT_PKGS or pkg in HTTP_CLIENT_PKGS:
                out.append({"caller": e["caller"], "package": pkg, "file": e["file"], "calls": sorted(e["calls"])[:10],
                            "lines": sorted(set(e["lines"]))[:10],
                            "evidence": ev(e["file"], (min(e["lines"]), max(e["lines"])), "external-call", MEDIUM, INFERRED)})
        for path, ff in self.ix.facts.items():
            for c in ff["calls"]:
                if c["name"] == "fetch" and not c.get("object") and c.get("args"):
                    url = _lit(c["args"][0]) or c["args"][0].get("expr")
                    out.append({"caller": c.get("caller") or f"{path}#<module>", "package": "fetch (global)", "file": path,
                                "calls": [f"fetch({url})"[:120]], "lines": [c["line"]],
                                "evidence": ev(path, (c["line"], c["line"]), "call:fetch", MEDIUM, OBSERVED)})
        return sorted(out, key=lambda r: (r["file"], r["lines"][0], r["package"]))


def discover_apis(ix: RepoIndex, cg: CallGraphBuilder) -> dict:
    return ApiDiscovery(ix, cg).run()
