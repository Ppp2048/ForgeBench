"""Feature-pattern catalog.

Each pattern is a deterministic rule: it fires only when its preconditions are observed in the
repository (an entity, an operation, a missing capability, an analog elsewhere) and binds the
candidate to concrete components. Prose is filled from templates with names taken from the code;
no text is invented beyond the pattern's own definition.
"""

from __future__ import annotations

import re
from collections import Counter

from .domain import Domain
from .intel import camel_tokens, plural, singular
from .source import endpoint_test_usage, query_capabilities

CATEGORIES = ("api", "business-logic", "data-model", "workflow", "integration", "cross-module")
TEXT_TYPES = re.compile(r"^(str|String|string|text|Text|CharField|varchar|EmailStr)\b|\bstr\b", re.I)
DATE_TYPES = re.compile(r"date|time|Instant|LocalDate", re.I)
SENSITIVE = re.compile(r"password|hash|secret|token|salt", re.I)
NAME_PREF = ["title", "name", "lastname", "username", "slug", "city", "email", "description", "body", "telephone"]
UNIQUE_PREF = ["title", "name", "slug", "username", "email", "telephone", "phone", "code"]


def snake(name: str) -> str:
    return "_".join(camel_tokens(name))


def camel(*words: str) -> str:
    toks = [t for w in words for t in camel_tokens(w)]
    return toks[0] + "".join(t.capitalize() for t in toks[1:]) if toks else ""


class Ctx:
    def __init__(self, d: Domain, xp: dict):
        self.d, self.ix, self.src, self.xp = d, d.ix, d.src, xp
        self.schema = xp["schema_change"]
        self.ep = {e["id"]: e for e in self.ix.endpoints}
        self.colon = any(":" in o["path"] for o in d.operations)
        self.ep_tests = endpoint_test_usage(self.src, self.ix.endpoints, d.prefix)
        self.auth_present = any(o["auth"] for o in d.operations)
        self.points = {p["id"]: p for p in xp["points"]}
        self.skipped: list[dict] = []   # pattern preconditions that matched an existing capability

    # ---------------------------------------------------------------- naming / paths
    def lang(self, entity: str) -> str:
        return self.ix.language_of(self.d.entities[entity]["file"]) or "python"

    def fn_name(self, entity: str, *words: str) -> str:
        if self.lang(entity) == "python":
            return "_".join(snake(w) for w in words)
        return camel(*words)

    def param(self, name: str) -> str:
        return f":{name}" if self.colon else "{" + name + "}"

    def base_path(self, entity: str) -> str | None:
        """Path of the entity's collection as the repository spells it (prefix included)."""
        cands = []
        for o in self.d.ops_by_entity.get(entity, []):
            segs = o["path"].split("/")
            idx = max((i for i, s in enumerate(segs) if s and not s.startswith(("{", ":")) and
                       self.d._segment_entity(s) == entity), default=None)
            if idx is not None:
                cands.append("/".join(segs[:idx + 1]))
        return Counter(cands).most_common(1)[0][0] if cands else None

    def item_param(self, entity: str) -> str:
        for o in self.d.ops_by_entity.get(entity, []):
            if o["scope"] == "item":
                base = self.base_path(entity) or ""
                rest = o["path"][len(base):].split("/")
                if len(rest) > 1 and rest[1].startswith(("{", ":")):
                    return rest[1]
        return self.param(camel(entity, "id") if self.lang(entity) != "python" else snake(entity) + "_id")

    def item_path(self, entity: str) -> str | None:
        b = self.base_path(entity)
        return f"{b}/{self.item_param(entity)}" if b else None

    # ---------------------------------------------------------------- components
    def router(self, entity: str) -> dict | None:
        best, n = None, -1
        for p in self.xp["points"]:
            if p["kind"] == "api-router" and entity in p.get("entities", []):
                k = sum(1 for eid in p["endpoints"] for o in self.d.ops_by_entity.get(entity, []) if o["endpoint"] == eid)
                if k > n:
                    best, n = p, k
        return best

    def comp_symbol(self, sid: str, action: str, reason: str, confidence="high") -> dict:
        return {"action": action, "kind": "symbol", "target": sid, "file": self.ix.file_of(sid),
                "layer": self.ix.layer.get(self.ix.file_of(sid)), "reason": reason,
                "evidence": self.ix.symbol_ev(sid, "component", confidence, "observed" if confidence == "high" else "inferred")}

    def comp_new_handler(self, entity: str, name: str, reason: str) -> dict | None:
        r = self.router(entity)
        if not r:
            return None
        owner = r["target"] if self.ix.symbols.get(r["target"], {}).get("kind") == "class" else None
        target = f"new:{r['file']}#{(self.ix.symbols[owner]['qualname'] + '.') if owner else ''}{name}"
        return {"action": "create", "kind": "new-symbol", "target": target, "file": r["file"], "container": r["target"],
                "layer": self.ix.layer.get(r["file"]), "reason": reason, "evidence": r["evidence"][0]}

    def comp_new_member(self, container: str, name: str, reason: str) -> dict:
        file = self.ix.file_of(container)
        q = self.ix.symbols.get(container, {}).get("qualname")
        target = f"new:{file}#{q + '.' if q and self.ix.symbols[container]['kind'] in ('class', 'interface') else ''}{name}"
        return {"action": "create", "kind": "new-symbol", "target": target, "file": file, "container": container,
                "layer": self.ix.layer.get(file), "reason": reason, "evidence": self.ix.symbol_ev(container, "container")}

    def data_access(self, entity: str, _seen=None) -> list[str]:
        """Services/repositories/data-access functions for an entity (falls back to its aggregate parent)."""
        _seen = _seen or set()
        _seen.add(entity)
        out = []
        for p in self.xp["points"]:
            if p["kind"] in ("service", "repository") and entity in p.get("entities", []) and p["target"] not in out:
                out.append(p["target"])
        for o in self.d.ops_by_entity.get(entity, []):
            if o["handler"]:
                for sid in self.d.data_access_chain(o["handler"]):
                    cls = self.ix.class_of(sid) or sid
                    if cls not in out and self.d._entity_for_symbol(cls) in (entity, None):
                        out.append(cls)
        if not out:
            for p in self.d.entities[entity]["parents"]:
                if p["entity"] not in _seen:
                    out = self.data_access(p["entity"], _seen)
                    if out:
                        break
        return out

    def handlers(self, entity: str, ops=("list", "read", "create", "update", "delete")) -> list[str]:
        return sorted({o["handler"] for o in self.d.ops_by_entity.get(entity, []) if o["handler"] and o["op"] in ops})

    def tests_for(self, entity: str) -> dict:
        """Existing tests related to an entity, ranked: static reach (1/test), request path in a test (2/line),
        entity name in the test file name (3)."""
        ix = self.ix
        score, ids, evs = Counter(), set(), []
        syms = set(self.handlers(entity, ops=tuple({o["op"] for o in self.d.ops_by_entity.get(entity, [])})))
        for c in self.data_access(entity):
            syms.add(c)
            syms |= {m["id"] for m in ix.members(c)}
        for s_ in sorted(syms):
            for t, conf, res in ix.tested_by.get(s_, []):
                if t not in ids:
                    ids.add(t)
                    score[ix.file_of(t)] += 1
        for o in self.d.ops_by_entity.get(entity, []):
            for ev in self.ep_tests.get(o["endpoint"], []):
                evs.append(ev)
                score[ev["file"]] += 2
        et = camel_tokens(entity)[-1]
        for tf in ix.test_files:
            if any(singular(t) == et for t in camel_tokens(tf.rsplit("/", 1)[-1].split(".")[0])):
                score[tf] += 3
        files = [f for f, _ in sorted(score.items(), key=lambda kv: (-kv[1], kv[0]))]
        return {"files": files, "scores": dict(score), "tests": sorted(ids), "request_evidence": evs[:6]}

    def test_component(self, entity: str, reason: str) -> dict:
        t = self.tests_for(entity)
        if t["files"]:
            f = t["files"][0]
            return {"action": "modify", "kind": "file", "target": f, "file": f, "layer": "test", "reason": reason,
                    "evidence": {"file": f, "lines": None, "method": "related-test-file", "confidence": "medium",
                                 "basis": "inferred", "note": f"relatedness score {t['scores'][f]}"}}
        return self.new_test_file(entity, reason)

    def new_test_file(self, entity: str, reason: str) -> dict:
        """Where a new test file would go, following the repository's observed convention."""
        ix, lang = self.ix, self.lang(entity)
        same = sorted(tf for tf in ix.test_files if ix.language_of(tf) == lang)
        r = self.router(entity)
        anchor = r["file"] if r else self.d.entities[entity]["file"]
        stem = anchor.rsplit("/", 1)[-1].rsplit(".", 1)
        colocated = [tf for tf in same if any(not ix.is_test(f) and f.rsplit("/", 1)[0] == tf.rsplit("/", 1)[0]
                                              for f in ix.files if ix.language_of(f) == lang)]
        if lang in ("typescript", "javascript") and (colocated or not same):
            suffix = ".spec." if any(".spec." in tf for tf in same) or not same else ".test."
            path, how = f"{anchor.rsplit('/', 1)[0]}/{stem[0]}{suffix}{stem[1]}", "colocated-test-convention"
        elif lang == "java" and "/src/main/" in "/" + anchor:
            path, how = anchor.replace("src/main/", "src/test/").rsplit(".", 1)[0] + "Tests.java", "maven-test-mirror"
        else:
            d = same[0].rsplit("/", 1)[0] if same else "tests"
            name = {"python": f"test_{snake(plural(entity))}.py"}.get(lang, f"{entity}Tests.java")
            path, how = f"{d}/{name}", "test-directory-convention"
        return {"action": "create", "kind": "new-file", "target": f"new:{path}", "file": path, "layer": "test",
                "reason": reason, "evidence": {"file": (colocated or same or [None])[0], "lines": None, "method": how,
                                               "confidence": "low", "basis": "inferred"}}

    # ---------------------------------------------------------------- where an operation reads/writes data
    def site(self, entity: str, ops: tuple[str, ...]) -> str | None:
        """First data-access symbol reached from a handler of `ops`; the handler itself if it queries inline."""
        hs = [o["handler"] for o in self.d.ops_by_entity.get(entity, []) if o["op"] in ops and o["handler"]]
        for h in hs:
            chain = self.d.data_access_chain(h)
            if chain:
                return chain[0]
        if hs:
            return hs[0]
        da = self.data_access(entity)
        return da[0] if da else None

    def spring_data(self, sid: str, entity: str | None = None) -> bool:
        """`sid` (or its class) is a Spring Data repository; with `entity`, one that manages that entity."""
        cls = self.ix.class_of(sid) or sid
        return any(p.get("spring_data") and p["target"] == cls and (entity is None or entity in p.get("entities", []))
                   for p in self.xp["points"])

    def repo_entity(self, sid: str) -> str | None:
        cls = self.ix.class_of(sid) or sid
        return next((p["entities"][0] for p in self.xp["points"] if p["target"] == cls and p.get("entities")), None)

    def site_component(self, entity: str, ops: tuple[str, ...], reason: str, inherited_ok: bool = False,
                       new_method: str | None = None) -> dict | None:
        """Data-access component for a feature. With `new_method`, the feature adds a method next to the site
        (a new query) instead of editing whichever method happens to be there."""
        sid = self.site(entity, ops)
        if not sid:
            return None
        if inherited_ok:
            da = self.data_access(entity)
            for r in da:
                if self.spring_data(r, entity):
                    return self.comp_symbol(self.ix.class_of(r) or r, "reuse",
                                            "Spring Data repository: the needed CRUD method is inherited, no new method", "medium")
            for r in da:
                owner = self.repo_entity(r)
                if self.spring_data(r) and owner and owner != entity:
                    return self.comp_symbol(self.ix.class_of(r) or r, "reuse",
                                            f"{entity} has no repository of its own: load the {owner} aggregate, change its "
                                            f"{plural(entity).lower()} collection, and persist with the repository's inherited save",
                                            "medium")
        if sid in self.ix.ep_by_handler:
            return self.comp_symbol(sid, "reuse", f"existing handler whose data access this follows ({reason})", "medium")
        if inherited_ok and self.spring_data(sid, entity):
            return self.comp_symbol(self.ix.class_of(sid) or sid, "reuse",
                                    "Spring Data repository: the needed CRUD method is inherited, no new method", "medium")
        if new_method:
            cont = self.ix.class_of(sid) or sid
            return self.comp_new_member(cont, self.fn_name(entity, *new_method.split()), reason)
        return self.comp_symbol(sid, "modify", reason, "medium")

    def read_repr(self, entity: str) -> str | None:
        for o in self.d.ops_by_entity.get(entity, []):
            if o["op"] == "read":
                rm = (self.ep[o["endpoint"]].get("response_model") or {}).get("symbol")
                if rm and rm in self.ix.symbols:
                    return rm
        e = self.d.entities[entity]
        for r in e["representations"]:
            if re.search(r"(Public|RO|Response|Dto|Read|Out|Detail)$", self.ix.symbols[r]["name"]) and \
                    not re.search(r"^(Create|Update)|s(Public|RO)$", self.ix.symbols[r]["name"]):
                return r
        return e["models"][0]

    def text_fields(self, entity: str) -> list[dict]:
        out = []
        for f in self.d.entities[entity]["fields"]:
            t = f.get("type") or f.get("column_type") or ""
            if TEXT_TYPES.search(t) and not SENSITIVE.search(f["name"]) and not f.get("primary_key") \
                    and not f.get("foreign_key") and not f["name"].endswith(("_id", "Id")):
                out.append(f)
        return out

    def pick(self, fields: list[dict], prefs: list[str]) -> dict | None:
        rank = {p: i for i, p in enumerate(prefs)}
        fs = sorted(fields, key=lambda f: (rank.get(f["name"].lower().replace("_", ""), rank.get(f["name"].lower(), 99)), f["name"]))
        return fs[0] if fs and (fs[0]["name"].lower().replace("_", "") in rank or fs[0]["name"].lower() in rank) else (fs[0] if fs else None)

    def rules(self, entity: str, kinds: tuple[str, ...], ops: tuple[str, ...] | None = None) -> list[dict]:
        """Rules of `kinds` for an entity; with `ops`, only rules found in those operations' handlers or data access."""
        rs = [r for r in self.d.rules if r.get("entity") == entity and r["kind"] in kinds]
        if ops is None:
            return rs
        syms = set()
        for o in self.d.ops_by_entity.get(entity, []):
            if o["op"] in ops and o["handler"]:
                syms.add(o["handler"])
                syms |= {s for s, _, _ in self.ix.callee_closure(o["handler"], depth=2)}
        return [r for r in rs if r["symbol"] in syms]

    def infra(self, name: str, available: bool, detail: str, evidence: list) -> dict:
        return {"name": name, "available": bool(available), "detail": detail, "evidence": evidence[:4]}

    def api_test_infra(self) -> dict:
        h = self.d.test_harness
        return self.infra("api-test-harness", bool(h["api_client"]),
                          "HTTP-level test client available" if h["api_client"] else "no HTTP test client fixture or MockMvc/supertest usage found",
                          h["api_client"])

    def schema_infra(self) -> dict:
        s = self.schema
        return self.infra("schema-change-mechanism", s["mechanism"] is not None, s.get("note") or f"{s['mechanism']} at {s['location']}",
                          s["evidence"])

    def schema_component(self, entity: str, reason: str) -> list[dict]:
        s = self.schema
        e = self.d.entities[entity]
        if s["mechanism"] in ("alembic", "django", "flyway", "liquibase", "prisma", "timestamped"):
            loc = s["location"]
            return [{"action": "create", "kind": "new-file", "target": f"new:{loc}/<revision>_{reason}.py" if s["mechanism"] == "alembic"
                     else f"new:{loc}/<next>_{reason}", "file": loc, "layer": "migration",
                     "reason": f"schema migration for table '{e.get('table')}' (after {s.get('latest')})" if s.get("latest") else "schema migration",
                     "evidence": s["evidence"][-1] if s["evidence"] else None}]
        if s["mechanism"] == "ddl-scripts":
            out = []
            for f in s["files"]:
                hit = self.src.grep(f, re.compile(r"CREATE\s+TABLE\s+(IF\s+NOT\s+EXISTS\s+)?`?" + re.escape(e.get("table") or "") + r"\b", re.I))
                out.append({"action": "modify", "kind": "file", "target": f, "file": f, "layer": "migration",
                            "reason": f"add column to table '{e.get('table')}' in this dialect's schema script",
                            "evidence": {"file": f, "lines": [hit[0][0], hit[0][0]] if hit else None, "method": "ddl-script",
                                         "confidence": "high" if hit else "medium", "basis": "observed"}})
            return out
        return []

    def rendered_in_views(self, collection: str) -> list[dict]:
        """Server-side templates that already iterate/render `<x>.<collection>` (e.g. owner.pets in a Thymeleaf page)."""
        cache = self.__dict__.setdefault("_views", {})
        if collection not in cache:
            rx = re.compile(r"\.\s*" + re.escape(collection) + r"\b")
            hits = []
            for f in sorted(self.ix.files):
                if re.search(r"\.(html|jinja2?|j2|hbs|ejs|jsp|ftl|mustache|njk)$", f) and not self.ix.is_test(f) \
                        and re.search(r"(^|/)(templates|views|pages)/", f):
                    for ln, _ in self.src.grep(f, rx)[:1]:
                        hits.append({"file": f, "lines": [ln, ln], "method": "view-template-renders", "confidence": "medium",
                                     "basis": "observed", "note": f"renders .{collection}"})
            cache[collection] = hits
        return cache[collection]

    def analog(self, description: str, evidence: list) -> dict:
        return {"description": description, "evidence": [e for e in evidence if e][:4]}


def an(word: str) -> str:
    vowel = word[:1].lower() in "aeiou" and not re.match(r"(?i)u(s|ni|ti|ri)", word)
    return ("an " if vowel else "a ") + word


def cand(**kw) -> dict:
    base = {"pattern": None, "family": None, "category": None, "entity": None, "name": None, "user_problem": None,
            "behavior": {}, "acceptance_criteria": [], "components": [], "reused": [], "new_capabilities": [],
            "references": [], "dependencies": {"internal": [], "external_packages": [], "infrastructure": []},
            "risks": [], "analogs": [], "clarity": {"base": 0.8, "open_choices": []}, "schema_change": False,
            "external_service": None, "precondition": None, "scope_class": "endpoint", "read_only_entity": False}
    base.update({k: v for k, v in kw.items() if v is not None})
    base["components"] = [c for c in base["components"] if c]
    return base


def ac(i, given, when, then, check="http"):
    return {"id": f"AC{i}", "given": given, "when": when, "then": then, "check": check}


# =====================================================================================================
# patterns

CRUD = ("list", "read", "create", "update", "delete")
FORMS = {"create-form": "create", "update-form": "update", "search-form": "list"}


def p_crud_gap(cx: Ctx) -> list[dict]:
    out = []
    for name, e in cx.d.entities.items():
        ops = cx.d.ops_by_entity.get(name, [])
        have = {FORMS.get(o["op"], o["op"]) for o in ops}
        have |= {"read" for o in ops if o["op"] == "read"}
        present = [c for c in CRUD if c in have]
        if len(present) < 2:
            continue
        read_only = not ({"create", "update", "delete"} & have)
        style = "view" if all(o["style"] == "view" for o in ops if o["op"] in CRUD) else "json"
        auth = [o for o in ops if o["auth"]]
        for missing in [c for c in ("read", "update", "delete") if c not in have]:
            base, item = cx.base_path(name), cx.item_path(name)
            if not base:
                continue
            if missing == "read" and style == "view":
                shown = cx.rendered_in_views(snake(plural(name)).replace("_", ""))
                if shown:
                    cx.skipped.append({"pattern": "crud-gap", "entity": name, "reason":
                                       f"{plural(name)} are already displayed inside a parent page (server-side view)",
                                       "evidence": shown[:1]})
                    continue
            if style == "view":
                verb, path = ("GET", item) if missing == "read" else ("POST", f"{item}/{'edit' if missing == 'update' else 'delete'}")
            else:
                verb = {"read": "GET", "update": "PUT", "delete": "DELETE"}[missing]
                path = item
            fn = cx.fn_name(name, {"read": "show", "update": "update", "delete": "delete"}[missing], name)
            da = cx.data_access(name)
            comps = [cx.comp_new_handler(name, fn, f"{missing} handler for {name}"),
                     cx.site_component(name, ("read", "list") if missing == "read" else ("update", "create"),
                                       "load the entity" if missing == "read" else "persist the change", inherited_ok=True,
                                       new_method=f"{ {'read': 'find', 'update': 'update', 'delete': 'delete'}[missing]} {name}")]
            comps.append(cx.test_component(name, f"tests for the new {missing} operation"))
            sib = [o for o in ops if o["op"] in CRUD]
            rules = cx.rules(name, ("existence", "authorization"),
                             ("read", "list") if missing == "read" else ("update", "delete", "create"))
            acs = [ac(1, f"an existing {name}", f"{verb} {path}",
                      {"read": f"the {name} is returned" + (" (rendered view)" if style == "view" else " with its fields"),
                       "update": f"the change is persisted and visible on the next read",
                       "delete": f"the {name} is removed and a subsequent read reports it as not found"}[missing]),
                   ac(2, f"a non-existent {name} id", f"{verb} {path}", "a not-found response (404) is returned and nothing changes")]
            if auth:
                acs.append(ac(3, "a caller without the permissions required by sibling operations", f"{verb} {path}",
                              "the request is rejected exactly like the existing operations on this entity (401/403)"))
            risks = []
            if missing == "delete" and e["children"]:
                risks.append({"risk": f"{name} has dependent {', '.join(c['entity'] for c in e['children'])}; deletion must cascade or be refused",
                              "severity": "medium", "evidence": [c["evidence"] for c in e["children"] if c.get("evidence")][:2]})
            if not cx.data_access(name) or cx.data_access(name) != [s for s in da if cx.d._entity_for_symbol(s) == name]:
                if e["parents"] and da and cx.d._entity_for_symbol(da[0]) != name:
                    risks.append({"risk": f"{name} has no own repository/service; it is managed through its parent aggregate "
                                          f"({cx.d._entity_for_symbol(da[0])})", "severity": "medium",
                                  "evidence": [cx.ix.symbol_ev(da[0], "aggregate-data-access", "medium", "inferred")]})
            out.append(cand(
                pattern="crud-gap", family=f"crud:{missing}", category="api", entity=name,
                name=f"{missing.capitalize()} {name} via {'a page' if style == 'view' else 'the API'}",
                user_problem=f"Users can {', '.join(present)} {plural(name)} but cannot {missing} one; the capability is "
                             f"missing from an otherwise managed entity.",
                behavior={"summary": f"Add a {missing} operation for {name} at {verb} {path}, following the conventions of the "
                                     f"existing {name} operations.",
                          "interface": {"method": verb, "path": path, "style": style},
                          "rules": [f"reuse existing rule: {r.get('message') or r['kind']} ({r['evidence']['file']}:{r['evidence']['lines'][0]})"
                                    for r in rules[:3]]},
                acceptance_criteria=acs, components=comps,
                reused=[{"name": f"existing {o['op']} operation {o['method']} {o['path']}", "ref": o["handler"], "evidence": o["evidence"]}
                        for o in sib[:3]] + [{"name": f"rule: {r.get('message') or r['kind']}", "ref": r["symbol"], "evidence": r["evidence"]}
                                             for r in rules[:2]],
                new_capabilities=[f"{missing} handler for {name}", f"tests for {missing} {name}"],
                references=[o["evidence"] for o in sib[:4]] + [e["evidence"]],
                dependencies={"internal": da[:2], "external_packages": [],
                              "infrastructure": [cx.api_test_infra()] + ([cx.infra("authentication", True, "existing auth on sibling operations",
                                                                                   [ev for a_ in auth for ev in cx.ep[a_["endpoint"]]["auth"].get("evidence", [])][:2])]
                                                                         if auth else [])},
                risks=risks, read_only_entity=read_only,
                analogs=[cx.analog(f"{name} already supports {', '.join(present)}", [o["evidence"] for o in sib[:2]])],
                clarity={"base": 0.9, "open_choices": []}, precondition={"present_operations": present, "missing": missing}))
    return out


def _list_ops(cx: Ctx, json_first=True):
    for name in cx.d.entities:
        lst = cx.d.list_ops(name)
        if not lst:
            continue
        lst = sorted(lst, key=lambda o: (o["style"] != "json" if json_first else 0, len(o["path"])))
        yield name, lst


def _caps(cx: Ctx, op: dict) -> dict:
    return cx.d.list_query_caps(op)


def _analog_caps(cx: Ctx, kind: str, exclude_ep: str) -> list[dict]:
    evs = []
    for name in cx.d.entities:
        for o in cx.d.list_ops(name):
            if o["endpoint"] == exclude_ep:
                continue
            c = _caps(cx, o)
            if c[kind]:
                evs.append(c[kind][0])
    return evs


def p_list_query(cx: Ctx) -> list[dict]:
    out = []
    for name, lst in _list_ops(cx):
        op = lst[0]
        caps = _caps(cx, op)
        h = op["handler"]
        da = [s for s in cx.d.data_access_chain(h)][:2] if h else []
        params = {p.get("name") for p in cx.ix.symbols.get(h, {}).get("params") or []}
        page_params = {p for p in params if p and re.fullmatch(r"skip|limit|offset|page|size|per_page|pageable", p, re.I)}
        lang = cx.lang(name)
        # ---- pagination
        if not caps["pagination"] and not page_params:
            alt = [o for o in lst[1:] if _caps(cx, o)["pagination"]]
            analog = [_caps(cx, o)["pagination"][0] for o in alt] or _analog_caps(cx, "pagination", op["endpoint"])
            pnames = ("page", "size") if lang == "java" else ("limit", "offset") if lang != "python" else ("skip", "limit")
            out.append(cand(
                pattern="list-pagination", family="list-query", category="api", entity=name,
                name=f"Paginate the {name} list ({op['method']} {op['path']})",
                user_problem=f"{op['method']} {op['path']} returns every {name} in one response; clients cannot page through "
                             f"large result sets.",
                behavior={"summary": f"Accept optional `{pnames[0]}` and `{pnames[1]}` parameters on {op['path']} and return one page "
                                     f"plus the total count; omitting them keeps today's response contract.",
                          "interface": {"method": "GET", "path": op["path"], "query": list(pnames)},
                          "rules": ["page size has an upper bound (reject or clamp larger values)", "negative values are rejected (400)"]},
                acceptance_criteria=[ac(1, f"more {plural(name)} than one page", f"GET {op['path']}?{pnames[0]}=…&{pnames[1]}=…",
                                        "exactly one page of results is returned, in a stable order"),
                                     ac(2, "no paging parameters", f"GET {op['path']}", "the response is backward compatible with today's"),
                                     ac(3, "an invalid (negative) paging value", f"GET {op['path']}", "a client error (400) is returned")],
                components=[cx.comp_symbol(h, "modify", "accept and validate paging parameters")] +
                           [cx.comp_symbol(s, "modify", "apply offset/limit in the query", "medium") for s in da[:1]] +
                           [cx.test_component(name, "pagination tests")],
                reused=[{"name": "existing list operation", "ref": h, "evidence": op["evidence"]}],
                new_capabilities=["paged query", "total count in response"],
                references=[op["evidence"]] + analog[:2],
                dependencies={"internal": da[:2], "external_packages": [], "infrastructure": [cx.api_test_infra()]},
                analogs=[cx.analog("pagination already implemented on another list operation", analog)] if analog else [],
                clarity={"base": 0.9, "open_choices": []}, precondition={"pagination_markers": 0, "paging_params": []}))
        # ---- filtering
        tf = [f for f in cx.text_fields(name) if f["name"] not in caps["query_keys"] and
              not any(re.search(r"\b" + re.escape(f["name"]) + r"\b", ev.get("note", ""), re.I) for ev in caps["filtering"])]
        fld = cx.pick(tf, NAME_PREF)
        if fld:
            analog = caps["filtering"][:1] + _analog_caps(cx, "filtering", op["endpoint"])
            qp = fld["name"] if lang != "java" else camel(fld["name"])
            out.append(cand(
                pattern="list-filter", family="list-query", category="api", entity=name,
                name=f"Filter {plural(name)} by {fld['name']}",
                user_problem=f"Finding a specific {name} requires scanning the whole list; {op['path']} cannot be narrowed by "
                             f"{fld['name']}.",
                behavior={"summary": f"Add an optional `{qp}` query parameter to {op['method']} {op['path']} that returns only "
                                     f"{plural(name)} whose {fld['name']} contains the given text (case-insensitive). Existing "
                                     f"scoping, paging and ordering rules still apply.",
                          "interface": {"method": "GET", "path": op["path"], "query": [qp]},
                          "rules": ["empty or absent parameter = no filter", "match is case-insensitive substring"]},
                acceptance_criteria=[ac(1, f"{plural(name)} with and without the text in {fld['name']}", f"GET {op['path']}?{qp}=<text>",
                                        "only matching rows are returned"),
                                     ac(2, "no matches", f"GET {op['path']}?{qp}=<absent>", "an empty result (not an error) is returned"),
                                     ac(3, "the parameter is omitted", f"GET {op['path']}", "the result equals today's response")],
                components=[cx.comp_symbol(h, "modify", "accept the filter parameter")] +
                           [cx.comp_symbol(s, "modify", "apply the filter in the query", "medium") for s in da[:1]] +
                           [cx.test_component(name, "filter tests")],
                reused=[{"name": "existing list operation", "ref": h, "evidence": op["evidence"]},
                        {"name": f"field {name}.{fld['name']}", "ref": cx.d.entities[name]["models"][0],
                         "evidence": {"file": cx.d.entities[name]["file"], "lines": fld.get("lines"), "method": "orm-field",
                                      "confidence": "high", "basis": "observed"}}],
                new_capabilities=[f"{fld['name']} filter on list query"],
                references=[op["evidence"]] + analog[:2],
                dependencies={"internal": da[:2], "external_packages": [], "infrastructure": [cx.api_test_infra()]},
                analogs=[cx.analog("an existing list operation already filters", analog)] if analog else [],
                clarity={"base": 0.85, "open_choices": [] if len(tf) == 1 or fld["name"].lower() in NAME_PREF else ["which field to filter on"]},
                precondition={"field": fld["name"], "existing_query_keys": sorted(caps["query_keys"])}))
        else:
            cx.skipped.append({"pattern": "list-filter", "entity": name, "reason": "no unfiltered text field on the list operation",
                               "evidence": caps["filtering"][:1]})
        # ---- sorting
        sortable = [f for f in cx.d.entities[name]["fields"] if (DATE_TYPES.search(f.get("type") or f.get("column_type") or "")
                                                                 or f in cx.text_fields(name)) and not f.get("primary_key")]
        if (caps["pagination"] or page_params) and len(sortable) >= 2 and "sort" not in caps["query_keys"] and \
                not any(p and re.search(r"sort|order", p, re.I) for p in params):
            names_ = [f["name"] for f in sortable][:4]
            out.append(cand(
                pattern="list-sort", family="list-query", category="api", entity=name,
                name=f"Client-selectable sorting for {plural(name)}",
                user_problem=f"{op['path']} returns {plural(name)} in a fixed order" + (" (observed: " + caps["ordering"][0]["note"] + ")" if caps["ordering"] else "")
                             + "; clients cannot sort by other fields.",
                behavior={"summary": f"Add `sort` (one of {', '.join(names_)}) and `order` (asc|desc) parameters to {op['path']}; "
                                     f"the default keeps today's order and sorting is applied before paging.",
                          "interface": {"method": "GET", "path": op["path"], "query": ["sort", "order"]},
                          "rules": ["only whitelisted fields are accepted (400 otherwise)", "sorting is applied before offset/limit"]},
                acceptance_criteria=[ac(1, f"several {plural(name)}", f"GET {op['path']}?sort={names_[0]}&order=asc", f"results are ordered by {names_[0]} ascending"),
                                     ac(2, "an unknown sort field", f"GET {op['path']}?sort=unknown", "a client error (400) is returned"),
                                     ac(3, "no sort parameters", f"GET {op['path']}", "today's default order is preserved")],
                components=[cx.comp_symbol(h, "modify", "accept sort parameters")] +
                           [cx.comp_symbol(s, "modify", "apply ordering in the query", "medium") for s in da[:1]] +
                           [cx.test_component(name, "sorting tests")],
                reused=[{"name": "existing paged list", "ref": h, "evidence": op["evidence"]}],
                new_capabilities=["whitelisted dynamic ordering"],
                references=[op["evidence"]] + caps["ordering"][:1] + caps["pagination"][:1],
                dependencies={"internal": da[:2], "external_packages": [], "infrastructure": [cx.api_test_infra()]},
                analogs=[cx.analog("the list already orders and pages in the query", caps["ordering"][:1] + caps["pagination"][:1])]
                if caps["ordering"] else [],
                clarity={"base": 0.8, "open_choices": []}, precondition={"sortable_fields": names_}))
    return out


def p_csv_export(cx: Ctx) -> list[dict]:
    out = []
    for name, lst in _list_ops(cx):
        op = lst[0]
        if op["style"] != "json":
            continue
        rep = cx.read_repr(name)
        fields = [f["name"] for f in cx.d.entities[name]["fields"] if not SENSITIVE.search(f["name"])
                  and not (f.get("type") or "").endswith(("[]", ">")) and f["name"] not in [r["field"] for r in cx.d.entities[name]["relationships"]]]
        if len(fields) < 3:
            continue
        sens = [f["name"] for f in cx.d.entities[name]["fields"] if SENSITIVE.search(f["name"])]
        path = op["path"].rstrip("/") + "/export"
        h = op["handler"]
        out.append(cand(
            pattern="csv-export", family="export", category="api", entity=name,
            name=f"Export {plural(name)} as CSV",
            user_problem=f"Users who need {plural(name)} in a spreadsheet have to copy them out of the JSON API by hand.",
            behavior={"summary": f"Add GET {path} returning text/csv with a header row and one row per {name} the caller may "
                                 f"see through {op['path']} (same scoping and authorization).",
                      "interface": {"method": "GET", "path": path, "produces": "text/csv"},
                      "columns": fields[:8], "rules": ["same visibility rules as the list endpoint",
                                                        "sensitive fields are never exported" + (f" ({', '.join(sens)})" if sens else ""),
                                                        "values containing commas/quotes are quoted per RFC 4180"]},
            acceptance_criteria=[ac(1, f"two visible {plural(name)}", f"GET {path}", "status 200, content-type text/csv, a header row and two data rows"),
                                 ac(2, f"{plural(name)} the caller cannot see in the list", f"GET {path}", "those rows are absent"),
                                 ac(3, "a value containing a comma", f"GET {path}", "the value is quoted and the CSV parses back to the original")],
            components=[cx.comp_new_handler(name, cx.fn_name(name, "export", plural(name)), "CSV export handler"),
                        cx.comp_symbol(h, "reuse", "same query/scoping as the list operation")] +
                       ([cx.comp_symbol(rep, "reuse", "column set follows the public representation", "medium")] if rep else []) +
                       [cx.test_component(name, "CSV export tests")],
            reused=[{"name": "list query and scoping", "ref": h, "evidence": op["evidence"]}],
            new_capabilities=["CSV serialisation of a list", "export route"],
            references=[op["evidence"]],
            dependencies={"internal": [h], "external_packages": [], "infrastructure": [cx.api_test_infra()]},
            risks=[{"risk": "the export must not bypass the list endpoint's row-level scoping", "severity": "medium",
                    "evidence": [a for a in cx.ep[op["endpoint"]]["auth"].get("evidence", [])][:2]}] if op["auth"] else [],
            clarity={"base": 0.75, "open_choices": []}, precondition={"columns": fields[:8]}))
    return out


def p_child_collection(cx: Ctx) -> list[dict]:
    out = []
    for name, e in cx.d.entities.items():
        for ch in e["children"]:
            child = ch["entity"]
            cops = cx.d.ops_by_entity.get(child, [])
            nested_list = [o for o in cops if o["op"] == "list" and name in o["parents"]]
            if nested_list:
                continue
            lists = cx.d.list_ops(child)
            covered = [o for o in lists if any(k in _caps(cx, o)["query_keys"] for k in
                                               (snake(name), name.lower(), "author", "owner", camel(name, "id")))]
            if covered:
                cx.skipped.append({"pattern": "child-collection", "entity": child, "reason":
                                   f"{plural(child)} are already filterable by their {name} through a query key", "evidence":
                                   [list(_caps(cx, covered[0])["query_keys"].values())[0]]})
                continue
            if not cx.d.ops_by_entity.get(name) or not cx.item_path(name):
                continue
            style = "view" if all(o["style"] == "view" for o in cx.d.ops_by_entity[name]) else "json"
            shown = cx.rendered_in_views(snake(plural(child)).replace("_", "")) if style == "view" else []
            if shown:
                cx.skipped.append({"pattern": "child-collection", "entity": child, "reason":
                                   f"{plural(child)} are already rendered on the {name} page (server-side view)", "evidence": shown[:1]})
                continue
            path = f"{cx.item_path(name)}/{snake(plural(child)).replace('_', '-')}"
            da = cx.data_access(child)
            rules = cx.rules(name, ("existence", "authorization"), ("read",))
            out.append(cand(
                pattern="child-collection", family="relation-navigation", category="cross-module", entity=child,
                name=f"List {an(name)}'s {plural(child)}",
                user_problem=f"There is no way to see the {plural(child)} that belong to a given {name}" +
                             (f"; {lists[0]['path']} only lists them without that scope." if lists else "."),
                behavior={"summary": f"Add GET {path} returning the {plural(child)} linked to the {name} through "
                                     f"`{ch['via']}`, with the same visibility rules as reading the {name}.",
                          "interface": {"method": "GET", "path": path, "style": style},
                          "rules": [f"unknown {name} → not found", f"caller must be allowed to read the {name}"]},
                acceptance_criteria=[ac(1, f"a {name} with two {plural(child)} and another {name} with one", f"GET {path}",
                                        f"exactly the first {name}'s two {plural(child)} are returned"),
                                     ac(2, f"an unknown {name}", f"GET {path}", "not found (404)"),
                                     ac(3, f"a {name} without {plural(child)}", f"GET {path}", "an empty collection")],
                components=[cx.comp_new_handler(name, cx.fn_name(name, "list", name, plural(child)), "nested collection handler") or
                            cx.comp_new_handler(child, cx.fn_name(child, "list", name, plural(child)), "nested collection handler")] +
                           [cx.site_component(child, ("list", "read"), f"query {plural(child)} by {name}", new_method=f"find {plural(child)} by {name}")] +
                           [cx.test_component(name, "nested collection tests")],
                reused=[{"name": f"relationship {name}.{ch['via'] or ''} → {child}", "ref": e["models"][0], "evidence": ch["evidence"]}] +
                       [{"name": f"rule: {r.get('message') or r['kind']}", "ref": r["symbol"], "evidence": r["evidence"]} for r in rules[:2]],
                new_capabilities=[f"{child} query scoped by {name}", "nested route"],
                references=[ch["evidence"]] + [o["evidence"] for o in cx.d.ops_by_entity[name][:2]],
                dependencies={"internal": da[:2], "external_packages": [], "infrastructure": [cx.api_test_infra()]},
                analogs=[cx.analog("an existing nested route", [o["evidence"] for o in cx.d.operations if o["parents"]][:2])]
                if any(o["parents"] for o in cx.d.operations) else [],
                clarity={"base": 0.85, "open_choices": []}, precondition={"relationship": ch["via"]}))
    return out


def p_parent_aggregate(cx: Ctx) -> list[dict]:
    out = []
    for name, e in cx.d.entities.items():
        reads = sorted([o for o in cx.d.ops_by_entity.get(name, []) if o["op"] == "read"], key=lambda o: o["scope"] != "item")
        if not reads or not e["children"]:
            continue
        ch = e["children"][0]
        child = ch["entity"]
        rep = cx.read_repr(name)
        fname = f"{snake(plural(child))}_count" if cx.lang(name) == "python" else camel(plural(child), "count")
        existing_counts = [f for f in e["fields"] + [f for c in cx.d.entities.values() for f in c["fields"]]
                           if re.search(r"count", f["name"], re.I)]
        out.append(cand(
            pattern="parent-aggregate", family="aggregate", category="cross-module", entity=name,
            name=f"Show the number of {plural(child)} on each {name}",
            user_problem=f"Clients must fetch and count {plural(child)} themselves to know how many a {name} has.",
            behavior={"summary": f"Add a read-only `{fname}` to the {name} representation returned by {reads[0]['method']} "
                                 f"{reads[0]['path']}, computed from the {name}→{child} relationship.",
                      "interface": {"field": fname, "on": cx.ix.symbols.get(rep, {}).get("name") if rep else name},
                      "rules": ["value equals the number of related rows visible to the caller", "not writable by clients"]},
            acceptance_criteria=[ac(1, f"a {name} with three {plural(child)}", f"GET {reads[0]['path']}", f"`{fname}` is 3"),
                                 ac(2, f"a {name} with none", f"GET {reads[0]['path']}", f"`{fname}` is 0"),
                                 ac(3, f"a {child} is added", f"GET {reads[0]['path']} again", f"`{fname}` increases by one")],
            components=[cx.comp_symbol(rep, "modify", "add the computed field", "medium") if rep else None,
                        cx.comp_symbol(reads[0]["handler"], "modify", "populate the count")] +
                       [cx.site_component(child, ("list", "read"), f"count {plural(child)} per {name}", new_method=f"count {plural(child)} by {name}")] +
                       [cx.test_component(name, "aggregate tests")],
            reused=[{"name": f"relationship {name} → {child}", "ref": e["models"][0], "evidence": ch["evidence"]}],
            new_capabilities=["aggregate count query", "computed response field"],
            references=[ch["evidence"], reads[0]["evidence"]],
            dependencies={"internal": cx.data_access(name)[:2], "external_packages": [], "infrastructure": [cx.api_test_infra()]},
            risks=[{"risk": "N+1 queries if the count is computed per row in list responses", "severity": "low", "evidence": []}],
            analogs=[cx.analog("a stored or computed count field already exists", [{"file": cx.d.entities[next(n for n, c in cx.d.entities.items() if f in c['fields'])]['file'],
                                                                                   "lines": f.get("lines"), "method": "orm-field", "confidence": "high", "basis": "observed"}
                                                                                  for f in existing_counts[:1]])] if existing_counts else [],
            clarity={"base": 0.85, "open_choices": [] if len(e["children"]) == 1 else ["which child relationship to count"]},
            precondition={"child": child}))
    return out


def p_timestamps(cx: Ctx) -> list[dict]:
    out = []
    def ts(e, kind):
        return [f for f in e["fields"] if re.search(kind, f["name"], re.I) and
                (DATE_TYPES.search(f.get("type") or f.get("column_type") or "") or re.search(r"_at$|At$|Date$|^created$|^updated$", f["name"]))]
    for name, e in cx.d.entities.items():
        created, updated = ts(e, r"creat"), ts(e, r"updat|modif")
        has_update = any(o["op"] == "update" for o in cx.d.ops_by_entity.get(name, []))
        if updated or not cx.d.ops_by_entity.get(name):
            continue
        want = "updated" if created else "created"
        if want == "updated" and not has_update:
            continue
        if want == "created" and not any(o["op"] == "create" for o in cx.d.ops_by_entity[name]):
            continue
        analog_fields = [(n2, f) for n2, e2 in cx.d.entities.items() for f in ts(e2, r"updat|modif" if want == "updated" else r"creat")]
        analog_created = created[:1]
        fname = {"python": f"{want}_at"}.get(cx.lang(name), f"{want}At" if not analog_fields else analog_fields[0][1]["name"])
        if cx.lang(name) != "python" and analog_fields:
            fname = analog_fields[0][1]["name"]
        rep = cx.read_repr(name)
        upd = [o for o in cx.d.ops_by_entity[name] if o["op"] == ("update" if want == "updated" else "create")]
        comps = [cx.comp_symbol(e["models"][0], "modify", f"add `{fname}` column")]
        if rep and rep != e["models"][0]:
            comps.append(cx.comp_symbol(rep, "modify", f"expose `{fname}` read-only", "medium"))
        comps += [cx.comp_symbol(o["handler"], "modify", f"set `{fname}` on {o['op']}") for o in upd[:1]]
        comps += cx.schema_component(name, f"add_{want}_to_{snake(name)}")
        comps.append(cx.test_component(name, "timestamp tests"))
        ev_an = [{"file": cx.d.entities[n2]["file"], "lines": f.get("lines"), "method": "orm-field", "confidence": "high", "basis": "observed"}
                 for n2, f in analog_fields[:1]] + [{"file": e["file"], "lines": f.get("lines"), "method": "orm-field",
                                                     "confidence": "high", "basis": "observed"} for f in analog_created]
        out.append(cand(
            pattern="timestamps", family="audit-fields", category="data-model", entity=name,
            name=f"Record when each {name} was {'last modified' if want == 'updated' else 'created'}",
            user_problem=f"{name} records do not show when they were {'last changed' if want == 'updated' else 'created'}; "
                         f"users and support cannot tell stale data from fresh.",
            behavior={"summary": f"Add a server-managed `{fname}` timestamp to {name}, set automatically on "
                                 f"{'every update' if want == 'updated' else 'creation'}, persisted via the repository's schema "
                                 f"mechanism ({cx.schema['mechanism'] or 'none found'}) and returned read-only.",
                      "interface": {"field": fname, "type": "timestamp (UTC)"},
                      "rules": ["clients cannot set the value", "existing rows get a defined value (NULL or backfill) in the schema change"]},
            acceptance_criteria=[ac(1, f"an existing {name}", f"it is {'updated' if want == 'updated' else 'created'} through the API",
                                    f"`{fname}` is set to the time of the operation (UTC)"),
                                 ac(2, f"a client sends `{fname}` in the body", "the write is processed", "the client value is ignored"),
                                 ac(3, "the schema change is applied to an existing database", "the application starts",
                                    "existing rows remain readable", "db")],
            components=comps,
            reused=[{"name": "existing timestamp convention", "ref": None, "evidence": ev} for ev in ev_an[:2]],
            new_capabilities=[f"{fname} column", "automatic timestamping"],
            references=[e["evidence"]] + ev_an[:2],
            dependencies={"internal": [e["models"][0]], "external_packages": [], "infrastructure": [cx.schema_infra(), cx.api_test_infra()]},
            risks=[{"risk": cx.schema.get("note") or "schema change on an existing table", "severity": "medium" if cx.schema["mechanism"] else "high",
                    "evidence": cx.schema["evidence"][:2]}],
            schema_change=True, analogs=[cx.analog("the same timestamp convention exists on this or another entity", ev_an)] if ev_an else [],
            clarity={"base": 0.85, "open_choices": []}, precondition={"missing": want}))
    return out


def p_transfer(cx: Ctx) -> list[dict]:
    out = []
    for name, e in cx.d.entities.items():
        ops = cx.d.ops_by_entity.get(name, [])
        if not any(o["op"] == "update" for o in ops):
            continue
        for p in e["parents"]:
            parent = p["entity"]
            pe = cx.d.entities[parent]
            if not (pe["user_like"] or re.search(r"owner|author|user|account|customer", (p.get("via") or "") + parent, re.I)):
                continue
            item = cx.item_path(name)
            if not item:
                continue
            path = f"{item}/transfer"
            pid = f"new_{snake(parent)}_id" if cx.lang(name) == "python" else camel("new", parent, "id")
            auth = any(o["auth"] for o in ops)
            da = cx.data_access(name)
            rules = cx.rules(name, ("authorization", "existence"), ("update", "delete"))
            out.append(cand(
                pattern="ownership-transfer", family="ownership", category="workflow", entity=name,
                name=f"Transfer {an(name)} to another {parent}",
                user_problem=f"A {name} is permanently tied to the {parent} that created it (`{p['via']}`); re-assigning it today "
                             f"requires deleting and re-creating it.",
                behavior={"summary": f"Add POST {path} with body {{{pid}}} that re-assigns the {name} to another existing {parent}" +
                                     (", allowed only for its current owner or an administrator" if auth else "") + ".",
                          "interface": {"method": "POST", "path": path, "body": [pid]},
                          "rules": [f"target {parent} must exist (404 otherwise)", f"transfer to the current {parent} is rejected (400)"] +
                                   (["only the current owner or an administrator may transfer (403 otherwise)"] if auth else [])},
                acceptance_criteria=[ac(1, f"a {name} owned by A and another {parent} B", f"POST {path} {{{pid}: B}}",
                                        f"the {name} now belongs to B and appears in B's {plural(name)}"),
                                     ac(2, f"an unknown target {parent}", f"POST {path}", "not found (404) and no change"),
                                     ac(3, f"the target is already the owner", f"POST {path}", "client error (400)")] +
                                    ([ac(4, "a caller who is neither the owner nor an administrator", f"POST {path}", "forbidden (403)")] if auth else []),
                components=[cx.comp_new_handler(name, cx.fn_name(name, "transfer", name), "transfer handler")] +
                           [cx.site_component(name, ("update",), "persist the new owner", inherited_ok=True, new_method=f"transfer {name}")] +
                           [cx.test_component(name, "transfer tests")],
                reused=[{"name": f"relationship {name}.{p['via']} → {parent}", "ref": e["models"][0], "evidence": p["evidence"]}] +
                       [{"name": f"rule: {r.get('message') or r['kind']}", "ref": r["symbol"], "evidence": r["evidence"]} for r in rules[:2]],
                new_capabilities=["ownership re-assignment operation"],
                references=[p["evidence"]] + [o["evidence"] for o in ops if o["op"] == "update"][:1],
                dependencies={"internal": da[:2], "external_packages": [],
                              "infrastructure": [cx.api_test_infra()] + ([cx.infra("authentication", True, "auth on existing operations", [])] if auth else [])},
                risks=[{"risk": f"cached or denormalised ownership (e.g. counts on {parent}) must stay consistent", "severity": "low", "evidence": []}],
                analogs=[cx.analog("existing ownership/permission checks to reuse", [r["evidence"] for r in rules[:2]])] if rules else [],
                clarity={"base": 0.8, "open_choices": []}, precondition={"parent": parent, "via": p["via"]}))
    return out


def p_uniqueness(cx: Ctx) -> list[dict]:
    out = []
    uniq_rules = [r for r in cx.d.rules if r["kind"] == "uniqueness"]
    if not uniq_rules:
        return out
    for name, e in cx.d.entities.items():
        covered = {(r.get("field") or "").lower() for r in uniq_rules if r.get("entity") == name}
        covered |= {f["name"].lower() for f in e["fields"] if f.get("unique")}
        if any(r.get("entity") == name and not r.get("field") for r in uniq_rules):
            covered |= {"email", "username", "name"} & {f["name"].lower() for f in e["fields"]}
        cands_f = [f for f in cx.text_fields(name) if f["name"].lower() in UNIQUE_PREF and f["name"].lower() not in covered]
        if not cands_f or not any(o["op"] in ("create", "update") for o in cx.d.ops_by_entity.get(name, [])):
            continue
        fld = cx.pick(cands_f, UNIQUE_PREF)
        scope = e["parents"][0] if e["parents"] else None
        writes = [o for o in cx.d.ops_by_entity[name] if o["op"] in ("create", "update")]
        analog = uniq_rules[0]
        status = analog.get("status") or (409 if cx.lang(name) != "java" else None)
        scope_txt = f" within the same {scope['entity']}" if scope else ""
        out.append(cand(
            pattern="uniqueness-rule", family="uniqueness", category="business-logic", entity=name,
            name=f"Prevent duplicate {name} {fld['name']}{scope_txt}",
            user_problem=f"Two {plural(name)}{scope_txt} can share the same {fld['name']}, which makes them indistinguishable "
                         f"to users; the repository already enforces this kind of rule elsewhere.",
            behavior={"summary": f"Reject creating or updating a {name} whose {fld['name']} (case-insensitive) already exists"
                                 f"{scope_txt}, with the same error style as the existing rule "
                                 f"'{analog.get('message') or analog['kind']}'.",
                      "rules": [f"comparison is case-insensitive and trims whitespace",
                                f"updating a {name} without changing {fld['name']} is allowed",
                                f"error status/message follow the existing uniqueness rule ({analog['evidence']['file']}:{analog['evidence']['lines'][0]})"]},
            acceptance_criteria=[ac(1, f"a {name} with {fld['name']} 'X'{scope_txt}", f"another {name} is created with {fld['name']} 'x'",
                                    "the write is rejected" + (f" ({status})" if status else " with a field error")),
                                 ac(2, f"a {name} with {fld['name']} 'X'", f"it is updated without changing {fld['name']}", "the update succeeds")] +
                                ([ac(3, f"a {name} with {fld['name']} 'X' under a different {scope['entity']}", f"one is created with 'X'", "it succeeds")]
                                 if scope else []),
            components=[cx.comp_symbol(o["handler"], "modify", f"check {fld['name']} uniqueness before {o['op']}") for o in writes[:2]] +
                       [cx.site_component(name, ("list", "read"), f"lookup by {fld['name']}", inherited_ok=False, new_method=f"find {name} by {fld['name']}")] +
                       [cx.test_component(name, "uniqueness tests")],
            reused=[{"name": f"existing uniqueness rule: {analog.get('message') or analog['kind']}", "ref": analog["symbol"], "evidence": analog["evidence"]}],
            new_capabilities=[f"{fld['name']} lookup", "duplicate check"],
            references=[analog["evidence"], {"file": e["file"], "lines": fld.get("lines"), "method": "orm-field", "confidence": "high", "basis": "observed"}],
            dependencies={"internal": cx.data_access(name)[:2], "external_packages": [], "infrastructure": [cx.api_test_infra()]},
            risks=[{"risk": f"existing data may already contain duplicate {fld['name']} values; a DB constraint would need a data clean-up",
                    "severity": "medium", "evidence": []},
                   {"risk": "check-then-insert is racy without a database constraint", "severity": "low", "evidence": []}],
            analogs=[cx.analog("an equivalent uniqueness rule exists", [r["evidence"] for r in uniq_rules[:2]])],
            clarity={"base": 0.8, "open_choices": []}, precondition={"field": fld["name"], "scope": scope["entity"] if scope else None}))
    return out


def p_notification(cx: Ctx) -> list[dict]:
    out = []
    for name, e in cx.d.entities.items():
        if not e["user_like"] or not any(f["name"].lower() == "email" for f in e["fields"]):
            continue
        targets = [o for o in cx.d.ops_by_entity.get(name, []) if o["op"] in ("update", "delete") and o["handler"]]
        admin = sorted([o for o in targets if o["scope"] == "item"] or targets, key=lambda o: o["op"] != "update")
        if not admin:
            continue
        o = admin[0]
        notif = cx.d.notifications
        sender = next((n for n in notif if re.match(r"^send", n["name"])), None)
        generator = next((n for n in notif if re.match(r"^(generate|render|build|compose)", n["name"]) and "template" not in n["name"]), None)
        mock = [m for m in cx.d.test_doubles if sender and m["target"].split(".")[-1] == sender["name"]]
        ev_available = ([sender["evidence"]] if sender else []) + ([generator["evidence"]] if generator else [])
        what = "changed" if o["op"] == "update" else "deleted"
        verb = "changes" if o["op"] == "update" else "deletes"
        out.append(cand(
            pattern="event-notification", family="notification", category="integration", entity=name,
            name=f"Email the {name} when an administrator {verb} their account",
            user_problem=f"When their account is {what} through {o['method']} {o['path']}, the affected {name} is not told; "
                         f"unexpected changes go unnoticed.",
            behavior={"summary": f"After a successful {o['method']} {o['path']}, send an email to the affected {name}'s address "
                                 f"describing the change, using the existing email pipeline" +
                                 (f" ({generator['name']} → {sender['name']})" if sender and generator else "") + ".",
                      "rules": ["no email when the operation fails", "email failures do not fail the request (logged)",
                                "no email when email delivery is disabled by configuration"]},
            acceptance_criteria=[ac(1, f"an existing {name} and email delivery enabled", f"{o['method']} {o['path']} succeeds",
                                    "exactly one email is sent to that address (asserted via the email sender test double)", "unit"),
                                 ac(2, "the operation fails (e.g. unknown id)", f"{o['method']} {o['path']}", "no email is sent", "unit"),
                                 ac(3, "the email sender raises", f"{o['method']} {o['path']}", "the API response is still successful", "unit")],
            components=[cx.comp_symbol(o["handler"], "modify", "trigger the notification after success")] +
                       ([cx.comp_new_member(cx.ix.file_of(generator["symbol"]) and generator["symbol"] and
                                            (cx.ix.class_of(generator["symbol"]) or generator["symbol"]),
                                            cx.fn_name(name, "generate", "account", what, "email"), "email content generator")]
                        if generator and cx.ix.class_of(generator["symbol"]) else
                        [{"action": "create", "kind": "new-symbol", "target": f"new:{cx.ix.file_of(generator['symbol'])}#generate_account_{what}_email",
                          "file": cx.ix.file_of(generator["symbol"]), "layer": cx.ix.layer.get(cx.ix.file_of(generator["symbol"])),
                          "reason": "email content generator next to the existing ones", "evidence": generator["evidence"]}] if generator else []) +
                       ([cx.comp_symbol(sender["symbol"], "reuse", "existing email sender")] if sender else []) +
                       [cx.test_component(name, "notification tests")],
            reused=[{"name": f"email {n['name']}", "ref": n["symbol"], "evidence": n["evidence"]} for n in notif[:3]],
            new_capabilities=["account-change email template", "notification trigger"],
            references=[o["evidence"]] + ev_available,
            dependencies={"internal": [n["symbol"] for n in notif[:2]], "external_packages": sorted({p for n in notif for p in n["external_packages"]})[:3],
                          "infrastructure": [cx.infra("email-delivery", bool(sender), "existing email sender function" if sender else
                                                      "no email/notification sending capability in the repository", ev_available),
                                             cx.api_test_infra()]},
            external_service={"name": "email (SMTP)", "accessible_in_tests": bool(mock),
                              "evidence": [m["evidence"] for m in mock[:2]]} if sender else
                             {"name": "email delivery", "accessible_in_tests": False, "evidence": []},
            analogs=[cx.analog("existing transactional emails are generated and sent", ev_available)] if ev_available else [],
            risks=[{"risk": "emails must not leak sensitive data (e.g. passwords)", "severity": "low", "evidence": []}],
            clarity={"base": 0.7, "open_choices": ["exact email wording"]}, precondition={"trigger": o["endpoint"]}))
    return out


def p_archive(cx: Ctx) -> list[dict]:
    out = []
    for name, e in cx.d.entities.items():
        ops = cx.d.ops_by_entity.get(name, [])
        dels = [o for o in ops if o["op"] == "delete" and o["scope"] == "item"]
        lists = [o for o in ops if o["op"] == "list"]
        if not dels or not lists or any(re.search(r"archiv|deleted|active", f["name"], re.I) for f in e["fields"]):
            continue
        item = cx.item_path(name)
        fname = "archived" if cx.lang(name) != "python" else "is_archived"
        da = cx.data_access(name)
        out.append(cand(
            pattern="soft-archive", family="archive", category="workflow", entity=name,
            name=f"Archive and restore {plural(name)}",
            user_problem=f"Removing a {name} today is permanent ({dels[0]['method']} {dels[0]['path']}); users cannot hide a "
                         f"{name} temporarily and bring it back.",
            behavior={"summary": f"Add an `{fname}` flag to {name}, POST {item}/archive and POST {item}/restore operations, and "
                                 f"exclude archived {plural(name)} from {lists[0]['path']} unless `include_archived=true`.",
                      "interface": {"endpoints": [f"POST {item}/archive", f"POST {item}/restore"], "list_query": ["include_archived"]},
                      "rules": ["archive/restore use the same permissions as delete", "archiving twice is idempotent",
                                "the existing hard delete keeps working"]},
            acceptance_criteria=[ac(1, f"an active {name}", f"POST {item}/archive", f"it disappears from {lists[0]['path']}"),
                                 ac(2, f"an archived {name}", f"GET {lists[0]['path']}?include_archived=true", "it is listed"),
                                 ac(3, f"an archived {name}", f"POST {item}/restore", "it is listed again by default"),
                                 ac(4, "a caller not allowed to delete it", f"POST {item}/archive", "rejected like delete (401/403)")],
            components=[cx.comp_symbol(e["models"][0], "modify", f"add `{fname}` column"),
                        cx.comp_new_handler(name, cx.fn_name(name, "archive", name), "archive handler"),
                        cx.comp_new_handler(name, cx.fn_name(name, "restore", name), "restore handler"),
                        cx.comp_symbol(lists[0]["handler"], "modify", "exclude archived by default")] +
                       [cx.site_component(name, ("list",), "archived filter in queries")] +
                       cx.schema_component(name, f"add_archived_to_{snake(name)}") + [cx.test_component(name, "archive tests")],
            reused=[{"name": "delete permissions", "ref": dels[0]["handler"], "evidence": dels[0]["evidence"]},
                    {"name": "list query", "ref": lists[0]["handler"], "evidence": lists[0]["evidence"]}],
            new_capabilities=["archived state", "archive/restore operations", "list visibility rule"],
            references=[dels[0]["evidence"], lists[0]["evidence"], e["evidence"]],
            dependencies={"internal": da[:2], "external_packages": [], "infrastructure": [cx.schema_infra(), cx.api_test_infra()]},
            risks=[{"risk": "every query that lists or reads the entity must decide whether archived rows are visible", "severity": "medium",
                    "evidence": [o["evidence"] for o in ops if o["op"] in ("list", "read")][:3]},
                   {"risk": cx.schema.get("note") or "schema change on an existing table", "severity": "medium", "evidence": cx.schema["evidence"][:1]}],
            schema_change=True, clarity={"base": 0.75, "open_choices": []}, precondition={"delete": dels[0]["endpoint"]}))
    return out


PATTERNS = [p_crud_gap, p_list_query, p_csv_export, p_child_collection, p_parent_aggregate, p_timestamps,
            p_transfer, p_uniqueness, p_notification, p_archive]


def generate(cx: Ctx) -> list[dict]:
    out = []
    for p in PATTERNS:
        out.extend(p(cx))
    return out
