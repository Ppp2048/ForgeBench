"""ORM models, tables, relationships and migration history."""

from __future__ import annotations

import json
import re
from collections import defaultdict
from pathlib import Path, PurePosixPath

from .callgraph import CLASS_KINDS, CallGraphBuilder
from .evidence import HIGH, INFERRED, LOW, MEDIUM, OBSERVED, ev
from .index import RepoIndex
from .util import git

JPA_REL = {"ManyToOne": "many-to-one", "OneToMany": "one-to-many", "ManyToMany": "many-to-many",
           "OneToOne": "one-to-one"}
DJ_REL = {"ForeignKey": "many-to-one", "OneToOneField": "one-to-one", "ManyToManyField": "many-to-many"}


def _s(v: str | None) -> str | None:
    if v is None:
        return None
    m = re.match(r"""^[rbuRBU]?["'](.*)["']$""", v.strip())
    return m.group(1) if m else None


def _val_txt(v: dict | None) -> str:
    if not v:
        return ""
    return v.get("str") if "str" in v else (v.get("expr") or json.dumps(v.get("list", "")))


class DbDiscovery:
    def __init__(self, ix: RepoIndex, cg: CallGraphBuilder):
        self.ix, self.cg = ix, cg
        self.models: list[dict] = []
        self.relationships: list[dict] = []

    def run(self, git_root: Path | None, has_history: bool) -> dict:
        self._python()
        self._java()
        self._typeorm()
        self._mongoose_prisma()
        ddl = self._sql_ddl()
        migrations = self._migrations(git_root, has_history)
        by_name = defaultdict(list)
        for m in self.models:
            by_name[m["name"]].append(m)
        for r in self.relationships:  # link relationship targets to model ids
            tgt = r.get("target_name")
            if tgt and not r.get("target_model"):
                cands = by_name.get(tgt) or [m for m in self.models if (m.get("table") or "") == tgt.split(".")[0]]
                if len(cands) == 1:
                    r["target_model"] = cands[0]["id"]
        self.models.sort(key=lambda m: m["id"])
        self.relationships.sort(key=lambda r: (r["source_model"], r["field"], r.get("target_name") or ""))
        tables = sorted({m["table"] for m in self.models if m.get("table")} | {t["name"] for t in ddl})
        return {"models": self.models, "relationships": self.relationships, "tables": tables,
                "ddl_tables": ddl, "migrations": migrations,
                "stats": {"models": len(self.models), "relationships": len(self.relationships),
                          "tables": len(tables), "migrations": sum(len(m["items"]) for m in migrations)}}

    def _add_model(self, sym, orm, table, table_basis, path, fields, conf=HIGH):
        mid = sym["id"]
        self.models.append({"id": mid, "name": sym["name"], "orm": orm, "table": table,
                            "table_name_basis": table_basis, "file": path, "lines": sym["lines"],
                            "fields": fields, "evidence": ev(path, sym["lines"], f"orm-rule:{orm}", conf, OBSERVED)})
        return mid

    # ------------------------------------------------------------------ Python
    def _mro_attrs(self, sid, depth=0):
        out = []
        if sid is None or depth > 8:
            return out
        for b in self.cg._bases(sid):
            out.extend(self._mro_attrs(b, depth + 1))
        out.extend(self.ix.symbols[m] for ms in self.ix.members.get(sid, {}).values() for m in ms
                   if self.ix.symbols[m]["kind"] == "attribute")
        return out

    def _python(self):
        for path, ff in sorted(self.ix.facts.items()):
            if ff["language"] != "python":
                continue
            bind = ff["extras"].get("bindings", {})
            mods = {b.get("module", "").split(".")[0] for b in bind.values()}
            for s in ff["symbols"]:
                if s["kind"] != "class":
                    continue
                bases = s.get("bases") or []
                attrs = {self.ix.symbols[m]["name"]: self.ix.symbols[m] for ms in self.ix.members.get(s["id"], {}).values()
                         for m in ms if self.ix.symbols[m]["kind"] == "attribute"}
                callees = {a.get("value", {}).get("callee", "").rsplit(".", 1)[-1] for a in attrs.values()}
                tablename = _s((attrs.get("__tablename__", {}).get("value") or {}).get("expr"))
                ckw = s.get("class_kwargs") or {}
                if (ckw.get("table") or {}).get("expr") == "True":
                    all_attrs = self._mro_attrs(s["id"])
                    fields, rels = self._sqlmodel_fields(path, s, all_attrs)
                    tbl = tablename or s["name"].lower()
                    self._add_model(s, "SQLModel", tbl, "__tablename__" if tablename else "default: lowercased class name (SQLModel convention)", path, fields)
                    self.relationships.extend(rels)
                elif tablename or ({"Column", "mapped_column"} & callees and ("sqlalchemy" in mods or "flask_sqlalchemy" in mods or any("Model" in b or "Base" in b for b in bases))):
                    fields, rels = self._sqla_fields(path, s, attrs)
                    self._add_model(s, "SQLAlchemy", tablename, "__tablename__" if tablename else "not declared (abstract or inherited)", path, fields,
                                    HIGH if tablename else MEDIUM)
                    self.relationships.extend(rels)
                elif any(b in ("models.Model", "Model") for b in bases) and ("django" in mods or "models" in bind):
                    self._django_model(path, ff, s, attrs)

    def _col(self, a, **extra):
        rec = {"name": a["name"], "type": a.get("type"), "lines": a["lines"]}
        rec.update({k: v for k, v in extra.items() if v not in (None, False, "")})
        return rec

    def _sqlmodel_fields(self, path, s, attrs):
        fields, rels = [], []
        for a in attrs:
            if a["name"].startswith("__"):
                continue
            v = a.get("value") or {}
            kw = v.get("kwargs", {})
            callee = v.get("callee", "").rsplit(".", 1)[-1]
            if callee == "Relationship":
                tgt = re.sub(r"[\"'\[\]]|list|List|Optional|None|\|", " ", a.get("type") or "").split()
                rels.append({"source_model": s["id"], "field": a["name"], "kind": "relationship",
                             "target_name": tgt[0] if tgt else None,
                             "back_populates": _val_txt(kw.get("back_populates")) or None,
                             "evidence": ev(path, a["lines"], "orm-rule:SQLModel-Relationship", HIGH, OBSERVED)})
                continue
            fk = _val_txt(kw.get("foreign_key")) or None
            fields.append(self._col(a, primary_key=_val_txt(kw.get("primary_key")) == "True",
                                    foreign_key=fk, unique=_val_txt(kw.get("unique")) == "True",
                                    inherited=a["parent"] != s["id"] or None))
            if fk:
                rels.append({"source_model": s["id"], "field": a["name"], "kind": "foreign-key",
                             "target_name": fk.split(".")[0], "target_column": fk,
                             "evidence": ev(self.ix.symbol_file[a["id"]], a["lines"], "orm-rule:SQLModel-foreign_key", HIGH, OBSERVED)})
        return fields, rels

    def _sqla_fields(self, path, s, attrs):
        fields, rels = [], []
        for name, a in sorted(attrs.items()):
            if name.startswith("__"):
                continue
            v = a.get("value") or {}
            callee = v.get("callee", "").rsplit(".", 1)[-1]
            args_txt = " ".join(_val_txt(x) for x in v.get("args", []))
            kw = v.get("kwargs", {})
            if callee == "relationship":
                tgt = _val_txt((v.get("args") or [None])[0]) if v.get("args") else None
                if not tgt:
                    m = re.search(r"Mapped\[\s*(?:list|List|Optional)?\[?\s*[\"']?(\w+)", a.get("type") or "")
                    tgt = m.group(1) if m else None
                rels.append({"source_model": s["id"], "field": name, "kind": "relationship", "target_name": tgt,
                             "back_populates": _val_txt(kw.get("back_populates")) or None,
                             "evidence": ev(path, a["lines"], "orm-rule:SQLAlchemy-relationship", HIGH, OBSERVED)})
                continue
            if callee not in ("Column", "mapped_column") and not (a.get("type") or "").startswith("Mapped["):
                continue
            fkm = re.search(r"ForeignKey\(\s*[\"']([\w.]+)[\"']", args_txt + json.dumps(kw))
            fields.append(self._col(a, primary_key=_val_txt(kw.get("primary_key")) == "True",
                                    foreign_key=fkm.group(1) if fkm else None,
                                    column_type=(v.get("args") or [{}])[0].get("expr") if v.get("args") else None))
            if fkm:
                rels.append({"source_model": s["id"], "field": name, "kind": "foreign-key",
                             "target_name": fkm.group(1).split(".")[0], "target_column": fkm.group(1),
                             "evidence": ev(path, a["lines"], "orm-rule:SQLAlchemy-ForeignKey", HIGH, OBSERVED)})
        return fields, rels

    def _django_model(self, path, ff, s, attrs):
        fields = []
        meta = self.ix.members.get(s["id"], {}).get("Meta", [])
        db_table = None
        for m in meta:
            for x in self.ix.members.get(m, {}).get("db_table", []):
                db_table = _s((self.ix.symbols[x].get("value") or {}).get("expr"))
        app = PurePosixPath(path).parent.name
        for name, a in sorted(attrs.items()):
            v = a.get("value") or {}
            callee = v.get("callee", "")
            if not callee.endswith(("Field", "ForeignKey")):
                continue
            short = callee.rsplit(".", 1)[-1]
            fields.append(self._col(a, field_class=short))
            if short in DJ_REL:
                tgt = _val_txt((v.get("args") or [{}])[0]) if v.get("args") else _val_txt(v.get("kwargs", {}).get("to"))
                self.relationships.append({"source_model": s["id"], "field": name, "kind": DJ_REL[short],
                                           "target_name": (tgt or "").split(".")[-1] or None,
                                           "evidence": ev(path, a["lines"], f"orm-rule:Django-{short}", HIGH, OBSERVED)})
        self._add_model(s, "Django", db_table or f"{app}_{s['name'].lower()}",
                        "Meta.db_table" if db_table else "default: <app_label>_<model> (app label inferred from directory)",
                        path, fields)

    # ------------------------------------------------------------------ Java JPA
    def _java(self):
        for path, ff in sorted(self.ix.facts.items()):
            if ff["language"] != "java":
                continue
            for s in ff["symbols"]:
                anns = {d["name"]: d for d in s.get("decorators", [])}
                if s["kind"] != "class" or not ({"Entity", "MappedSuperclass", "Embeddable"} & set(anns)):
                    continue
                tbl = None
                if "Table" in anns:
                    tbl = _val_txt(anns["Table"].get("kwargs", {}).get("name")) or None
                fields = []
                chain = [s["id"]]
                b = self.cg._bases(s["id"])
                depth = 0
                while b and b[0] and depth < 6:
                    chain.append(b[0])
                    b = self.cg._bases(b[0])
                    depth += 1
                for cid in chain:
                    for ms in self.ix.members.get(cid, {}).values():
                        for m in ms:
                            f = self.ix.symbols[m]
                            if f["kind"] != "field" or "static" in (f.get("modifiers") or []):
                                continue
                            fa = {d["name"]: d for d in f.get("decorators", [])}
                            col = _val_txt((fa.get("Column") or {}).get("kwargs", {}).get("name")) or None
                            rec = {"name": f["name"], "type": f.get("type"), "lines": f["lines"]}
                            if "Id" in fa:
                                rec["primary_key"] = True
                            if col:
                                rec["column"] = col
                            if cid != s["id"]:
                                rec["inherited_from"] = cid
                            fields.append(rec)
                            for an, kind in JPA_REL.items():
                                if an in fa:
                                    tgt = re.sub(r".*<\s*|\s*>.*", "", f.get("type") or "")
                                    self.relationships.append({
                                        "source_model": s["id"], "field": f["name"], "kind": kind, "target_name": tgt,
                                        "target_model": self.ix.java_class_in_scope(self.ix.symbol_file[m], tgt),
                                        "mapped_by": _val_txt(fa[an].get("kwargs", {}).get("mappedBy")) or None,
                                        "evidence": ev(self.ix.symbol_file[m], f["lines"], f"orm-rule:JPA-@{an}", HIGH, OBSERVED)})
                orm = "JPA" if "Entity" in anns else ("JPA (MappedSuperclass)" if "MappedSuperclass" in anns else "JPA (Embeddable)")
                self._add_model(s, orm, tbl if tbl else (s["name"] if "Entity" in anns else None),
                                "@Table(name)" if tbl else ("default: entity class name (JPA; physical naming strategy may change it)" if "Entity" in anns else "not a table"),
                                path, sorted(fields, key=lambda x: x["lines"][0]))

    # ------------------------------------------------------------------ TypeORM
    def _typeorm(self):
        for path, ff in sorted(self.ix.facts.items()):
            if ff["language"] not in ("typescript", "tsx", "javascript"):
                continue
            for s in ff["symbols"]:
                if s["kind"] != "class":
                    continue
                ent = next((d for d in s.get("decorators", []) if d["name"] == "Entity"), None)
                if not ent:
                    continue
                tbl = None
                a0 = (ent.get("args") or [None])[0]
                if a0:
                    tbl = a0.get("str") or (re.search(r"name\s*:\s*['\"](\w+)", a0.get("expr", "")) or [None, None])[1]
                fields = []
                for ms in self.ix.members.get(s["id"], {}).values():
                    for m in ms:
                        f = self.ix.symbols[m]
                        if f["kind"] != "field":
                            continue
                        decs = {d["name"]: d for d in f.get("decorators", [])}
                        if not decs:
                            continue
                        rec = {"name": f["name"], "type": f.get("type"), "lines": f["lines"]}
                        if any(k.startswith("Primary") for k in decs):
                            rec["primary_key"] = True
                        fields.append(rec)
                        for an, kind in JPA_REL.items():
                            if an in decs:
                                a = (decs[an].get("args") or [{}])[0].get("expr", "")
                                tgt = re.search(r"=>\s*(\w+)", a)
                                self.relationships.append({
                                    "source_model": s["id"], "field": f["name"], "kind": kind,
                                    "target_name": tgt.group(1) if tgt else re.sub(r"\[\]", "", f.get("type") or ""),
                                    "evidence": ev(path, f["lines"], f"orm-rule:TypeORM-@{an}", HIGH, OBSERVED)})
                self._add_model(s, "TypeORM", tbl or s["name"].lower(),
                                "@Entity(name)" if tbl else "default: TypeORM naming strategy (inferred)", path,
                                sorted(fields, key=lambda x: x["lines"][0]))

    def _mongoose_prisma(self):
        for path, ff in sorted(self.ix.facts.items()):
            for c in ff["calls"]:
                if c["name"] == "model" and c.get("args") and "str" in c["args"][0] and \
                        ff["extras"].get("bindings", {}).get((c.get("object") or "").split(".")[0], {}).get("module", "").startswith("mongoose") \
                        or (c["name"] == "model" and c.get("object") == "mongoose" and c.get("args") and "str" in c["args"][0]):
                    name = c["args"][0]["str"]
                    self.models.append({"id": f"{path}#<mongoose:{name}>", "name": name, "orm": "Mongoose",
                                        "table": name.lower() + "s", "table_name_basis": "default: pluralised lowercase (Mongoose convention, inferred)",
                                        "file": path, "lines": [c["line"], c["line"]], "fields": [],
                                        "evidence": ev(path, (c["line"], c["line"]), "call:mongoose.model", HIGH, OBSERVED)})
        for path in sorted(self.ix.tech.get("_all_paths", [])):
            if not path.endswith("schema.prisma"):
                continue
            try:
                txt = (self.ix.root / path).read_text("utf-8", "replace")
            except OSError:
                continue
            for mm in re.finditer(r"^model\s+(\w+)\s*\{(.*?)^\}", txt, re.M | re.S):
                ln = txt[: mm.start()].count("\n") + 1
                body = mm.group(2)
                tbl = re.search(r'@@map\("([^"]+)"\)', body)
                fields = []
                for fm in re.finditer(r"^\s*(\w+)\s+([\w\[\]?]+)(.*)$", body, re.M):
                    if fm.group(1).startswith("@@"):
                        continue
                    fl = ln + body[: fm.start()].count("\n") + 1
                    rec = {"name": fm.group(1), "type": fm.group(2), "lines": [fl, fl]}
                    if "@id" in fm.group(3):
                        rec["primary_key"] = True
                    fields.append(rec)
                    base = fm.group(2).rstrip("[]?")
                    if "@relation" in fm.group(3) or (base[:1].isupper() and base not in ("String", "Int", "Boolean", "DateTime", "Float", "Decimal", "Json", "BigInt", "Bytes")):
                        self.relationships.append({"source_model": f"{path}#{mm.group(1)}", "field": fm.group(1),
                                                   "kind": "one-to-many" if fm.group(2).endswith("[]") else "relation",
                                                   "target_name": base,
                                                   "evidence": ev(path, (fl, fl), "regex:prisma", MEDIUM, OBSERVED)})
                self.models.append({"id": f"{path}#{mm.group(1)}", "name": mm.group(1), "orm": "Prisma",
                                    "table": tbl.group(1) if tbl else mm.group(1),
                                    "table_name_basis": "@@map" if tbl else "default: model name", "file": path,
                                    "lines": [ln, ln + body.count("\n") + 1], "fields": fields,
                                    "evidence": ev(path, (ln, ln), "regex:prisma", MEDIUM, OBSERVED)})

    def _sql_ddl(self):
        out = []
        for path in sorted(self.ix.tech.get("_all_paths", [])):
            if not path.lower().endswith(".sql"):
                continue
            try:
                txt = (self.ix.root / path).read_text("utf-8", "replace")
            except OSError:
                continue
            for m in re.finditer(r"create\s+table\s+(?:if\s+not\s+exists\s+)?[`\"\[]?([\w.]+)[`\"\]]?", txt, re.I):
                ln = txt[: m.start()].count("\n") + 1
                out.append({"name": m.group(1).split(".")[-1].lower(), "file": path,
                            "evidence": ev(path, (ln, ln), "regex:create-table", MEDIUM, OBSERVED)})
        return out

    # ------------------------------------------------------------------ migrations
    def _migrations(self, git_root, has_history):
        groups: dict[tuple[str, str], list[dict]] = defaultdict(list)
        paths = sorted(self.ix.tech.get("_all_paths", []))
        for p in paths:
            pp = PurePosixPath(p)
            parent = str(pp.parent)
            kind = None
            if re.search(r"(^|/)(alembic|migrations?)/versions/[^/]+\.py$", p) and pp.name != "__init__.py":
                kind = "alembic"
            elif re.search(r"(^|/)migrations/\d{4}_[^/]+\.py$", p):
                kind = "django"
            elif re.search(r"(^|/)db/migration/[VRU][\d._]+__[^/]+\.sql$", p):
                kind = "flyway"
            elif re.search(r"(^|/)prisma/migrations/[^/]+/migration\.sql$", p):
                kind = "prisma"
                parent = str(pp.parent.parent)
            elif re.search(r"(^|/)(db\.)?changelog[^/]*\.(xml|ya?ml|json|sql)$", p, re.I) and "liquibase" in json.dumps(self.ix.tech.get("frameworks", [])).lower():
                kind = "liquibase"
            elif re.search(r"(^|/)migrations?/\d{8,}[^/]*\.(ts|js|sql)$", p) or re.search(r"(^|/)migrations?/[^/]*\d{10,}[^/]*\.(ts|js)$", p):
                kind = "timestamped"
            if kind:
                groups[(kind, parent)].append({"file": p})
        out = []
        for (kind, d), items in sorted(groups.items()):
            if kind == "alembic":
                self._alembic_order(items)
            else:
                items.sort(key=lambda i: i["file"])
                for n, i in enumerate(items, 1):
                    i["order"] = n
                    i["order_basis"] = "file name"
            out.append({"tool": kind, "directory": d, "items": items})
        if git_root is not None and has_history and out:
            dates = _git_added(git_root, [i["file"] for g in out for i in g["items"]])
            for g in out:
                for i in g["items"]:
                    if i["file"] in dates:
                        i["added_commit"], i["added_date"] = dates[i["file"]]
        return out

    def _alembic_order(self, items):
        rev = {}
        for i in items:
            ff = self.ix.facts.get(i["file"])
            if not ff:
                continue
            vals = {s["name"]: (s.get("value") or {}).get("expr") for s in ff["symbols"] if s["parent"] is None}
            i["revision"] = _s(vals.get("revision"))
            i["down_revision"] = _s(vals.get("down_revision")) if vals.get("down_revision") not in (None, "None") else None
            rev[i["revision"]] = i
        roots = [i for i in items if i.get("revision") and not i.get("down_revision")]
        children = defaultdict(list)
        for i in items:
            if i.get("down_revision"):
                children[i["down_revision"]].append(i)
        n = 0
        q = sorted(roots, key=lambda i: i["file"])
        seen = set()
        while q:
            i = q.pop(0)
            if id(i) in seen:
                continue
            seen.add(id(i))
            n += 1
            i["order"] = n
            i["order_basis"] = "alembic down_revision chain"
            q.extend(sorted(children.get(i["revision"], []), key=lambda x: x["file"]))
        for i in items:
            if "order" not in i:
                i["order"] = None
                i["order_basis"] = "unlinked (merge revision or unparsed)"
        items.sort(key=lambda i: (i["order"] is None, i["order"] or 0, i["file"]))


def _git_added(root: Path, files: list[str]) -> dict[str, tuple[str, str]]:
    out: dict[str, tuple[str, str]] = {}
    if not files:
        return out
    try:
        log = git(["log", "--diff-filter=A", "--name-only", "--format=%x00%H %aI", "--", *files], cwd=root, timeout=300)
    except Exception:
        return out
    cur = None
    for ln in log.splitlines():
        if ln.startswith("\0"):
            h, _, d = ln[1:].partition(" ")
            cur = (h, d)
        elif ln.strip() and cur and ln.strip() not in out:
            out[ln.strip()] = cur
    return out


def discover_database(ix: RepoIndex, cg: CallGraphBuilder, git_root: Path | None, has_history: bool) -> dict:
    return DbDiscovery(ix, cg).run(git_root, has_history)
