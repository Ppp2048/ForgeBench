"""FastAPI + SQLModel adapter that does not assume a project layout.

The `fastapi_sqlmodel` adapter is written for the layout of the official full-stack template (app/api/routes,
app/crud.py). This one works from facts Phase 3 already recorded with evidence. Those facts are the router file
of the new handler, the entity's existing read and list operations, and the related test file. It reads the
repository's own code (via `ast`) for everything else, so any APIRouter-based SQLModel project can use it, whatever
its directory structure.

Pattern implemented: crud-gap / crud:delete. The delete handler is derived from the entity's existing read
handler. It keeps the same parameters, the same lookup (so the same ownership and visibility rules) and the same
not-found response. The final `return obj` becomes `session.delete(obj); session.commit()`. The status code
follows the router's existing delete endpoints. Dependents are deleted by the ORM cascade the models already
declare. If a dependent has no cascade, the adapter declines instead of choosing a behaviour.

Tests are black-box HTTP tests in a new file next to the related test file. They reuse that file's own fixture
that creates the entity (copied with its imports and helpers), plus the repository's conftest fixtures `client`,
`normal_user_token_headers`, `superuser_token_headers` and `db`. Every expectation about access is taken from
the existing read operation at test time ("rejected exactly like reading it"). The adapter never runs code.
"""

from __future__ import annotations

import ast
import re
from pathlib import Path

from ..edits import AdapterDecline, Edit, Plan

NAME = "fastapi-layered"


class Repo:
    def __init__(self, tree: Path, project: str):
        self.tree, self.project = tree, project

    def read(self, rel: str) -> str:
        p = self.tree / rel
        if not p.exists():
            raise AdapterDecline(f"{rel} not found")
        return p.read_bytes().decode("utf-8")


def _project_of(tree: Path, rel: str) -> str | None:
    """The directory holding pyproject.toml + tests/ that contains `rel` ("" = repository root)."""
    parts = Path(rel).parts
    for i in range(len(parts) - 1, -1, -1):
        d = Path(*parts[:i]) if i else Path(".")
        if (tree / d / "pyproject.toml").exists() and (tree / d / "tests").is_dir():
            return "" if str(d) == "." else d.as_posix()
    return None


def applies(tree: Path, ix, cand: dict) -> tuple[Repo | None, str | None]:
    router = next((c["file"] for c in cand.get("components", []) if c.get("layer") == "api"
                   and c.get("action") in ("create", "modify") and c.get("file", "").endswith(".py")), None)
    if not router or not (tree / router).exists():
        return None, "no existing Python router file named by the candidate"
    text = (tree / router).read_text("utf-8", "replace")
    if "APIRouter" not in text or not re.search(r"(?m)^from fastapi import", text):
        return None, f"{router} is not a FastAPI APIRouter module"
    project = _project_of(tree, router)
    if project is None:
        return None, "router is not inside a project with pyproject.toml and tests/"
    pre = f"{project}/" if project else ""
    conf = tree / f"{pre}tests/conftest.py"
    if not conf.exists():
        return None, "no tests/conftest.py"
    ctext = conf.read_text("utf-8", "replace")
    missing = [f for f in ("client", "normal_user_token_headers", "superuser_token_headers", "db")
               if not re.search(rf"(?m)^def {f}\(", ctext)]
    if missing:
        return None, f"tests/conftest.py lacks fixtures {missing}"
    if "from sqlmodel import" not in "".join(p.read_text("utf-8", "replace")
                                            for p in (tree / (project or ".")).rglob("models.py") if ".venv" not in p.parts):
        return None, "no SQLModel models"
    return Repo(tree, project), None


# --------------------------------------------------------------------------- helpers
def _snake(name: str) -> str:
    return re.sub(r"(?<!^)(?=[A-Z])", "_", name).lower()


def _words(name: str) -> str:
    return re.sub(r"(?<!^)(?=[A-Z])", " ", name)


def _reused(cand: dict, kind: str) -> tuple[str, str, str] | None:
    """(full path, file, function) of an existing `kind` operation ("read", "list", "create") recorded by Phase 3."""
    for r in cand.get("reused", []):
        m = re.match(rf"existing {kind} operation (\w+) (\S+)$", r.get("name", ""))
        if m and "#" in r.get("ref", ""):
            f, fn = r["ref"].split("#", 1)
            return m.group(2), f, fn
    return None


def _function(tree_ast: ast.Module, name: str) -> ast.FunctionDef:
    found = [n for n in tree_ast.body if isinstance(n, ast.FunctionDef) and n.name == name]
    if len(found) != 1:
        raise AdapterDecline(f"function {name} not found exactly once")
    return found[0]


def _decorator_path(fn: ast.FunctionDef, method: str) -> str:
    for d in fn.decorator_list:
        if (isinstance(d, ast.Call) and isinstance(d.func, ast.Attribute) and d.func.attr == method
                and d.args and isinstance(d.args[0], ast.Constant) and isinstance(d.args[0].value, str)):
            return d.args[0].value
    raise AdapterDecline(f"{fn.name} has no @<router>.{method}(\"path\") decorator")


def _lines(text: str, a: int, b: int) -> str:
    return "\n".join(text.split("\n")[a - 1:b])


def _is_404_guard(st: ast.stmt, var: str) -> bool:
    if not isinstance(st, ast.If):
        return False
    t = st.test
    neg = (isinstance(t, ast.UnaryOp) and isinstance(t.op, ast.Not) and isinstance(t.operand, ast.Name) and t.operand.id == var) or \
          (isinstance(t, ast.Compare) and isinstance(t.left, ast.Name) and t.left.id == var
           and isinstance(t.ops[0], ast.Is) and isinstance(t.comparators[0], ast.Constant) and t.comparators[0].value is None)
    raises = any(isinstance(s, ast.Raise) and "404" in ast.dump(s) for s in st.body)
    return neg and raises


def _models_module(r: Repo, entity: str) -> tuple[str, str, ast.Module]:
    """(relative path, dotted module, ast) of the file defining `class <entity>(SQLModel, table=True)`."""
    hits = []
    root = r.tree / (r.project or ".")
    for p in sorted(root.rglob("*.py")):
        if ".venv" in p.parts or "tests" in p.relative_to(root).parts:
            continue
        txt = p.read_text("utf-8", "replace")
        if re.search(rf"(?m)^class {entity}\(SQLModel, table=True\):", txt):
            hits.append((p, txt))
    if len(hits) != 1:
        raise AdapterDecline(f"table model {entity} not found exactly once")
    p, txt = hits[0]
    rel_proj = p.relative_to(root).with_suffix("")
    return p.relative_to(r.tree).as_posix(), ".".join(rel_proj.parts), ast.parse(txt)


def _dependents(mod: ast.Module, text: str, entity: str) -> list[tuple[str, str, bool]]:
    """[(child class, fk field, cascades)] for table models with a foreign key to `entity`."""
    table = entity.lower()
    parent = next(n for n in mod.body if isinstance(n, ast.ClassDef) and n.name == entity)
    rel_src = ast.get_source_segment(text, parent) or ""
    out = []
    for n in mod.body:
        if not isinstance(n, ast.ClassDef) or n.name == entity:
            continue
        seg = ast.get_source_segment(text, n) or ""
        for m in re.finditer(rf'(?m)^\s+(\w+):[^=\n]*=\s*Field\([^)]*foreign_key="{table}\.id"([^)]*)\)', seg):
            fk, rest = m.group(1), m.group(2)
            rel = re.search(rf'(?m)^\s+\w+:\s*list\["{n.name}"\]\s*=\s*Relationship\((.*?)\)\s*$', rel_src, re.S)
            cascades = 'ondelete="CASCADE"' in rest or bool(rel and re.search(r'cascade_delete=True|"cascade":\s*"[^"]*delete', rel.group(1)))
            out.append((n.name, fk, cascades))
    return out


def _fixture_closure(text: str, mod: ast.Module, start: str) -> list[ast.FunctionDef]:
    """The fixture `start` plus the fixtures and helper functions it uses that are defined in the same file."""
    funcs = {n.name: n for n in mod.body if isinstance(n, ast.FunctionDef)}
    if start not in funcs:
        raise AdapterDecline(f"no fixture {start} in the related test file")
    seen, order, todo = set(), [], [start]
    while todo:
        name = todo.pop()
        if name in seen or name not in funcs:
            continue
        seen.add(name)
        fn = funcs[name]
        order.append(fn)
        todo += [a.arg for a in fn.args.args]
        todo += [c.func.id for c in ast.walk(fn) if isinstance(c, ast.Call) and isinstance(c.func, ast.Name)]
    return sorted(order, key=lambda f: f.lineno)


def _render_imports(nodes: list[ast.stmt], extra: list[str]) -> str:
    """Merge the copied imports and the extra ones (ruff --fix later removes unused ones and sorts them)."""
    plain: set[str] = set()
    froms: dict[str, set[str]] = {}
    for n in nodes:
        if isinstance(n, ast.Import):
            plain |= {a.name if not a.asname else f"{a.name} as {a.asname}" for a in n.names}
        elif isinstance(n, ast.ImportFrom) and n.level == 0 and n.module:
            froms.setdefault(n.module, set()).update(a.name if not a.asname else f"{a.name} as {a.asname}" for a in n.names)
    for e in extra:
        if e.startswith("import "):
            plain.add(e[7:])
        else:
            m = re.match(r"from (\S+) import (.+)$", e)
            froms.setdefault(m.group(1), set()).update(x.strip() for x in m.group(2).split(","))
    lines = [f"import {p}" for p in sorted(plain)]
    lines += [f"from {m} import {', '.join(sorted(v))}" for m, v in sorted(froms.items())]
    return "\n".join(lines)


# --------------------------------------------------------------------------- crud-gap: delete
def crud_delete(r: Repo, cand: dict) -> Plan:
    iface = (cand.get("behavior") or {}).get("interface") or {}
    if cand.get("family") != "crud:delete" or iface.get("method") != "DELETE":
        raise AdapterDecline("only the delete operation of crud-gap is implemented by this adapter")
    entity, full = cand["entity"], iface["path"]
    if len(re.findall(r"\{\w+\}", full)) != 1:
        raise AdapterDecline("only single-id resource paths are supported")
    read = _reused(cand, "read")
    if not read:
        raise AdapterDecline("Phase 3 recorded no existing read operation for this entity")
    read_full, rel, read_fn = read
    if read_full != full:
        raise AdapterDecline(f"delete path {full} differs from the read path {read_full}")
    new_comp = next((c for c in cand["components"] if c.get("action") == "create" and c.get("target", "").startswith("new:")
                     and c.get("layer") == "api"), None)
    if not new_comp or new_comp["file"] != rel:
        raise AdapterDecline("the new handler must go into the file of the existing read handler")
    new_fn = new_comp["target"].split("#", 1)[1]
    text = r.read(rel)
    mod = ast.parse(text)
    if any(isinstance(n, ast.FunctionDef) and n.name == new_fn for n in mod.body):
        raise AdapterDecline(f"{new_fn} already exists")
    fn = _function(mod, read_fn)
    decor = _decorator_path(fn, "get")
    if not full.endswith(decor):
        raise AdapterDecline("cannot relate the read decorator path to the public path")
    router_var = next(d.func.value.id for d in fn.decorator_list
                      if isinstance(d, ast.Call) and isinstance(d.func, ast.Attribute) and isinstance(d.func.value, ast.Name))
    # parameters: exactly one session (SessionDep) and the id parameter
    params = {a.arg: ast.unparse(a.annotation) if a.annotation else "" for a in fn.args.args}
    sess = [k for k, v in params.items() if v == "SessionDep"]
    if len(sess) != 1:
        raise AdapterDecline(f"{read_fn} has no single SessionDep parameter")
    sess = sess[0]
    id_param = re.search(r"\{(\w+)\}", decor).group(1)
    id_type = params.get(id_param, "")
    if id_type not in ("uuid.UUID", "UUID", "int"):
        raise AdapterDecline(f"id parameter {id_param} has unsupported type {id_type!r}")
    body = list(fn.body)
    if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant) and isinstance(body[0].value.value, str):
        body = body[1:]
    if not body or not isinstance(body[-1], ast.Return) or not isinstance(body[-1].value, ast.Name):
        raise AdapterDecline(f"{read_fn} does not end with `return <object>`")
    var = body[-1].value.id
    lookup = body[:-1]
    guards = [s for s in lookup if _is_404_guard(s, var)]
    if len(guards) != 1:
        raise AdapterDecline(f"{read_fn} has no single `if not {var}: raise HTTPException(404)` guard")
    if not any(isinstance(s, ast.Assign) and any(isinstance(t, ast.Name) and t.id == var for t in s.targets) for s in lookup):
        raise AdapterDecline(f"{read_fn} does not assign {var}")
    # status code: the router's existing delete convention
    codes = set()
    for n in mod.body:
        if isinstance(n, ast.FunctionDef):
            for d in n.decorator_list:
                if isinstance(d, ast.Call) and isinstance(d.func, ast.Attribute) and d.func.attr == "delete":
                    kw = {k.arg: k.value for k in d.keywords}
                    codes.add(kw["status_code"].value if isinstance(kw.get("status_code"), ast.Constant) else 200)
    if len(codes) > 1:
        raise AdapterDecline(f"existing delete endpoints disagree on the status code {sorted(codes)}")
    status = codes.pop() if codes else 204
    status_basis = (f"repository convention: the existing delete endpoints in {rel} return {status}" if codes or status != 204
                    else "no delete endpoint exists in this router; 204 No Content is the HTTP convention for an empty body")
    # dependents
    models_rel, models_mod, models_ast = _models_module(r, entity)
    models_text = r.read(models_rel)
    deps = _dependents(models_ast, models_text, entity)
    if any(not c for _, _, c in deps):
        raise AdapterDecline(f"{entity} has dependents without a declared cascade: {[d for d, _, c in deps if not c]}; "
                             "deleting would need a cascade-or-refuse decision")

    # ------------------------------------------------------------------ Module B: the handler
    src_fn = _lines(text, fn.lineno, fn.end_lineno)
    header_end = (fn.body[0].lineno - 1)
    header = _lines(text, fn.lineno, header_end)
    if not header.rstrip().endswith(":"):
        raise AdapterDecline(f"cannot isolate the signature of {read_fn}")
    header = re.sub(rf"^def {read_fn}\(", f"def {new_fn}(", header)
    header = re.sub(r"\)\s*->\s*[^:]+:\s*$", ") -> None:", header.rstrip())
    if f"def {new_fn}(" not in header or not header.endswith("-> None:"):
        raise AdapterDecline(f"unexpected signature shape in {read_fn}")
    lookup_src = _lines(text, lookup[0].lineno, lookup[-1].end_lineno)
    guard_src = _lines(text, guards[0].lineno, guards[0].end_lineno).strip()
    ent_words = _words(entity)
    handler = (f'\n\n\n@{router_var}.delete("{decor}", status_code={status})\n{header}\n'
               f'    """Delete a {ent_words}."""\n{lookup_src}\n    {sess}.delete({var})\n    {sess}.commit()')
    edits = [Edit(rel, "insert_after", src_fn, handler,
                  note=f"new handler after {read_fn}: same parameters, lookup and not-found response, then delete")]

    # ------------------------------------------------------------------ Module C: the tests
    test_comp = next((c for c in cand["components"] if c.get("layer") == "test"), None)
    if not test_comp or not (r.tree / test_comp["file"]).exists():
        raise AdapterDecline("Phase 3 named no existing related test file")
    trel = test_comp["file"]
    ttext = r.read(trel)
    tmod = ast.parse(ttext)
    snake = _snake(entity)
    fixture = f"test_{snake}"
    closure = _fixture_closure(ttext, tmod, fixture)
    copied = "\n\n\n".join(_lines(ttext, (f.decorator_list[0].lineno if f.decorator_list else f.lineno), f.end_lineno)
                           for f in closure)
    test_rel = str(Path(trel).parent.as_posix()) + f"/test_{snake}_delete.py"
    if (r.tree / test_rel).exists():
        raise AdapterDecline(f"{test_rel} already exists")
    url = re.sub(r"\{\w+\}", "{}", full)
    lst = _reused(cand, "list")
    id_new = "uuid.uuid4()" if "UUID" in id_type else "2_147_483_647"
    id_conv = "uuid.UUID(ident)" if "UUID" in id_type else "int(ident)"
    extra = ["import uuid", "from typing import Any", "from fastapi.testclient import TestClient"]
    n = {"remove": f"test_delete_{snake}_removes_it", "unknown": f"test_delete_unknown_{snake}_is_not_found",
         "auth": f"test_delete_{snake}_requires_authentication", "vis": f"test_delete_{snake}_follows_read_visibility",
         "list": f"test_deleted_{snake}_leaves_the_list"}
    no_content = '\n    assert rsp.content == b""' if status == 204 else ""
    tests = [f'''

def {n["remove"]}(
    client: TestClient,
    normal_user_token_headers: dict[str, str],
    {fixture}: Any,
) -> None:
    url = URL.format(_id({fixture}))
    rsp = client.delete(url, headers=normal_user_token_headers)
    assert rsp.status_code == {status}{no_content}
    missing = client.get(url, headers=normal_user_token_headers)
    assert missing.status_code == 404
    repeated = client.delete(url, headers=normal_user_token_headers)
    assert repeated.status_code == missing.status_code
    assert repeated.content == missing.content


def {n["unknown"]}(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    url = URL.format({id_new})
    missing = client.get(url, headers=normal_user_token_headers)
    assert missing.status_code == 404
    rsp = client.delete(url, headers=normal_user_token_headers)
    assert rsp.status_code == missing.status_code
    assert rsp.content == missing.content


def {n["auth"]}(
    client: TestClient,
    normal_user_token_headers: dict[str, str],
    {fixture}: Any,
) -> None:
    url = URL.format(_id({fixture}))
    expected = client.get(url).status_code
    assert expected in (401, 403)
    assert client.delete(url).status_code == expected
    assert client.get(url, headers=normal_user_token_headers).status_code == 200


def {n["vis"]}(
    client: TestClient,
    normal_user_token_headers: dict[str, str],
    superuser_token_headers: dict[str, str],
    {fixture}: Any,
) -> None:
    """Another user is treated exactly as when reading: deleted if they may read it, otherwise refused."""
    url = URL.format(_id({fixture}))
    read = client.get(url, headers=superuser_token_headers).status_code
    rsp = client.delete(url, headers=superuser_token_headers)
    if read == 200:
        assert rsp.status_code == {status}
    else:
        assert rsp.status_code == read
        assert client.get(url, headers=normal_user_token_headers).status_code == 200
''']
    ac = {"AC1": [n["remove"]], "AC2": [n["unknown"]], "AC3": [n["auth"], n["vis"]]}
    kinds = {n["remove"]: ["feature", "api"], n["unknown"]: ["negative", "api"], n["auth"]: ["negative", "regression"],
             n["vis"]: ["negative", "edge"]}
    if lst:
        list_url = lst[0]
        tests.append(f'''

def {n["list"]}(
    client: TestClient,
    normal_user_token_headers: dict[str, str],
    {fixture}: Any,
) -> None:
    ident = _id({fixture})
    assert ident in client.get("{list_url}", headers=normal_user_token_headers).text
    rsp = client.delete(URL.format(ident), headers=normal_user_token_headers)
    assert rsp.status_code == {status}
    assert ident not in client.get("{list_url}", headers=normal_user_token_headers).text
''')
        ac["AC1"].append(n["list"])
        kinds[n["list"]] = ["feature", "api"]
    for child, fk, _ in deps:
        name = f"test_delete_{snake}_removes_its_{_snake(child)}s"
        pkg, _, leaf = models_mod.rpartition(".")
        extra += [f"from {pkg} import {leaf} as orm" if pkg else f"import {leaf} as orm", "from sqlmodel import Session, select"]
        tests.append(f'''

def {name}(
    client: TestClient,
    db: Session,
    normal_user_token_headers: dict[str, str],
    {fixture}: Any,
) -> None:
    ident = _id({fixture})
    rsp = client.delete(URL.format(ident), headers=normal_user_token_headers)
    assert rsp.status_code == {status}
    rows = db.exec(select(orm.{child}).where(orm.{child}.{fk} == {id_conv})).all()
    assert rows == []
''')
        ac["AC1"].append(name)
        kinds[name] = ["feature", "edge"]
    imports = _render_imports([x for x in tmod.body if isinstance(x, (ast.Import, ast.ImportFrom))], extra)
    test_text = (f'"""Feature tests generated by ForgeBench: delete a {ent_words} through the API."""\n\n{imports}\n\n'
                 f'URL = "{url}"\n\n\ndef _id(obj: Any) -> str:\n    return str(obj["id"] if isinstance(obj, dict) else obj.id)\n\n\n'
                 f"{copied}\n" + "".join(tests))

    # ------------------------------------------------------------------ Module D: semantic defects
    defects = [
        {"name": "not-committed", "description": "the deletion is never committed (the row survives the request)",
         "path": rel, "find": f"{sess}.delete({var})\n    {sess}.commit()", "replace": f"{sess}.delete({var})"},
        {"name": "not-deleted", "description": "reports success without deleting anything",
         "path": rel, "find": f"{sess}.delete({var})\n    {sess}.commit()", "replace": f"{sess}.commit()"},
        # the guard is removed inside the new handler only (the read handler keeps its copy)
        {"name": "no-existence-check", "description": "unknown ids are not reported as not found (500 instead of 404)",
         "path": rel, "find": f'"""Delete a {ent_words}."""\n{lookup_src}',
         "replace": f'"""Delete a {ent_words}."""\n{lookup_src.replace(guard_src, "pass")}'},
        {"name": "wrong-status", "description": f"answers {200 if status != 200 else 202} instead of {status}",
         "path": rel, "find": f'@{router_var}.delete("{decor}", status_code={status})',
         "replace": f'@{router_var}.delete("{decor}", status_code={200 if status != 200 else 202})'},
    ]

    # ------------------------------------------------------------------ Module A: specification
    dep_txt = ", ".join(c for c, _, _ in deps)
    spec = {
        "title": cand["name"],
        "problem_statement": cand["user_problem"] + f" Add an endpoint that deletes one {ent_words}.",
        "interface": {"method": "DELETE", "path": full,
                      "success": f"{status} with an empty body" if status == 204 else str(status)},
        "requirements": [
            f"`DELETE {full}` deletes the {ent_words} with that id and answers {status}.",
            f"A {ent_words} is found exactly as `GET {full}` finds it today: the same lookup, the same visibility "
            "rules for the current user, and the same 404 response when it is not found.",
            "Requests without authentication are rejected exactly as the existing operations on this resource reject them.",
            *([f"Dependent records ({dep_txt}) are removed with it, as the existing model relationships declare."] if deps else []),
            f"After the deletion, reading the {ent_words} answers 404" + (" and it no longer appears in the list." if lst else "."),
        ],
        "acceptance_criteria": [
            {"id": "AC1", "given": f"an existing {ent_words} owned by the caller", "when": f"DELETE {full}",
             "then": f"{status}; a following GET answers 404" + ("; it is no longer listed" if lst else "")
                     + (f"; its {dep_txt} rows are gone" if deps else ""), "source": "phase3:AC1"},
            {"id": "AC2", "given": f"an id that matches no {ent_words}", "when": f"DELETE {full}",
             "then": "same 404 response as GET and nothing changes", "source": "phase3:AC2"},
            {"id": "AC3", "given": "a caller without the access needed to read it (anonymous, or another user)",
             "when": f"DELETE {full}", "then": "rejected with the same status a GET of the same path gives that caller; "
                                               "the record is unchanged", "source": "phase3:AC3"},
        ],
        "non_functional": ["No new third-party dependencies and no database schema migration.",
                           f"Follow the conventions of the existing handlers in `{rel}` ({sess}: SessionDep, "
                           "HTTPException for errors).",
                           "Code must pass the repository's ruff lint and ruff format configuration.",
                           "All existing tests must keep passing."],
        "edge_cases": ["Unknown id: 404, no change.", "Another user's record: same answer as reading it.",
                       *(["Records with dependents: the dependents are removed too."] if deps else []),
                       "Deleting twice: the second request returns the same 404 response as GET."],
        "out_of_scope": ["Frontend changes.", "Soft delete or undo.", "Bulk deletion."],
        "preserve": [f"Every existing endpoint in `{rel}` behaves exactly as before.", "All existing tests pass unchanged."],
        "decisions": [
            {"topic": "status code", "choice": str(status), "basis": status_basis},
            {"topic": "who may delete", "choice": "whoever may read it (same lookup as the read operation)",
             "basis": f"phase3 AC3 ('rejected exactly like the existing operations'); the read operation `GET {full}`"},
            *([{"topic": "dependents", "choice": f"cascade ({dep_txt})",
                "basis": "phase3 risk 'deletion must cascade or be refused'; the models already declare the cascade"}] if deps else []),
        ],
    }
    return Plan(NAME, spec, edits, {test_rel: test_text}, [test_rel.removeprefix(r.project + "/") if r.project else test_rel],
                ac_tests=ac, defects=defects, test_kinds=kinds,
                assumptions=[f"tests create the {ent_words} with the fixture `{fixture}` copied from {trel}",
                             f"delete handler derived from the read handler `{read_fn}`"])


PATTERNS = {"crud-gap": crud_delete}
