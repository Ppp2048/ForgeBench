"""Domain understanding: entities, operations, capabilities, workflows, services, rules, integrations.

All facts are derived from Phase 2 artifacts or from verified source lines; every record carries evidence.
"""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from pathlib import PurePosixPath

from .intel import Intel, camel_tokens, singular
from .source import Source, field_constraints, query_capabilities, rules_in_symbol

REPR_EXCLUDE = re.compile(r"(Service|Controller|Repository|Module|Validator|Formatter|Tests?|Middleware|Guard|"
                          r"Config|Configuration|Factory|Router|Handler|Resolver|Pipe|Interceptor|Spec|Mock)(Impl)?$")
REPR_WORDS = {"base", "create", "update", "public", "dto", "ro", "data", "request", "response", "in", "out", "me",
              "register", "read", "detail", "details", "summary", "list", "page", "form", "input", "output",
              "payload", "schema", "view", "private", "new", "edit", "patch", "info", "result", "results", "query"}
ROLE_WORDS = {"controller", "service", "repository", "module", "formatter", "validator", "entity", "resolver",
              "handler", "router", "routes", "dao", "mapper", "manager", "store", "gateway", "client", "impl"}
VERB_WORDS = {"get", "find", "create", "update", "delete", "remove", "save", "add", "list", "read", "by", "all",
              "count", "set", "load", "fetch", "search", "email", "id", "name", "for", "with", "of"}
USER_LIKE = re.compile(r"^(user|account|member|customer|person)$", re.I)
ACTION_WORDS = {"new": "create", "edit": "update", "find": "search"}
SELF_ALIASES = {"me", "current", "self"}
VIEW_RETURN = {"String", "ModelAndView", "View"}
NOTIFY_RX = re.compile(r"^(send|notify|publish|emit|dispatch|enqueue)([_A-Z]|$)|^(generate|render|build|compose)_\w*(email|mail|notification)")
EVENT_MARKERS = re.compile(r"\b(EventEmitter2?|@OnEvent|ApplicationEventPublisher|@EventListener|@TransactionalEventListener|"
                           r"post_save|pre_save|Signal\(|BackgroundTasks|@Async|@Scheduled|celery|@shared_task|\.delay\()")


def entity_name(model_name: str) -> str:
    n = re.sub(r"(Entity|Model|Record|Table|Orm)$", "", model_name)
    return n or model_name


def api_prefix(endpoints: list[dict]) -> str:
    paths = [e["path"] for e in endpoints if e.get("path_complete", True)]
    if not paths:
        return ""
    split = [[s for s in p.split("/") if s] for p in paths]
    pre = []
    for parts in zip(*split):
        if len(set(parts)) == 1 and not parts[0].startswith(("{", ":")) and parts[0] in ("api",) or \
                (pre and pre[-1] == "api" and len(set(parts)) == 1 and re.fullmatch(r"v\d+", parts[0] or "")):
            pre.append(parts[0])
        else:
            break
    return "/" + "/".join(pre) if pre else ""


class Domain:
    def __init__(self, ix: Intel, src: Source):
        self.ix, self.src = ix, src
        self.prefix = api_prefix(ix.endpoints)
        self._entities()
        self._operations()
        self._services()
        self._workflows()
        self._rules()
        self._integrations()
        self._test_harness()
        self._capabilities()

    # ------------------------------------------------------------------ entities
    def _entities(self):
        ix = self.ix
        ents: dict[str, dict] = {}
        self.base_types = []
        for m in sorted(ix.models, key=lambda m: m["id"]):
            sym = ix.symbols.get(m["id"], {})
            anns = {d.get("name") for d in sym.get("decorators") or []}
            abstract = m.get("table") is None and m["orm"] == "JPA" or "MappedSuperclass" in anns or "Embeddable" in anns
            if abstract or ix.is_test(m["id"]):
                self.base_types.append({"model": m["id"], "name": m["name"], "evidence": m["evidence"]})
                continue
            name = entity_name(m["name"])
            if name in ents:  # same entity in two ORMs (rare): keep both models
                ents[name]["models"].append(m["id"])
                continue
            ents[name] = {
                "id": f"entity:{name}", "name": name, "models": [m["id"]], "orm": m["orm"], "table": m.get("table"),
                "file": m["file"], "fields": [{k: f.get(k) for k in ("name", "type", "column_type", "primary_key",
                                                                      "foreign_key", "unique", "lines") if f.get(k) is not None}
                                              for f in m["fields"]],
                "relationships": [], "parents": [], "children": [], "representations": [], "components": [],
                "user_like": bool(USER_LIKE.match(name)), "evidence": m["evidence"],
            }
        model_to_entity = {mid: e["name"] for e in ents.values() for mid in e["models"]}
        by_lower = {e["name"].lower(): e["name"] for e in ents.values()}

        def target_entity(r):
            t = r.get("target_model")
            if t in model_to_entity:
                return model_to_entity[t]
            n = r.get("target_name") or ""
            return by_lower.get(entity_name(n).lower()) or by_lower.get(singular(n))

        for r in self.ix.relationships:
            src_e = model_to_entity.get(r.get("source_model"))
            if not src_e:
                continue
            tgt = target_entity(r)
            rel = {"field": r.get("field"), "kind": r.get("kind"), "target": tgt, "evidence": r.get("evidence")}
            ents[src_e]["relationships"].append(rel)
            if not tgt or tgt == src_e:
                continue
            kind = (r.get("kind") or "").lower()
            if kind in ("many-to-one", "foreign-key") or (kind == "relationship" and self._is_fk_side(ents[src_e], r)):
                self._link(ents, parent=tgt, child=src_e, via=r)
            elif kind == "one-to-many":
                self._link(ents, parent=src_e, child=tgt, via=r)
        # representations (schemas / DTOs / view models)
        for s in sorted(ix.symbols.values(), key=lambda s: s["id"]):
            if s["kind"] not in ("class", "interface", "type_alias") or s.get("parent") or ix.is_test(s["id"]):
                continue
            if s["id"] in model_to_entity or REPR_EXCLUDE.search(s["name"]):
                continue
            f = ix.file_of(s["id"])
            if ix.layer.get(f) in ("ui", "test") or self.src_generated(f):
                continue
            best = self._token_entity(s["name"], ents, REPR_WORDS)
            if best and ix.language_of(f) == ix.language_of(ents[best]["file"]):
                ents[best]["representations"].append(s["id"])
        # role components named after the entity (OwnerController, ArticleService, VetRepository, crud funcs)
        for sid, role in sorted(ix.roles.items()):
            if sid in model_to_entity or self.src_generated(ix.file_of(sid)) or ix.is_test(sid):
                continue
            best = self._token_entity(role["name"], ents, ROLE_WORDS, prefix_only=True)
            if best:
                ents[best]["components"].append({"symbol": sid, "role": role["role"], "evidence": role.get("evidence")})
        for e in ents.values():
            e["representations"].sort()
            e["components"].sort(key=lambda c: c["symbol"])
        self.entities = dict(sorted(ents.items()))
        self.model_to_entity = model_to_entity

    def src_generated(self, path: str) -> bool:
        from .source import is_generated
        return is_generated(self.src, path) is not None

    @staticmethod
    def _token_entity(name: str, ents: dict, vocab: set, prefix_only: bool = False) -> str | None:
        """Longest entity whose camel tokens appear in `name`, with every other token from `vocab`."""
        toks = camel_tokens(name)
        best = None
        for e in ents.values():
            et = camel_tokens(e["name"])
            n = len(et)
            starts = [0] if prefix_only else range(len(toks) - n + 1)
            for i in starts:
                window = toks[i:i + n]
                if len(window) == n and window[:-1] == et[:-1] and singular(window[-1]) == et[-1]:
                    rest = toks[:i] + toks[i + n:]
                    if all(t in vocab for t in rest) and (not prefix_only or rest):
                        if best is None or n > len(camel_tokens(best)):
                            best = e["name"]
        return best

    @staticmethod
    def _is_fk_side(ent, r):
        fks = {f["name"] for f in ent["fields"] if f.get("foreign_key")}
        fld = r.get("field") or ""
        return f"{fld}_id" in fks or f"{fld}Id" in fks

    @staticmethod
    def _link(ents, parent, child, via):
        if parent not in [p["entity"] for p in ents[child]["parents"]]:
            ents[child]["parents"].append({"entity": parent, "via": via.get("field"), "evidence": via.get("evidence")})
        if child not in [c["entity"] for c in ents[parent]["children"]]:
            ents[parent]["children"].append({"entity": child, "via": via.get("field"), "evidence": via.get("evidence")})

    def user_entity(self) -> str | None:
        for e in self.entities.values():
            if e["user_like"]:
                return e["name"]
        return None

    # ------------------------------------------------------------------ operations
    def _segment_entity(self, seg: str) -> str | None:
        s = re.sub(r"\.(html|json|xml|csv)$", "", seg).lower().replace("-", "").replace("_", "")
        for e in self.entities.values():
            n = e["name"].lower()
            tbl = (e.get("table") or "").lower().replace("_", "")
            if s in (n, n + "s", n + "es") or singular(s) == n or (tbl and s == tbl):
                return e["name"]
        return None

    def _class_entity(self, handler: str | None) -> str | None:
        cls = self.ix.class_of(handler) if handler else None
        if not cls:
            return None
        toks = camel_tokens(self.ix.symbols[cls]["name"])
        for e in sorted(self.entities.values(), key=lambda e: -len(e["name"])):
            et = camel_tokens(e["name"])
            if toks[:len(et)] == et:
                return e["name"]
        return None

    def _style(self, ep) -> str:
        h = self.ix.symbols.get(ep.get("handler") or "", {})
        cls = self.ix.symbols.get(self.ix.class_of(h["id"]) or "", {}) if h else {}
        cls_anns = {d.get("name") for d in cls.get("decorators") or []}
        m_anns = {d.get("name") for d in h.get("decorators") or []}
        if ep["framework"] == "Spring" and "RestController" not in cls_anns and "ResponseBody" not in m_anns and \
                (h.get("return_type") or "").split("<")[0] in VIEW_RETURN:
            return "view"
        return "json"

    def _operations(self):
        ops = []
        for ep in sorted(self.ix.endpoints, key=lambda e: (e["path"], e["methods"])):
            path = ep["path"]
            if self.prefix and path.startswith(self.prefix):
                path = path[len(self.prefix):]
            segs = [s for s in path.split("/") if s]
            chain = []  # (index, entity)
            for i, s in enumerate(segs):
                if s.startswith(("{", ":")):
                    continue
                e = self._segment_entity(s)
                if e:
                    chain.append((i, e))
            entity = chain[-1][1] if chain else None
            basis = "path-segment"
            if entity is None:
                entity = self._class_entity(ep.get("handler"))
                basis = "handler-class-name" if entity else None
            if entity is None:
                for rm in ([ep.get("response_model")] + ep.get("request_models", [])):
                    sym = (rm or {}).get("symbol")
                    hit = next((e["name"] for e in self.entities.values() if sym in e["representations"] or sym in e["models"]), None)
                    if hit:
                        entity, basis = hit, "request/response model"
                        break
            idx = chain[-1][0] if chain else -1
            tail = segs[idx + 1:] if idx >= 0 else segs[1:] if segs else []
            method = ep["methods"][0] if ep["methods"] else "GET"
            scope, op, action = "collection", None, None
            h = self.ix.symbols.get(ep.get("handler") or "", {})
            identity = any(re.search(r"^(User|CurrentUser|AuthUser|Principal)$", d.get("name") or "")
                           for p in h.get("params") or [] for d in p.get("decorators") or []) or \
                any(re.search(r"CurrentUser|Principal|Authentication", p.get("type") or "") for p in h.get("params") or [])
            if idx >= 0 and not tail and segs[idx].lower() == singular(segs[idx]) and identity and \
                    self.entities.get(entity, {}).get("user_like"):
                scope = "self"
            if tail and tail[0].startswith(("{", ":")):
                scope, tail = "item", tail[1:]
            elif tail and tail[0] in SELF_ALIASES:
                scope, tail = "self", tail[1:]
            if tail:
                word = re.sub(r"\.(html|json)$", "", tail[0])
                if word in ACTION_WORDS:
                    op = ACTION_WORDS[word]
                    if method == "GET":
                        op = {"create": "create-form", "update": "update-form", "search": "search-form"}[op]
                elif not self._segment_entity(word):
                    op, action = "action", word
            if op is None:
                op = {("collection", "GET"): "list", ("collection", "POST"): "create", ("item", "GET"): "read",
                      ("item", "PUT"): "update", ("item", "PATCH"): "update", ("item", "DELETE"): "delete",
                      ("self", "GET"): "read", ("self", "PUT"): "update", ("self", "PATCH"): "update",
                      ("self", "DELETE"): "delete", ("collection", "DELETE"): "delete-all",
                      ("collection", "PUT"): "update", ("collection", "PATCH"): "update"}.get((scope, method), "action")
            if entity is None:
                op, action = "action", action or (segs[0] if segs else "root")
            ops.append({"endpoint": ep["id"], "method": method, "path": ep["path"], "entity": entity,
                        "entity_basis": basis, "parents": [e for _, e in chain[:-1]], "op": op, "action": action,
                        "scope": scope, "style": self._style(ep), "handler": ep.get("handler"),
                        "auth": ep["auth"].get("required"), "evidence": ep["evidence"]})
        self.operations = ops
        self.ops_by_entity = defaultdict(list)
        for o in ops:
            if o["entity"]:
                self.ops_by_entity[o["entity"]].append(o)

    # ------------------------------------------------------------------ services & data access
    def _services(self):
        ix = self.ix
        svc = []
        seen = set()
        for sid, role in sorted(ix.roles.items()):
            if role["role"] in ("service", "repository", "repository-module", "component") and not ix.is_test(sid) \
                    and ix.layer.get(ix.file_of(sid)) != "ui" and not self.src_generated(ix.file_of(sid)):
                seen.add(sid)
                svc.append({"symbol": sid, "role": role["role"], "evidence": role.get("evidence")})
        # module-level data-access functions (e.g. crud.py) are services too
        for f, layer in sorted(ix.layer.items()):
            if layer == "data-access":
                for s in sorted(ix.symbols.values(), key=lambda s: s["id"]):
                    if ix.file_of(s["id"]) == f and s["kind"] == "function" and not s.get("parent") and s["id"] not in seen:
                        svc.append({"symbol": s["id"], "role": "data-access-function",
                                    "evidence": ix.symbol_ev(s["id"], "layer:data-access", "medium", "inferred")})
        for s in svc:
            sym = ix.symbols.get(s["symbol"], {})
            methods = [m["id"] for m in ix.members(s["symbol"]) if m["kind"] in ("method", "function")] \
                if sym.get("kind") in ("class", "interface") else [s["symbol"]]
            s["methods"] = sorted(methods)
            callers = {e["caller"] for m in methods for e in ix.callers.get(m, []) if not ix.is_test(e["caller"])}
            s["non_test_callers"] = len(callers)
            s["entity"] = self._entity_for_symbol(s["symbol"])
            bases = [i for i in ix.inheritance if i["class"] == s["symbol"]]
            s["bases"] = [i["base"] for i in bases]
        self.services = svc

    def _entity_for_symbol(self, sid: str) -> str | None:
        name = self.ix.symbols.get(sid, {}).get("name", "")
        return self._token_entity(name, self.entities, ROLE_WORDS | REPR_WORDS | VERB_WORDS)

    # ------------------------------------------------------------------ workflows
    def _workflows(self):
        wf = []
        for o in self.operations:
            if not o["handler"] or o["op"].endswith("-form"):
                continue
            steps = []
            touched = set()
            for sid, depth, e in self.ix.callee_closure(o["handler"], depth=3):
                if self.ix.language_of(self.ix.file_of(sid)) != self.ix.language_of(self.ix.file_of(o["handler"])):
                    continue
                steps.append({"symbol": sid, "depth": depth, "layer": self.ix.layer.get(self.ix.file_of(sid)),
                              "resolution": e["resolution"], "confidence": e["confidence"],
                              "evidence": {"file": self.ix.file_of(e["caller"]), "lines": [e["lines"][0], e["lines"][-1]],
                                           "method": f"callgraph:{e['resolution']}", "confidence": e["confidence"],
                                           "basis": "inferred"}})
                ent = self.model_to_entity.get(sid) or self.model_to_entity.get(self.ix.class_of(sid) or "")
                if ent:
                    touched.add(ent)
            name = f"{o['op']} {o['entity'] or o['action'] or 'root'}" if o["op"] != "action" else \
                f"{o['action']} ({o['entity'] or 'no entity'})"
            wf.append({"id": f"wf:{o['endpoint']}", "name": name, "entry": o["endpoint"], "method": o["method"],
                       "path": o["path"], "entity": o["entity"], "steps": steps,
                       "entities_touched": sorted(touched | ({o["entity"]} if o["entity"] else set())),
                       "evidence": o["evidence"]})
        self.workflows = wf

    # ------------------------------------------------------------------ rules
    def _rules(self):
        rules, seen = [], set()
        for o in self.operations:
            if not o["handler"]:
                continue
            chain = [o["handler"]] + [s for s, d, _ in self.ix.callee_closure(o["handler"], depth=2)]
            for sid in chain:
                if sid in seen:
                    continue
                seen.add(sid)
                for r in rules_in_symbol(self.src, sid):
                    r["entity"] = o["entity"] if sid == o["handler"] else (self._entity_for_symbol(sid) or o["entity"])
                    rules.append(r)
        for e in self.entities.values():
            for cls in e["models"] + e["representations"]:
                for c in field_constraints(self.src, cls):
                    rules.append({"kind": "field-constraint", "constraint": c["constraint"], "argument": c["argument"],
                                  "field": c["field"], "symbol": cls, "entity": e["name"], "evidence": c["evidence"]})
        for e in self.entities.values():
            for f in e["fields"]:
                if f.get("unique"):
                    rules.append({"kind": "uniqueness", "field": f["name"], "symbol": e["models"][0], "entity": e["name"],
                                  "message": "unique column", "status": None, "condition": None,
                                  "evidence": {"file": e["file"], "lines": f.get("lines"), "method": "orm-field:unique",
                                               "confidence": "high", "basis": "observed"}})
        rules.sort(key=lambda r: (r["evidence"]["file"], r["evidence"]["lines"] or [0], r["kind"]))
        # dedupe identical rule lines reached from several operations
        out, keys = [], set()
        for r in rules:
            k = (r["evidence"]["file"], tuple(r["evidence"]["lines"] or []), r["kind"], r.get("constraint"))
            if k not in keys:
                keys.add(k)
                out.append(r)
        self.rules = out

    # ------------------------------------------------------------------ integrations / notification / events
    def _integrations(self):
        ix = self.ix
        self.integrations = [{"category": i["category"], "packages": [p["package"] for p in i.get("packages", [])],
                              "evidence": [p["evidence"] for p in i.get("packages", [])][:3]}
                             for i in ix.integrations]
        notif = []
        for s in sorted(ix.symbols.values(), key=lambda s: s["id"]):
            if s["kind"] in ("function", "method") and NOTIFY_RX.search(s["name"]) and not ix.is_test(s["id"]) \
                    and ix.layer.get(ix.file_of(s["id"])) not in ("ui", "test") and s["id"] not in ix.ep_by_handler \
                    and not self.src_generated(ix.file_of(s["id"])):
                callers = sorted({e["caller"] for e in ix.callers.get(s["id"], []) if not ix.is_test(e["caller"])})
                test_callers = sorted({e["caller"] for e in ix.callers.get(s["id"], []) if ix.is_test(e["caller"])})
                ext = sorted(ix.ext_by_file.get(ix.file_of(s["id"]), {}))
                notif.append({"symbol": s["id"], "name": s["name"], "callers": callers, "test_callers": test_callers,
                              "external_packages": ext, "evidence": ix.symbol_ev(s["id"], "name-pattern:notification", "medium", "inferred")})
        self.notifications = notif
        events = []
        for f in sorted(ix.files):
            if ix.layer.get(f) in ("test", "ui") or not ix.language_of(f):
                continue
            for ln, text in self.src.grep(f, EVENT_MARKERS):
                events.append({"file": f, "marker": EVENT_MARKERS.search(text).group(1),
                               "evidence": {"file": f, "lines": [ln, ln], "method": "source-pattern:event", "confidence": "medium",
                                            "basis": "observed"}})
        self.events = events
        # test doubles for external services (mock/patch of a symbol or module in tests)
        mocks = []
        rx = re.compile(r"""(?:patch|mock|spyOn|MockBean|jest\.mock)\s*\(\s*["']?([\w./@-]+)""")
        for tf in sorted(ix.test_files):
            for ln, text in self.src.grep(tf, rx):
                for m in rx.finditer(text):
                    mocks.append({"target": m.group(1), "evidence": {"file": tf, "lines": [ln, ln], "method": "test-double",
                                                                     "confidence": "high", "basis": "observed"}})
        self.test_doubles = mocks

    # ------------------------------------------------------------------ test harness
    def _test_harness(self):
        ix = self.ix
        h = {"frameworks": ix.test_frameworks, "api_client": [], "db_fixture": []}
        for f in ix.fixtures:
            if re.search(r"client", f["name"], re.I):
                h["api_client"].append(f["evidence"])
            if re.search(r"\b(db|session|database)\b", f["name"]):
                h["db_fixture"].append(f["evidence"])
        rx = re.compile(r"\bMockMvc\b|\bWebTestClient\b|\bTestRestTemplate\b|supertest|request\(app|\bTestClient\(")
        for tf in sorted(ix.test_files):
            hit = self.src.grep(tf, rx)
            if hit:
                ln, text = hit[0]
                h["api_client"].append({"file": tf, "lines": [ln, ln], "method": "source-pattern:api-test-client",
                                        "confidence": "high", "basis": "observed", "note": text.strip()[:80]})
        h["api_client"] = h["api_client"][:6]
        h["db_fixture"] = h["db_fixture"][:4]
        self.test_harness = h

    # ------------------------------------------------------------------ capabilities
    def _capabilities(self):
        caps = []
        for name, ops in sorted(self.ops_by_entity.items()):
            byop = defaultdict(list)
            for o in ops:
                byop[o["op"] if o["op"] != "action" else f"action:{o['action']}"].append(o["endpoint"])
            caps.append({"entity": name, "operations": {k: sorted(v) for k, v in sorted(byop.items())},
                         "styles": sorted({o["style"] for o in ops})})
        unmapped = [o for o in self.operations if not o["entity"]]
        concepts = Counter()
        for o in self.operations:
            path = o["path"][len(self.prefix):] if self.prefix and o["path"].startswith(self.prefix) else o["path"]
            for s in path.split("/"):
                if s and not s.startswith(("{", ":")) and not self._segment_entity(s) and s not in SELF_ALIASES \
                        and s not in ACTION_WORDS and not re.fullmatch(r"v\d+", s):
                    concepts[re.sub(r"\.(html|json)$", "", s)] += 1
        self.capabilities = caps
        self.unmapped_operations = unmapped
        self.concepts = sorted(concepts)

    # ------------------------------------------------------------------ queries used by patterns
    def list_ops(self, entity: str) -> list[dict]:
        return [o for o in self.ops_by_entity.get(entity, []) if o["op"] == "list"]

    def list_query_caps(self, op: dict) -> dict:
        chain = [op["handler"]] + [s for s, d, _ in self.ix.callee_closure(op["handler"], depth=2)]
        return query_capabilities(self.src, chain)

    def handler_file(self, entity: str) -> str | None:
        files = Counter(self.ix.file_of(o["handler"]) for o in self.ops_by_entity.get(entity, []) if o["handler"])
        return files.most_common(1)[0][0] if files else None

    def data_access_chain(self, handler: str) -> list[str]:
        """Non-test callees of a handler that live in service/data-access layers or roles, same language."""
        ix = self.ix
        lang = ix.language_of(ix.file_of(handler))
        out = []
        for sid, depth, e in ix.callee_closure(handler, depth=3):
            f = ix.file_of(sid)
            if ix.language_of(f) != lang:
                continue
            cls = ix.class_of(sid)
            role = (ix.roles.get(cls or "") or ix.roles.get(sid) or {}).get("role")
            if ix.layer.get(f) in ("service", "data-access") or role in ("service", "repository", "repository-module"):
                out.append(sid)
        return out

    def to_json(self) -> dict:
        return {
            "api_prefix": self.prefix,
            "entities": list(self.entities.values()),
            "base_types": self.base_types,
            "business_concepts": sorted(set(self.entities) | set(self.concepts)),
            "operations": self.operations,
            "capabilities": self.capabilities,
            "unmapped_operations": [o["endpoint"] for o in self.unmapped_operations],
            "workflows": self.workflows,
            "services": self.services,
            "business_rules": self.rules,
            "integrations": self.integrations,
            "notifications": self.notifications,
            "event_markers": self.events,
            "test_doubles": self.test_doubles,
            "test_harness": self.test_harness,
        }
