"""Deterministic architecture facts: layers, subsystems, entry points, component roles,
external integrations and infrastructure boundaries.

Every claim names the rule that produced it. Layer and role assignments are *inferred*
(basis "inferred") unless they come from an explicit framework annotation.
"""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from pathlib import PurePosixPath

from .deps import module_key
from .evidence import HIGH, INFERRED, LOW, MEDIUM, OBSERVED, ev
from .index import RepoIndex

LAYER_PATH_RULES: list[tuple[str, str]] = [
    ("migration", r"(^|/)(migrations?|alembic|db/migration|versions)(/|$)"),
    ("api", r"(^|/)(controllers?|routes?|routers?|api|apis|endpoints?|views?|handlers?|resources|rest|graphql|resolvers|web)(/|$)"),
    ("data-access", r"(^|/)(repositor(y|ies)|daos?|dal|crud|persistence|stores?|queries|db|database)(/|$)|(^|/)crud\.py$"),
    ("data-model", r"(^|/)(models?|entities|entity|schemas?|dtos?|domain/model)(/|$)|(^|/)(models|schemas|entities)\.py$"),
    ("service", r"(^|/)(services?|use_?cases?|domain|logic|core|interactors|managers?|application)(/|$)"),
    ("ui", r"(^|/)(components?|ui|hooks|screens|layouts|pages|views|styles|theme|templates)(/|$)|\.(tsx|jsx)$"),
    ("config", r"(^|/)(config|configs|settings|conf|configuration)(/|$)|(^|/)(settings|config|conf)\.(py|ts|js)$"),
    ("infrastructure", r"(^|/)(infra|infrastructure|adapters?|clients?|integrations?|gateways?|messaging|queues?|cache|storage|email|notifications?)(/|$)"),
    ("utility", r"(^|/)(utils?|helpers?|common|shared|lib|libs|tools|support)(/|$)|(^|/)(utils?|helpers?)\.(py|ts|js)$"),
]
LAYER_NAME_RULES = [("api", r"(Controller|Resource|Router|Handler|Endpoint)$"), ("service", r"Service(Impl)?$"),
                    ("data-access", r"(Repository|Dao|DAO|Store|Crud)$"), ("data-model", r"(Entity|Model|Dto|DTO)$"),
                    ("config", r"(Config|Configuration|Settings)$")]
_LAYER_PATH_RE = [(l, re.compile(r, re.I)) for l, r in LAYER_PATH_RULES]
ROLE_ANNOTATIONS = {"RestController": "controller", "Controller": "controller", "Service": "service",
                    "Repository": "repository", "Component": "component", "Configuration": "config",
                    "Entity": "entity", "Injectable": "service", "Module": "module",
                    "SpringBootApplication": "application", "ControllerAdvice": "controller-advice",
                    "RestControllerAdvice": "controller-advice", "Resolver": "controller"}
REPO_BASES = re.compile(r"^(JpaRepository|CrudRepository|PagingAndSortingRepository|Repository|ListCrudRepository|"
                        r"MongoRepository|ReactiveCrudRepository|JpaSpecificationExecutor)\b")
INTEGRATIONS = {
    "database": r"^(psycopg2?|psycopg2-binary|pymysql|mysqlclient|mysql|asyncpg|aiosqlite|sqlite3|pymongo|motor|"
                r"redis|aioredis|elasticsearch|cassandra|pg|mysql2|mongodb|ioredis|sqlite3|"
                r"org\.postgresql|com\.mysql|com\.h2database|org\.hsqldb|org\.mariadb|redis\.clients|org\.mongodb)",
    "orm/query": r"^(sqlalchemy|sqlmodel|django|peewee|tortoise|typeorm|@prisma|prisma|sequelize|mongoose|knex|drizzle-orm|"
                 r"org\.hibernate|jakarta\.persistence|javax\.persistence|org\.springframework\.data)",
    "messaging": r"^(kafka|confluent_kafka|aiokafka|pika|aio_pika|kombu|celery|dramatiq|rq|nats|kafkajs|amqplib|bullmq|bull|"
                 r"org\.apache\.kafka|org\.springframework\.amqp|org\.springframework\.kafka)",
    "cloud": r"^(boto3|botocore|aiobotocore|google|azure|@aws-sdk|aws-sdk|@google-cloud|@azure|software\.amazon|com\.google\.cloud|com\.azure)",
    "payments": r"^(stripe|braintree|paypalrestsdk|@stripe|com\.stripe)",
    "email/sms": r"^(sendgrid|emails|smtplib|mailgun|twilio|nodemailer|@sendgrid|resend|jakarta\.mail|javax\.mail)",
    "auth/crypto": r"^(jwt|pyjwt|jose|passlib|bcrypt|argon2|oauthlib|authlib|passport|jsonwebtoken|bcryptjs|@auth|next-auth|"
                   r"org\.springframework\.security|io\.jsonwebtoken)",
    "http-client": r"^(requests|httpx|aiohttp|urllib3|axios|got|node-fetch|ky|undici|superagent|okhttp3|org\.apache\.http|feign)",
    "observability": r"^(sentry_sdk|@sentry|opentelemetry|@opentelemetry|prometheus_client|prom-client|structlog|loguru|"
                     r"datadog|ddtrace|newrelic|io\.micrometer|io\.opentelemetry)",
    "ai/ml-service": r"^(openai|anthropic|@anthropic-ai|langchain|@langchain|cohere|transformers|huggingface_hub)",
    "template/frontend": r"^(jinja2|react|vue|@angular|svelte|next|thymeleaf|org\.thymeleaf)",
}
_INTEG_RE = [(k, re.compile(v, re.I)) for k, v in INTEGRATIONS.items()]


def analyse_architecture(ix: RepoIndex, deps: dict, apis: dict, db: dict, tests: dict) -> dict:
    endpoint_files = {e["file"] for e in apis["endpoints"]}
    model_files = {m["file"] for m in db["models"]}
    test_files = {t["path"] for t in tests["test_files"]} | {p for p in ix.facts if ix.is_test_file(p)}
    migration_files = {i["file"] for g in db["migrations"] for i in g["items"]}

    # ------------------------------------------------------------- layers
    file_layers = []
    for path, ff in sorted(ix.facts.items()):
        layer, rule, conf, basis = None, None, MEDIUM, INFERRED
        if path in test_files:
            layer, rule, conf = "test", "test-file-rule", HIGH
        elif path in migration_files:
            layer, rule, conf = "migration", "migration-discovery", HIGH
        elif path in endpoint_files:
            layer, rule, conf = "api", "declares-endpoints", HIGH
        elif path in model_files:
            layer, rule, conf = "data-model", "declares-orm-models", HIGH
        if layer is None:
            anns = Counter(ROLE_ANNOTATIONS.get(d["name"]) for s in ff["symbols"] if s["parent"] is None
                           for d in s.get("decorators", []) if d["name"] in ROLE_ANNOTATIONS)
            if anns:
                role = anns.most_common(1)[0][0]
                layer = {"controller": "api", "service": "service", "repository": "data-access", "entity": "data-model",
                         "config": "config", "application": "entrypoint", "component": "service", "module": "config",
                         "controller-advice": "api"}.get(role)
                rule, conf, basis = f"annotation-role:{role}", HIGH, OBSERVED
        if layer is None:
            for l, rx in _LAYER_PATH_RE:
                if l == "ui" and ff["language"] not in ("javascript", "typescript", "tsx"):
                    continue
                if rx.search(path):
                    layer, rule = l, f"path-rule:{l}"
                    break
        if layer is None:
            for s in ff["symbols"]:
                if s["parent"] is None and s["kind"] in ("class", "interface"):
                    for l, r in LAYER_NAME_RULES:
                        if re.search(r, s["name"]):
                            layer, rule = l, f"type-name-rule:{r}"
                            break
                if layer:
                    break
        file_layers.append({"file": path, "layer": layer or "unclassified", "rule": rule, "confidence": conf if layer else LOW,
                            "basis": basis})
    layer_of = {r["file"]: r["layer"] for r in file_layers}
    layer_counts = Counter(layer_of.values())
    matrix = Counter()
    for e in deps["file_graph"]["edges"]:
        matrix[(layer_of.get(e["from"]), layer_of.get(e["to"]))] += 1
    suspicious = []
    lower = {"data-access", "data-model", "migration"}
    for (a, b), n in sorted(matrix.items()):
        if (a in lower and b in ("api", "ui", "service")) or (a == "service" and b == "api"):
            ex = next(e for e in deps["file_graph"]["edges"] if layer_of.get(e["from"]) == a and layer_of.get(e["to"]) == b)
            suspicious.append({"from_layer": a, "to_layer": b, "edges": n, "example": {"from": ex["from"], "to": ex["to"], "lines": ex["lines"][:3]},
                               "confidence": LOW, "basis": INFERRED,
                               "note": "dependency points from a lower layer to a higher one under the path/name layer rules"})

    # ------------------------------------------------------------- subsystems
    subsystems = _subsystems(ix, deps, layer_of, apis, db, test_files)

    # ------------------------------------------------------------- entry points
    entries = []
    for path, ff in sorted(ix.facts.items()):
        x = ff["extras"]
        if x.get("main_guard_line"):
            entries.append({"kind": "python-main-guard", "file": path, "evidence": ev(path, (x["main_guard_line"],) * 2, "if __name__ == '__main__'", HIGH, OBSERVED)})
        if PurePosixPath(path).name == "__main__.py":
            entries.append({"kind": "python-package-main", "file": path, "evidence": ev(path, None, "file-name", HIGH, OBSERVED)})
        if PurePosixPath(path).name == "manage.py":
            entries.append({"kind": "django-manage", "file": path, "evidence": ev(path, None, "file-name", MEDIUM, INFERRED)})
        for m in x.get("main_methods", []):
            entries.append({"kind": "java-main", "file": path, "symbol": m["symbol"], "evidence": ev(path, (m["line"], m["line"]), "public static void main", HIGH, OBSERVED)})
        for s in ff["symbols"]:
            if s["parent"] is None and s["kind"] == "variable" and (s.get("value") or {}).get("callee", "").rsplit(".", 1)[-1] in ("FastAPI", "Flask", "Starlette", "Quart", "Sanic", "get_wsgi_application", "get_asgi_application"):
                entries.append({"kind": "web-app-object", "file": path, "symbol": s["id"],
                                "evidence": ev(path, s["lines"], "assignment:" + s["value"]["callee"], HIGH, OBSERVED)})
            if s["kind"] == "class" and any(d["name"] == "SpringBootApplication" for d in s.get("decorators", [])):
                entries.append({"kind": "spring-boot-application", "file": path, "symbol": s["id"],
                                "evidence": ev(path, s["lines"], "@SpringBootApplication", HIGH, OBSERVED)})
        for c in ff["calls"]:
            if (c["name"] == "listen" and c.get("object") in ("app", "server", "fastify")) or c["name"] in ("bootstrap",) and not c.get("object"):
                entries.append({"kind": "server-listen" if c["name"] == "listen" else "nest-bootstrap", "file": path,
                                "evidence": ev(path, (c["line"], c["line"]), f"call:{c.get('object', '')}.{c['name']}", MEDIUM, OBSERVED)})
            if c.get("object") == "uvicorn" and c["name"] == "run":
                entries.append({"kind": "uvicorn-run", "file": path, "evidence": ev(path, (c["line"], c["line"]), "call:uvicorn.run", HIGH, OBSERVED)})
    for d in ix.tech.get("entry_declarations", []):
        entries.append({"kind": d["kind"], "name": d["name"], "target": d["target"], "evidence": d["evidence"]})
    for s in ix.tech.get("scripts", []):
        if s["name"] in ("start", "dev", "serve", "start:prod"):
            entries.append({"kind": "npm-script", "name": s["name"], "target": s["command"], "evidence": s["evidence"]})
    for e in entries:
        if e.get("file") in test_files:
            e["in_test_code"] = True
    entries.sort(key=lambda e: (e["kind"], e.get("file") or "", e.get("name") or ""))

    # ------------------------------------------------------------- roles
    roles = []
    for sid, s in sorted(ix.symbols.items()):
        if s["kind"] not in ("class", "interface") or s["parent"] is not None:
            continue
        path = ix.symbol_file[sid]
        role, basis, conf = None, None, None
        for d in s.get("decorators", []):
            if d["name"] in ROLE_ANNOTATIONS:
                role, basis, conf = ROLE_ANNOTATIONS[d["name"]], f"annotation:@{d['name']}", HIGH
                break
        if role is None and any(REPO_BASES.match(b or "") for b in (s.get("bases") or [])):
            role, basis, conf = "repository", "extends Spring Data repository", HIGH
        if role is None and path not in test_files:
            for l, r in (("controller", r"(Controller|Resource|Router)$"), ("service", r"Service(Impl)?$"),
                         ("repository", r"(Repository|Dao|DAO|Crud)$")):
                if re.search(r, s["name"]):
                    role, basis, conf = l, f"name-suffix:{r}", MEDIUM
                    break
        if role:
            roles.append({"symbol": sid, "name": s["name"], "role": role, "file": path, "lines": s["lines"],
                          "evidence": ev(path, s["lines"], basis, conf, OBSERVED if basis.startswith(("annotation", "extends")) else INFERRED)})
    # Python module-level data-access modules (e.g. crud.py with functions)
    for path, ff in sorted(ix.facts.items()):
        if path in test_files:
            continue
        if re.search(r"(^|/)(crud|repository|repositories|dao)\.py$", path):
            roles.append({"symbol": None, "name": PurePosixPath(path).stem, "role": "repository-module", "file": path,
                          "lines": [1, ff.get("loc", 1)], "evidence": ev(path, None, "module-name-rule", MEDIUM, INFERRED)})

    # ------------------------------------------------------------- integrations
    integ = defaultdict(list)
    for r in deps["external_inventory"]:
        name = r["import_name"]
        for cat, rx in _INTEG_RE:
            if rx.search(name):
                integ[cat].append({"package": name, "ecosystem": r["ecosystem"], "importing_files": r["importing_files"],
                                   "stdlib": r["stdlib"], "evidence": r["evidence"]})
                break
    for d in ix.tech.get("dependencies", []):
        if d["ecosystem"] != "maven":
            continue
        for cat, rx in _INTEG_RE:
            if rx.search(d["name"]):
                integ[cat].append({"package": d["name"], "ecosystem": "maven", "importing_files": None,
                                   "stdlib": False, "evidence": d["evidence"], "source": "declared-dependency"})
                break
    integrations = [{"category": k, "packages": sorted(v, key=lambda x: x["package"])} for k, v in sorted(integ.items())]

    # ------------------------------------------------------------- infrastructure
    infra = _infrastructure(ix)

    return {
        "file_layers": file_layers,
        "layers": [{"layer": k, "files": v} for k, v in sorted(layer_counts.items())],
        "layer_dependencies": [{"from": a, "to": b, "edges": n} for (a, b), n in sorted(matrix.items(), key=lambda x: (str(x[0][0]), str(x[0][1])))],
        "suspicious_layer_dependencies": suspicious,
        "subsystems": subsystems, "entry_points": entries, "component_roles": roles,
        "external_integrations": integrations, "infrastructure": infra,
        "method_note": "layers/roles come from deterministic path, name and annotation rules; they are "
                       "starting points for human or AI interpretation, not verified architecture",
    }


def _subsystems(ix, deps, layer_of, apis, db, test_files):
    keys = {}
    by_lang = defaultdict(list)
    for p, ff in ix.facts.items():
        if p in test_files:
            continue
        sep = "/" if ff["language"] in ("javascript", "typescript", "tsx") else "."
        by_lang[(ff["language"] if sep == "." else "js", sep)].append((p, module_key(ff), sep))
    for (lang, sep), items in by_lang.items():
        segs = [k.split(sep) if k not in ("<root>", "<default>") else [] for _, k, _ in items]
        common = _common_prefix([s for s in segs if s])
        depth = len(common) + 1
        for _ in range(3):
            groups = {sep.join(s[:depth]) or "<root>" for s in segs}
            if len(groups) >= 3 or depth > max((len(s) for s in segs), default=0):
                break
            depth += 1
        for (p, k, _), s in zip(items, segs):
            keys[p] = f"{lang}:{sep.join(s[:depth]) or '<root>'}"
    for p in ix.facts:
        if p in test_files:
            keys[p] = "tests"
    files_of = defaultdict(list)
    for p, k in keys.items():
        files_of[k].append(p)
    fan = defaultdict(lambda: {"out": Counter(), "in": Counter(), "internal": 0})
    for e in deps["file_graph"]["edges"]:
        a, b = keys.get(e["from"]), keys.get(e["to"])
        if a == b:
            fan[a]["internal"] += 1
        else:
            fan[a]["out"][b] += 1
            fan[b]["in"][a] += 1
    eps = Counter(keys.get(e["file"]) for e in apis["endpoints"])
    mods = Counter(keys.get(m["file"]) for m in db["models"])
    out = []
    for k in sorted(files_of):
        fs = sorted(files_of[k])
        out.append({"id": k, "files": len(fs), "loc": sum(ix.facts[f].get("loc", 0) for f in fs),
                    "symbols": sum(len(ix.facts[f]["symbols"]) for f in fs),
                    "endpoints": eps.get(k, 0), "orm_models": mods.get(k, 0),
                    "layers": dict(Counter(layer_of[f] for f in fs).most_common()),
                    "internal_file_edges": fan[k]["internal"],
                    "depends_on": [{"subsystem": s, "edges": n} for s, n in sorted(fan[k]["out"].items())],
                    "used_by": [{"subsystem": s, "edges": n} for s, n in sorted(fan[k]["in"].items())],
                    "sample_files": fs[:5],
                    "evidence": ev(fs[0] if fs else None, None, "module-grouping", MEDIUM, INFERRED)})
    return out


def _common_prefix(lists):
    if not lists:
        return []
    pre = list(lists[0])
    for l in lists[1:]:
        i = 0
        while i < min(len(pre), len(l)) and pre[i] == l[i]:
            i += 1
        pre = pre[:i]
    if lists and all(len(l) == len(pre) for l in lists):
        pre = pre[:-1]
    return pre


def _infrastructure(ix):
    out = {"containers": [], "compose_services": [], "ci_workflows": [], "deployment": [], "iac": [], "env_templates": []}
    for c in ix.tech.get("config_files", []):
        p, cat = c["path"], c["category"]
        if cat == "container" and re.search(r"(Dockerfile|Containerfile)", p):
            try:
                txt = (ix.root / p).read_text("utf-8", "replace")
            except OSError:
                continue
            froms = [(i, m.group(1)) for i, ln in enumerate(txt.splitlines(), 1) if (m := re.match(r"\s*FROM\s+(\S+)", ln, re.I))]
            exposes = [m.group(1) for ln in txt.splitlines() if (m := re.match(r"\s*EXPOSE\s+(.+)", ln, re.I))]
            out["containers"].append({"file": p, "base_images": [f for _, f in froms], "expose": exposes,
                                      "evidence": ev(p, (froms[0][0], froms[-1][0]) if froms else None, "parse:Dockerfile", HIGH, OBSERVED)})
        elif cat == "container" and re.search(r"compose[^/]*\.ya?ml$", p):
            try:
                txt = (ix.root / p).read_text("utf-8", "replace")
            except OSError:
                continue
            in_services, cur = False, None
            for i, ln in enumerate(txt.splitlines(), 1):
                if re.match(r"^services:\s*$", ln):
                    in_services = True
                    continue
                if in_services and re.match(r"^\S", ln):
                    in_services = False
                if in_services:
                    m = re.match(r"^  ([\w.-]+):\s*$", ln)
                    if m:
                        cur = {"file": p, "service": m.group(1), "image": None, "build": False,
                               "evidence": ev(p, (i, i), "parse:compose-yaml (line-based)", MEDIUM, OBSERVED)}
                        out["compose_services"].append(cur)
                    elif cur and (m := re.match(r"^    image:\s*['\"]?([^'\"\s]+)", ln)):
                        cur["image"] = m.group(1)
                    elif cur and re.match(r"^    build:", ln):
                        cur["build"] = True
        elif cat == "ci":
            out["ci_workflows"].append({"file": p, "evidence": ev(p, None, "config-file-present", HIGH, OBSERVED)})
        elif cat == "deployment":
            out["deployment"].append({"file": p, "evidence": ev(p, None, "config-file-present", HIGH, OBSERVED)})
        elif cat == "infrastructure":
            out["iac"].append({"file": p, "evidence": ev(p, None, "config-file-present", MEDIUM, OBSERVED)})
        elif cat == "environment":
            out["env_templates"].append({"file": p, "evidence": ev(p, None, "config-file-present (values not read)", HIGH, OBSERVED)})
    return out
