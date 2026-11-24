"""FastAPI + SQLModel adapter (layout of the official full-stack template: routes in app/api/routes/*.py,
models in app/models.py, pytest with a TestClient and a real database session).

Every edit is anchored to text read from the starting tree; anything that does not match the expected
shape raises AdapterDecline. Tests are black-box HTTP tests that only use helpers which already exist in
the repository (crud.create_user / crud.create_item, the token fixtures)."""

from __future__ import annotations

import re
from pathlib import Path

from ..edits import AdapterDecline, Edit, Plan

NAME = "fastapi-sqlmodel"


# --------------------------------------------------------------------------- repository facts
class Repo:
    def __init__(self, tree: Path, project: str):
        self.tree, self.project = tree, project
        self.routes = f"{project}/app/api/routes"
        self.tests = f"{project}/tests/api/routes"

    def read(self, rel: str) -> str:
        p = self.tree / rel
        if not p.exists():
            raise AdapterDecline(f"{rel} not found")
        return p.read_text("utf-8")

    def require(self, rel: str, *needles: str) -> str:
        text = self.read(rel)
        for n in needles:
            if n not in text:
                raise AdapterDecline(f"{rel}: expected {n!r}")
        return text

    def api_prefix(self) -> str:
        m = re.search(r'API_V1_STR:\s*str\s*=\s*"([^"]+)"', self.read(f"{self.project}/app/core/config.py"))
        if not m:
            raise AdapterDecline("API_V1_STR not found in app/core/config.py")
        return m.group(1)

    def router_prefix(self, rel: str) -> str:
        m = re.search(r'APIRouter\(prefix="([^"]+)"', self.read(rel))
        if not m:
            raise AdapterDecline(f"{rel}: APIRouter(prefix=...) not found")
        return m.group(1)


def applies(tree: Path, ix, cand: dict) -> tuple[Repo | None, str | None]:
    project = "backend" if (tree / "backend" / "app" / "api" / "routes").is_dir() else ""
    if not project:
        return None, "no app/api/routes package"
    r = Repo(tree, project)
    for rel, needles in [(f"{project}/app/models.py", ["from sqlmodel import"]),
                         (f"{project}/tests/conftest.py", ["def client(", "def superuser_token_headers(", "def normal_user_token_headers(", "def db("]),
                         (f"{project}/app/crud.py", ["def create_user(", "def create_item(", "def get_user_by_email("])]:
        r.require(rel, *needles)
    return r, None


def _handler(text: str, name: str, rel: str) -> tuple[str, str]:
    """(start marker, end marker) of one route handler: from `def name(` to the next `@router` decorator."""
    if text.count(f"\ndef {name}(") != 1:
        raise AdapterDecline(f"{rel}: handler {name} not found exactly once")
    return f"\ndef {name}(", "\n@router"


def _component(cand: dict, action: str) -> tuple[str, str]:
    for c in cand["components"]:
        if c["action"] == action and "#" in c["target"] and c["layer"] != "test":
            f, sym = c["target"].removeprefix("new:").split("#", 1)
            return f, sym
    raise AdapterDecline(f"candidate has no {action} component")


def _common_nfr() -> list[str]:
    return ["No new third-party dependencies and no database schema migration.",
            "Follow the existing route conventions (FastAPI APIRouter handlers using SessionDep/CurrentUser, "
            "HTTPException with a `detail` message for errors).",
            "Code must pass the repository's ruff lint and ruff format configuration.",
            "All existing tests must keep passing."]


# --------------------------------------------------------------------------- list filter
def list_filter(r: Repo, cand: dict) -> Plan:
    rel, handler = _component(cand, "modify")
    entity = cand["entity"]
    iface = cand["behavior"]["interface"]
    if iface.get("method") != "GET" or len(iface.get("query", [])) != 1:
        raise AdapterDecline("list-filter expects one GET query parameter")
    field = iface["query"][0]
    if not re.fullmatch(r"[a-z_]+", field):
        raise AdapterDecline(f"unsupported field name {field!r}")
    text = r.require(rel, "from sqlmodel import col", f"def {handler}(")
    within = _handler(text, handler, rel)
    region = text[text.index(within[0]):]
    region = region[:region.find(within[1], 1)] if within[1] in region[1:] else region
    if "limit: int = 100" not in region:
        raise AdapterDecline(f"{handler}: no `limit: int = 100` parameter to extend")
    n_count = len(re.findall(r"(?m)^\s*count = session\.exec\(count_statement\)\.one\(\)", region))
    n_rows = len(re.findall(r"(?m)^\s*\w+ = session\.exec\(statement\)\.all\(\)", region))
    if n_count == 0 or n_count != n_rows:
        raise AdapterDecline(f"{handler}: expected matching count/row queries, found {n_count}/{n_rows}")
    owned = f"{entity}.owner_id == current_user.id" in region and "current_user.is_superuser" in region
    superuser_only = "get_current_active_superuser" in text[max(0, text.index(within[0]) - 300):text.index(within[0])]
    if not owned and not superuser_only:
        raise AdapterDecline(f"{handler}: visibility rule not recognised (neither owner-scoped nor superuser-only)")
    models = r.require(f"{r.project}/app/models.py", f"class {entity}(")
    if not re.search(rf"(?m)^\s+{field}: (?:str|EmailStr)\b", models):
        raise AdapterDecline(f"{entity}.{field} is not a str field")
    path = r.api_prefix() + r.router_prefix(rel) + "/"
    if path != iface["path"]:
        raise AdapterDecline(f"interface path {iface['path']} != route {path}")

    cond = f"col({entity}.{field}).icontains({field}, autoescape=True)"
    edits = [
        Edit(rel, "replace", "limit: int = 100", f"limit: int = 100, {field}: str | None = None", within=within,
             note="accept the optional query parameter"),
        Edit(rel, "insert_before", r"^[ \t]*count = session\.exec\(count_statement\)\.one\(\)",
             f"{{indent}}if {field}:\n{{indent}}    count_statement = count_statement.where({cond})\n",
             count=n_count, regex=True, within=within, note="filter the count"),
        Edit(rel, "insert_before", r"^[ \t]*\w+ = session\.exec\(statement\)\.all\(\)",
             f"{{indent}}if {field}:\n{{indent}}    statement = statement.where({cond})\n",
             count=n_rows, regex=True, within=within, note="filter the rows"),
    ]
    low = entity.lower()
    plural = low + "s"
    test_rel = f"{r.tests}/test_{plural}_{field}_filter.py"
    tests = _list_filter_tests(entity, field, owned, path)
    defects = [
        {"name": "filter-ignores-count", "description": "rows are filtered but `count` still reports every row",
         "path": rel, "find": f"count_statement = count_statement.where({cond})", "replace": "count_statement = count_statement",
         "occurrence": "all"},
        {"name": "case-sensitive-match", "description": "substring match is case-sensitive",
         "path": rel, "find": f".icontains({field}, autoescape=True)", "replace": f".contains({field}, autoescape=True)",
         "occurrence": "all"},
        {"name": "wildcards-not-escaped", "description": "`%` and `_` act as SQL wildcards",
         "path": rel, "find": "autoescape=True", "replace": "autoescape=False", "occurrence": "all"},
        {"name": "prefix-match-only", "description": "matches only values that start with the text",
         "path": rel, "find": f".icontains({field}, autoescape=True)", "replace": f".istartswith({field}, autoescape=True)",
         "occurrence": "all"},
    ]
    if owned:
        defects.append({"name": "filter-only-for-superusers", "description": "the filter is applied only in the superuser branch",
                        "path": rel, "find": f"if {field}:", "replace": "if False:", "occurrence": -1})
    vis_req = (f"Existing visibility is unchanged: superusers see every {entity}; other users only see {plural} they own."
               if owned else f"The endpoint stays restricted to superusers (others get 403 \"The user doesn't have enough privileges\").")
    spec = {
        "title": cand["name"],
        "problem_statement": cand["user_problem"] + f" Add an optional `{field}` query parameter to `GET {path}` that "
                             f"narrows the list to {plural} whose {field} contains the given text.",
        "interface": {"method": "GET", "path": path, "query": {field: "string, optional"},
                      "response": "unchanged shape: {\"data\": [...], \"count\": <int>}"},
        "requirements": [
            f"`GET {path}` accepts an optional query parameter `{field}`.",
            f"When `{field}` is a non-empty string, only {plural} whose `{field}` contains it as a substring are returned; "
            "the comparison ignores letter case.",
            f"The characters `%` and `_` in `{field}` match themselves literally; they are not wildcards.",
            f"`count` is the number of matching {plural} across all pages; `skip` and `limit` page through the matching {plural} only.",
            f"When `{field}` is omitted or empty, the response is exactly what the endpoint returns today.",
            vis_req,
            f"Ordering is unchanged: newest `created_at` first.",
        ],
        "acceptance_criteria": [
            {"id": "AC1", "given": f"{plural} whose {field}s are 'Report <t> alpha', 'REPORT <T> beta' and an unrelated one",
             "when": f"GET {path}?{field}=report <t>", "then": "exactly the first two are returned and count is 2",
             "source": "phase3:AC1"},
            {"id": "AC2", "given": "no " + low + f" whose {field} contains the text", "when": f"GET {path}?{field}=<absent text>",
             "then": "status 200 with data [] and count 0 (not an error)", "source": "phase3:AC2"},
            {"id": "AC3", "given": f"the parameter is omitted or empty", "when": f"GET {path} and GET {path}?{field}=",
             "then": "both responses equal today's unfiltered response", "source": "phase3:AC3"},
            {"id": "AC4", "given": f"three matching {plural}", "when": f"GET {path}?{field}=<t>&limit=2",
             "then": "two rows (newest first) are returned and count is 3", "source": "adapter"},
            {"id": "AC5", "given": f"values containing '%' and '_'", "when": f"the filter text contains '%' or '_'",
             "then": "they match literally", "source": "adapter"},
            {"id": "AC6", "given": "the existing visibility rule",
             "when": "a non-superuser filters", "then": ("only their own matching items are returned" if owned else
                                                        "the request is refused with 403 as today"), "source": "adapter"},
        ],
        "non_functional": ["Filtering happens in the database query, not by loading all rows into memory."] + _common_nfr(),
        "edge_cases": [f"`{field}` with no match returns an empty page, not 404.",
                       f"An empty `{field}` means no filter.",
                       f"Mixed letter case on either side still matches.",
                       f"`%` and `_` are literal characters.",
                       f"A page beyond the last match returns `data: []` while `count` still reports all matches."],
        "out_of_scope": [f"Filtering on any field other than `{field}`.", "Full-text or fuzzy search.",
                         "Frontend changes or regenerating the frontend API client.", "Database indexes or migrations."],
        "preserve": [f"Every existing endpoint, including `GET {path}` without the parameter, behaves exactly as before.",
                     "The response schema is unchanged.", "All existing tests pass unchanged."],
        "decisions": [
            {"topic": "matching", "choice": "case-insensitive substring", "basis": "phase3 rule"},
            {"topic": "empty parameter", "choice": "no filter", "basis": "phase3 rule"},
            {"topic": "wildcards", "choice": "`%` and `_` are literal", "basis": "adapter: user-entered text must not be a SQL pattern"},
            {"topic": "count", "choice": "reflects the filter", "basis": "adapter: `count` describes the same rows the pages walk through"},
        ],
    }
    t = tests["names"]
    return Plan(NAME, spec, edits, {test_rel: tests["text"]}, [test_rel.removeprefix(r.project + "/")],
                ac_tests={"AC1": [t["ci"], t["wild"]], "AC2": [t["none"]], "AC3": [t["empty"]], "AC4": [t["page"]],
                          "AC5": [t["wild"]], "AC6": [t["vis"]]},
                base_pass_justified={t["empty"]: "AC3 guards preserved behaviour: with the parameter omitted or empty "
                                                 "the response must equal today's, so it passes before and after the change",
                                     **({} if owned else {t["vis"]: "AC6 guards the existing superuser-only rule, which already holds"})},
                defects=defects,
                assumptions=[f"tests create {plural} through app.crud, as the repository's own tests do"],
                test_kinds={t["ci"]: ["feature", "api"], t["none"]: ["feature", "edge"], t["empty"]: ["regression", "api"],
                            t["page"]: ["feature", "edge"], t["wild"]: ["negative", "edge"], t["vis"]: ["regression", "negative"]})


def _list_filter_tests(entity: str, field: str, owned: bool, path: str) -> dict:
    low = entity.lower()
    names = {"ci": f"test_{field}_filter_is_case_insensitive_substring", "none": f"test_{field}_filter_without_match_returns_empty_page",
             "empty": f"test_empty_or_missing_{field}_returns_unfiltered_list", "page": f"test_{field}_filter_applies_to_count_and_paging",
             "wild": f"test_{field}_filter_treats_percent_and_underscore_literally",
             "vis": "test_filter_keeps_owner_scoping" if owned else "test_filter_stays_superuser_only"}
    if entity == "Item" and field == "title":
        make = (f"def _make(db: Session, value: str, owner_id: uuid.UUID) -> {entity}:\n"
                f"    return crud.create_item(session=db, item_in=ItemCreate({field}=value), owner_id=owner_id)\n")
        imports = f"from app.models import {entity}, ItemCreate\nfrom tests.utils.user import create_random_user\n"
        owner_setup = "    owner = create_random_user(db)\n"
        mk = lambda v: f"_make(db, {v}, owner.id)"  # noqa: E731
        val = lambda s: s  # noqa: E731
    elif entity == "User" and field == "email":
        make = (f"def _make(db: Session, value: str) -> {entity}:\n"
                f"    return crud.create_user(\n        session=db, user_create=UserCreate(email=value, password=random_lower_string())\n    )\n")
        imports = f"from app.models import {entity}, UserCreate\nfrom tests.utils.utils import random_lower_string\n"
        owner_setup = ""
        mk = lambda v: f"_make(db, {v})"  # noqa: E731
        val = lambda s: s[:-1] + '@example.com"' if s.startswith('f"') else s  # noqa: E731
    else:
        raise AdapterDecline(f"no test factory for {entity}.{field}")
    q = f'"{field}"'
    body = f'''import uuid

from fastapi.testclient import TestClient
from sqlmodel import Session

from app import crud
from app.core.config import settings
{imports}
URL = f"{{settings.API_V1_STR}}{path.removeprefix("/api/v1")}"


def _token() -> str:
    return uuid.uuid4().hex[:10]


{make}

def _ids(response) -> list[str]:
    return [row["id"] for row in response.json()["data"]]


def {names["ci"]}(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    tok = _token()
{owner_setup}    a = {mk(val('f"report{tok}alpha"'))}
    b = {mk(val('f"REPORT{tok.upper()}beta"'))}
    {mk(val('f"unrelated{_token()}"'))}
    r = client.get(URL, headers=superuser_token_headers, params={{{q}: f"Report{{tok}}"}})
    assert r.status_code == 200
    assert sorted(_ids(r)) == sorted([str(a.id), str(b.id)])
    assert r.json()["count"] == 2


def {names["none"]}(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
{owner_setup}    {mk(val('f"present{_token()}"'))}
    r = client.get(URL, headers=superuser_token_headers, params={{{q}: f"absent{{_token()}}"}})
    assert r.status_code == 200
    assert r.json() == {{"data": [], "count": 0}}


def {names["empty"]}(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
{owner_setup}    {mk(val('f"listed{_token()}"'))}
    plain = client.get(URL, headers=superuser_token_headers, params={{"limit": 1000}})
    empty = client.get(URL, headers=superuser_token_headers, params={{{q}: "", "limit": 1000}})
    assert plain.status_code == 200
    assert empty.status_code == 200
    assert empty.json() == plain.json()
    assert plain.json()["count"] >= 1


def {names["page"]}(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    tok = _token()
{owner_setup}    first = {mk(val('f"page{tok}one"'))}
    second = {mk(val('f"page{tok}two"'))}
    third = {mk(val('f"page{tok}three"'))}
    r1 = client.get(
        URL, headers=superuser_token_headers, params={{{q}: tok, "skip": 0, "limit": 2}}
    )
    r2 = client.get(
        URL, headers=superuser_token_headers, params={{{q}: tok, "skip": 2, "limit": 2}}
    )
    assert r1.status_code == 200
    assert r1.json()["count"] == 3
    assert r2.json()["count"] == 3
    assert _ids(r1) + _ids(r2) == [str(third.id), str(second.id), str(first.id)]


def {names["wild"]}(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    tok = _token()
{owner_setup}    under = {mk(val('f"a_b{tok}"'))}
    {mk(val('f"axb{tok}"'))}
    r = client.get(URL, headers=superuser_token_headers, params={{{q}: f"a_b{{tok}}"}})
    assert _ids(r) == [str(under.id)]
    assert r.json()["count"] == 1
'''
    if entity == "Item":
        body += f'''    percent = _make(db, f"100%{{tok}}", owner.id)
    _make(db, f"100x{{tok}}", owner.id)
    r = client.get(URL, headers=superuser_token_headers, params={{{q}: f"100%{{tok}}"}})
    assert _ids(r) == [str(percent.id)]
    assert r.json()["count"] == 1
'''
    if owned:
        body += f'''

def {names["vis"]}(
    client: TestClient, normal_user_token_headers: dict[str, str], db: Session
) -> None:
    tok = _token()
    me = crud.get_user_by_email(session=db, email=settings.EMAIL_TEST_USER)
    assert me is not None
    other = create_random_user(db)
    mine = _make(db, f"SHARED_{{tok.upper()}}mine", me.id)
    _make(db, f"sharedx{{tok}}mine", me.id)
    _make(db, f"other{{_token()}}", me.id)
    _make(db, f"shared_{{tok}}theirs", other.id)
    r = client.get(URL, headers=normal_user_token_headers, params={{{q}: f"shared_{{tok}}"}})
    assert r.status_code == 200
    assert _ids(r) == [str(mine.id)]
    assert r.json()["count"] == 1
'''
    else:
        body += f'''

def {names["vis"]}(client: TestClient, normal_user_token_headers: dict[str, str]) -> None:
    r = client.get(URL, headers=normal_user_token_headers, params={{{q}: "example"}})
    assert r.status_code == 403
    assert r.json()["detail"] == "The user doesn't have enough privileges"
'''
    return {"text": body, "names": names}


# --------------------------------------------------------------------------- child collection
def child_collection(r: Repo, cand: dict) -> Plan:
    iface = cand["behavior"]["interface"]
    m = re.fullmatch(r"(/[^{}]+)/\{(\w+)\}/(\w+)", iface.get("path", ""))
    if iface.get("method") != "GET" or not m:
        raise AdapterDecline("child-collection expects GET /<parents>/{id}/<children>")
    prefix, param, child_seg = m.groups()
    child = cand["entity"]
    rel = f"{r.routes}/users.py"
    if not (r.api_prefix() + r.router_prefix(rel)) == prefix or child != "Item" or child_seg != "items":
        raise AdapterDecline("only User -> Item nesting is supported by this adapter")
    text = r.require(rel, "def read_user_by_id(", "    Item,\n", "from sqlmodel import col, delete, func, select",
                     "The user doesn't have enough privileges", 'detail="User not found"')
    if "owner_id: uuid.UUID = Field(" not in r.read(f"{r.project}/app/models.py"):
        raise AdapterDecline("Item.owner_id not found")
    handler = f'''

@router.get("/{{{param}}}/items", response_model=ItemsPublic)
def read_user_items(
    {param}: uuid.UUID,
    session: SessionDep,
    current_user: CurrentUser,
    skip: int = 0,
    limit: int = 100,
) -> Any:
    """
    Retrieve the items owned by a specific user.
    """
    if {param} != current_user.id:
        if not current_user.is_superuser:
            raise HTTPException(
                status_code=403,
                detail="The user doesn't have enough privileges",
            )
        if session.get(User, {param}) is None:
            raise HTTPException(status_code=404, detail="User not found")
    count_statement = (
        select(func.count()).select_from(Item).where(Item.owner_id == {param})
    )
    count = session.exec(count_statement).one()
    statement = (
        select(Item)
        .where(Item.owner_id == {param})
        .order_by(col(Item.created_at).desc())
        .offset(skip)
        .limit(limit)
    )
    items = session.exec(statement).all()
    items_public = [ItemPublic.model_validate(item) for item in items]
    return ItemsPublic(data=items_public, count=count)
'''
    edits = [
        Edit(rel, "insert_after", "    Item,\n", "    ItemPublic,\n    ItemsPublic,\n", note="import the list models"),
        Edit(rel, "insert_after", r"(?s)\ndef read_user_by_id\(.*?\n    return user\n", handler, regex=True,
             note="new handler next to read_user_by_id, sharing its visibility rule"),
    ]
    path = iface["path"]
    test_rel = f"{r.tests}/test_user_items.py"
    names = {"two": "test_superuser_lists_exactly_the_users_items", "unknown": "test_unknown_user_is_not_found",
             "empty": "test_user_without_items_has_empty_collection", "own": "test_user_reads_own_items",
             "other": "test_user_cannot_read_another_users_items", "page": "test_user_items_paging_and_count"}
    tests = f'''import uuid

from fastapi.testclient import TestClient
from sqlmodel import Session

from app import crud
from app.core.config import settings
from app.models import Item, ItemCreate
from tests.utils.user import create_random_user


def _url(user_id: uuid.UUID | str) -> str:
    return f"{{settings.API_V1_STR}}/users/{{user_id}}/items"


def _item(db: Session, owner_id: uuid.UUID, title: str) -> Item:
    return crud.create_item(
        session=db, item_in=ItemCreate(title=title), owner_id=owner_id
    )


def _ids(response) -> list[str]:
    return [row["id"] for row in response.json()["data"]]


def {names["two"]}(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    user = create_random_user(db)
    other = create_random_user(db)
    older = _item(db, user.id, "older")
    newer = _item(db, user.id, "newer")
    _item(db, other.id, "not theirs")
    r = client.get(_url(user.id), headers=superuser_token_headers)
    assert r.status_code == 200
    assert _ids(r) == [str(newer.id), str(older.id)]
    assert r.json()["count"] == 2
    assert all(row["owner_id"] == str(user.id) for row in r.json()["data"])


def {names["unknown"]}(
    client: TestClient, superuser_token_headers: dict[str, str]
) -> None:
    r = client.get(_url(uuid.uuid4()), headers=superuser_token_headers)
    assert r.status_code == 404
    assert r.json()["detail"] == "User not found"


def {names["empty"]}(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    user = create_random_user(db)
    r = client.get(_url(user.id), headers=superuser_token_headers)
    assert r.status_code == 200
    assert r.json() == {{"data": [], "count": 0}}


def {names["own"]}(
    client: TestClient, normal_user_token_headers: dict[str, str], db: Session
) -> None:
    me = crud.get_user_by_email(session=db, email=settings.EMAIL_TEST_USER)
    assert me is not None
    mine = _item(db, me.id, f"mine {{uuid.uuid4().hex}}")
    r = client.get(_url(me.id), headers=normal_user_token_headers)
    assert r.status_code == 200
    assert str(mine.id) in _ids(r)
    assert all(row["owner_id"] == str(me.id) for row in r.json()["data"])


def {names["other"]}(
    client: TestClient, normal_user_token_headers: dict[str, str], db: Session
) -> None:
    other = create_random_user(db)
    _item(db, other.id, "private")
    r = client.get(_url(other.id), headers=normal_user_token_headers)
    assert r.status_code == 403
    assert r.json()["detail"] == "The user doesn't have enough privileges"


def {names["page"]}(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    user = create_random_user(db)
    first = _item(db, user.id, "first")
    second = _item(db, user.id, "second")
    third = _item(db, user.id, "third")
    r1 = client.get(
        _url(user.id), headers=superuser_token_headers, params={{"skip": 0, "limit": 2}}
    )
    r2 = client.get(
        _url(user.id), headers=superuser_token_headers, params={{"skip": 2, "limit": 2}}
    )
    assert r1.json()["count"] == 3
    assert _ids(r1) + _ids(r2) == [str(third.id), str(second.id), str(first.id)]
'''
    spec = {
        "title": cand["name"],
        "problem_statement": cand["user_problem"] + f" Add `GET {path}` returning the Items owned by one User.",
        "interface": {"method": "GET", "path": path, "query": {"skip": "int, default 0", "limit": "int, default 100"},
                      "response": "{\"data\": [Item], \"count\": <int>} — the same shape as GET /api/v1/items/"},
        "requirements": [
            f"`GET {path}` returns the Items whose owner is the User `{param}`, newest `created_at` first.",
            "`count` is the total number of that User's Items; `skip` and `limit` page through them (defaults 0 and 100).",
            "A user may always list their own Items.",
            "A non-superuser asking for another User's Items gets 403 with detail \"The user doesn't have enough privileges\" "
            "(the same rule and message as GET /api/v1/users/{user_id}).",
            "A superuser asking for a User id that does not exist gets 404 with detail \"User not found\".",
        ],
        "acceptance_criteria": [
            {"id": "AC1", "given": "a User with two Items and another User with one", "when": f"a superuser calls GET {path}",
             "then": "exactly the first User's two Items are returned, newest first, count 2", "source": "phase3:AC1"},
            {"id": "AC2", "given": "an unknown User id", "when": f"a superuser calls GET {path}",
             "then": "404 with detail \"User not found\"", "source": "phase3:AC2"},
            {"id": "AC3", "given": "a User without Items", "when": f"GET {path}", "then": "200 with data [] and count 0",
             "source": "phase3:AC3"},
            {"id": "AC4", "given": "a regular user", "when": "they list their own Items", "then": "200 with their Items",
             "source": "adapter"},
            {"id": "AC5", "given": "a regular user", "when": "they list another User's Items",
             "then": "403 with detail \"The user doesn't have enough privileges\"", "source": "adapter"},
            {"id": "AC6", "given": "a User with three Items", "when": "skip=0&limit=2 then skip=2&limit=2",
             "then": "pages hold 2 and 1 Items in newest-first order and count is 3 on both", "source": "adapter"},
        ],
        "non_functional": ["Items are selected by owner in the database query."] + _common_nfr(),
        "edge_cases": ["Unknown user id (superuser) → 404; unknown id (regular user) → 403, matching GET /users/{user_id}.",
                       "A User with no Items → empty page, not 404.", "A malformed id → 422 from FastAPI's UUID validation."],
        "out_of_scope": ["Creating, updating or deleting Items through this path.", "Filtering or sorting options.",
                         "Frontend changes."],
        "preserve": ["GET /api/v1/users/{user_id} and every other users/items endpoint behave exactly as before.",
                     "All existing tests pass unchanged."],
        "decisions": [
            {"topic": "visibility", "choice": "same rule and messages as GET /api/v1/users/{user_id}", "basis": "phase3 rule"},
            {"topic": "paging", "choice": "skip/limit with count, newest first, like GET /api/v1/items/", "basis": "adapter: reuse the existing list convention"},
        ],
    }
    defects = [
        {"name": "missing-owner-filter", "description": "returns every Item instead of the User's",
         "path": rel, "find": f".where(Item.owner_id == {param})\n        .order_by", "replace": ".order_by"},
        {"name": "no-permission-check", "description": "regular users can read anyone's Items",
         "path": rel, "find": f"if {param} != current_user.id:\n        if not current_user.is_superuser:",
         "replace": f"if {param} != current_user.id:\n        if False:"},
        {"name": "no-existence-check", "description": "unknown users give an empty page instead of 404",
         "path": rel, "find": f"if session.get(User, {param}) is None:", "replace": "if False:"},
    ]
    n = names
    return Plan(NAME, spec, edits, {test_rel: tests}, [test_rel.removeprefix(r.project + "/")],
                ac_tests={"AC1": [n["two"]], "AC2": [n["unknown"]], "AC3": [n["empty"]], "AC4": [n["own"]],
                          "AC5": [n["other"]], "AC6": [n["page"]]},
                defects=defects,
                test_kinds={n["two"]: ["feature", "api"], n["unknown"]: ["negative", "api"], n["empty"]: ["edge"],
                            n["own"]: ["feature"], n["other"]: ["negative"], n["page"]: ["edge", "feature"]})


# --------------------------------------------------------------------------- uniqueness rule
def uniqueness(r: Repo, cand: dict) -> Plan:
    entity = cand["entity"]
    rel = f"{r.routes}/items.py"
    if entity != "Item" or "title" not in cand["name"]:
        raise AdapterDecline("only Item.title uniqueness per owner is supported by this adapter")
    text = r.require(rel, "from sqlmodel import col, func, select",
                     '    item = Item.model_validate(item_in, update={"owner_id": current_user.id})\n',
                     "    update_dict = item_in.model_dump(exclude_unset=True)\n", "\n@router.get(\"/\", response_model=ItemsPublic)")
    del text
    msg = "An item with this title already exists."
    helper = f'''def ensure_title_available(
    *,
    session: SessionDep,
    owner_id: uuid.UUID,
    title: str,
    exclude_id: uuid.UUID | None = None,
) -> None:
    statement = (
        select(Item)
        .where(Item.owner_id == owner_id)
        .where(func.lower(func.trim(Item.title)) == title.strip().lower())
    )
    if exclude_id is not None:
        statement = statement.where(Item.id != exclude_id)
    if session.exec(statement).first() is not None:
        raise HTTPException(status_code=400, detail="{msg}")


'''
    edits = [
        Edit(rel, "insert_before", '@router.get("/", response_model=ItemsPublic)', helper, note="shared uniqueness check"),
        Edit(rel, "insert_before", '    item = Item.model_validate(item_in, update={"owner_id": current_user.id})\n',
             "    ensure_title_available(\n        session=session, owner_id=current_user.id, title=item_in.title\n    )\n",
             note="check before create"),
        Edit(rel, "insert_after", "    update_dict = item_in.model_dump(exclude_unset=True)\n",
             '    if update_dict.get("title") is not None:\n        ensure_title_available(\n            session=session,\n'
             '            owner_id=item.owner_id,\n            title=update_dict["title"],\n            exclude_id=item.id,\n        )\n',
             note="check before update, ignoring the Item itself"),
    ]
    test_rel = f"{r.tests}/test_item_title_uniqueness.py"
    n = {"dup": "test_create_rejects_duplicate_title_case_and_space_insensitive", "other": "test_same_title_allowed_for_another_owner",
         "keep": "test_update_without_changing_title_is_allowed", "case": "test_update_may_change_case_of_own_title",
         "clash": "test_update_to_another_items_title_is_rejected", "admin": "test_rule_is_scoped_to_the_items_owner_on_update"}
    tests = f'''import uuid

from fastapi.testclient import TestClient
from sqlmodel import Session, col, select

from app import crud
from app.core.config import settings
from app.models import Item, ItemCreate
from tests.utils.user import create_random_user

URL = f"{{settings.API_V1_STR}}/items/"
MESSAGE = "{msg}"


def _title() -> str:
    return f"Quarterly report {{uuid.uuid4().hex[:10]}}"


def _count(db: Session, owner_id: uuid.UUID, title: str) -> int:
    db.expire_all()
    rows = db.exec(
        select(Item)
        .where(Item.owner_id == owner_id)
        .where(col(Item.title).ilike(title.strip()))
    ).all()
    return len(rows)


def {n["dup"]}(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    title = _title()
    first = client.post(URL, headers=superuser_token_headers, json={{"title": title}})
    assert first.status_code == 200
    owner_id = uuid.UUID(first.json()["owner_id"])
    second = client.post(
        URL, headers=superuser_token_headers, json={{"title": f"  {{title.upper()}} "}}
    )
    assert second.status_code == 400
    assert second.json()["detail"] == MESSAGE
    assert _count(db, owner_id, title) == 1


def {n["other"]}(
    client: TestClient,
    superuser_token_headers: dict[str, str],
    normal_user_token_headers: dict[str, str],
) -> None:
    title = _title()
    mine = client.post(URL, headers=superuser_token_headers, json={{"title": title}})
    theirs = client.post(URL, headers=normal_user_token_headers, json={{"title": title}})
    assert mine.status_code == 200
    assert theirs.status_code == 200
    assert mine.json()["owner_id"] != theirs.json()["owner_id"]


def {n["keep"]}(
    client: TestClient, superuser_token_headers: dict[str, str]
) -> None:
    title = _title()
    item = client.post(URL, headers=superuser_token_headers, json={{"title": title}}).json()
    r = client.put(
        f"{{URL}}{{item['id']}}",
        headers=superuser_token_headers,
        json={{"title": title, "description": "changed"}},
    )
    assert r.status_code == 200
    assert r.json()["description"] == "changed"


def {n["case"]}(
    client: TestClient, superuser_token_headers: dict[str, str]
) -> None:
    title = _title()
    item = client.post(URL, headers=superuser_token_headers, json={{"title": title}}).json()
    r = client.put(
        f"{{URL}}{{item['id']}}", headers=superuser_token_headers, json={{"title": title.upper()}}
    )
    assert r.status_code == 200
    assert r.json()["title"] == title.upper()


def {n["clash"]}(
    client: TestClient, superuser_token_headers: dict[str, str]
) -> None:
    taken = _title()
    client.post(URL, headers=superuser_token_headers, json={{"title": taken}})
    item = client.post(URL, headers=superuser_token_headers, json={{"title": _title()}}).json()
    r = client.put(
        f"{{URL}}{{item['id']}}", headers=superuser_token_headers, json={{"title": taken.lower()}}
    )
    assert r.status_code == 400
    assert r.json()["detail"] == MESSAGE


def {n["admin"]}(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    owner = create_random_user(db)
    title = _title()
    crud.create_item(session=db, item_in=ItemCreate(title=title), owner_id=owner.id)
    other = crud.create_item(
        session=db, item_in=ItemCreate(title=_title()), owner_id=owner.id
    )
    clash = client.put(
        f"{{URL}}{{other.id}}", headers=superuser_token_headers, json={{"title": title}}
    )
    assert clash.status_code == 400
    assert clash.json()["detail"] == MESSAGE
    mine = client.post(URL, headers=superuser_token_headers, json={{"title": title}})
    assert mine.status_code == 200
'''
    spec = {
        "title": cand["name"],
        "problem_statement": cand["user_problem"] + " Reject creating or renaming an Item to a title its owner already uses.",
        "interface": {"endpoints": ["POST /api/v1/items/", "PUT /api/v1/items/{id}"],
                      "error": {"status": 400, "body": {"detail": msg}}},
        "requirements": [
            "Item titles are unique per owner: two Items of the same owner may not have the same title.",
            "Titles are compared ignoring letter case and leading/trailing whitespace.",
            f"`POST /api/v1/items/` with a title the current user already uses returns 400 with detail \"{msg}\" and creates nothing.",
            f"`PUT /api/v1/items/{{id}}` that sets a title already used by another Item of the same owner returns 400 with the same detail and changes nothing.",
            "Updating an Item without changing its title, or changing only the letter case of its own title, is allowed.",
            "The rule is per owner: different owners may use the same title. When a superuser updates someone else's Item, the Item owner's titles are checked.",
        ],
        "acceptance_criteria": [
            {"id": "AC1", "given": "an Item titled 'Quarterly report X' of the current user",
             "when": "the same user creates '  QUARTERLY REPORT X '", "then": f"400 with detail \"{msg}\"; still one such Item",
             "source": "phase3:AC1"},
            {"id": "AC2", "given": "an Item titled 'X'", "when": "it is updated with the same title and a new description",
             "then": "200 and the description changes", "source": "phase3:AC2"},
            {"id": "AC3", "given": "an Item titled 'X' of another User", "when": "the current user creates 'X'",
             "then": "200", "source": "phase3:AC3"},
            {"id": "AC4", "given": "two Items of the same owner", "when": "one is renamed to the other's title (any case)",
             "then": f"400 with detail \"{msg}\"", "source": "adapter"},
            {"id": "AC5", "given": "an Item titled 'x'", "when": "it is renamed to 'X'", "then": "200", "source": "adapter"},
            {"id": "AC6", "given": "a superuser editing another User's Item", "when": "the new title clashes with that User's Items",
             "then": "400; the superuser may still create that title for themselves", "source": "adapter"},
        ],
        "non_functional": ["The check runs in a database query, not by loading the owner's Items into memory.",
                           "No database constraint or migration is added (existing data may already contain duplicates)."] + _common_nfr(),
        "edge_cases": ["Whitespace or case variants of an existing title are duplicates.",
                       "Renaming an Item to its own title in another case is allowed.",
                       "A PUT without a `title` field never triggers the check.",
                       "Existing duplicate rows are left untouched; only new writes are checked."],
        "out_of_scope": ["A database unique constraint or data clean-up.", "Concurrent-request races (check-then-write).",
                         "Uniqueness of any other field.", "Frontend changes."],
        "preserve": ["Creating and updating Items with unused titles behaves as before.", "All existing tests pass unchanged."],
        "decisions": [
            {"topic": "status code", "choice": "400 for both create and update",
             "basis": "phase3: follow the existing uniqueness rule in users.py (400 on create)"},
            {"topic": "message", "choice": msg, "basis": "adapter: exact text so tests and implementers agree"},
            {"topic": "comparison", "choice": "case-insensitive, whitespace-trimmed", "basis": "phase3 rule"},
            {"topic": "scope", "choice": "per owner of the Item being written", "basis": "phase3: 'within the same User'"},
        ],
    }
    defects = [
        {"name": "case-sensitive", "description": "comparison ignores case only on one side",
         "path": rel, "find": "func.lower(func.trim(Item.title)) == title.strip().lower()", "replace": "func.trim(Item.title) == title.strip()"},
        {"name": "global-uniqueness", "description": "titles are unique across all owners",
         "path": rel, "find": "        .where(Item.owner_id == owner_id)\n        .where(func.lower", "replace": "        .where(func.lower"},
        {"name": "update-not-checked", "description": "renames are never checked",
         "path": rel, "find": 'if update_dict.get("title") is not None:', "replace": "if False:"},
        {"name": "self-clash-on-update", "description": "an Item clashes with itself on update",
         "path": rel, "find": "    if exclude_id is not None:\n", "replace": "    if False:\n"},
        {"name": "updater-scope", "description": "renames are checked against the caller's Items, not the owner's",
         "path": rel, "find": "            owner_id=item.owner_id,", "replace": "            owner_id=current_user.id,"},
    ]
    return Plan(NAME, spec, edits, {test_rel: tests}, [test_rel.removeprefix(r.project + "/")],
                ac_tests={"AC1": [n["dup"]], "AC2": [n["keep"]], "AC3": [n["other"]], "AC4": [n["clash"]],
                          "AC5": [n["case"]], "AC6": [n["admin"]]},
                base_pass_justified={
                    n["keep"]: "AC2 guards preserved behaviour (an unchanged title is accepted); it passes before and after",
                    n["case"]: "AC5 guards that an Item never clashes with itself; it passes before and after",
                    n["other"]: "AC3 guards the per-owner scope (other owners may reuse a title); it passes before and after"},
                defects=defects,
                test_kinds={n["dup"]: ["feature", "negative"], n["other"]: ["regression", "edge"], n["keep"]: ["regression"],
                            n["case"]: ["edge"], n["clash"]: ["feature", "negative"], n["admin"]: ["edge", "negative"]})


# --------------------------------------------------------------------------- CSV export
def csv_export(r: Repo, cand: dict) -> Plan:
    iface = cand["behavior"]["interface"]
    if cand["entity"] != "User" or iface.get("path") != "/api/v1/users/export":
        raise AdapterDecline("only the Users export is supported by this adapter")
    rel = f"{r.routes}/users.py"
    r.require(rel, "from fastapi import APIRouter, Depends, HTTPException\n", "import uuid\n",
              "    return UsersPublic(data=users_public, count=count)\n", '@router.get("/{user_id}"')
    cols = ["id", "email", "full_name", "is_active", "is_superuser", "created_at"]
    models = r.read(f"{r.project}/app/models.py")
    for c in cols:
        if not re.search(rf"(?m)^\s+{c}: ", models):
            raise AdapterDecline(f"UserPublic field {c} not found")
    handler = f'''

USER_EXPORT_COLUMNS = {cols!r}


@router.get("/export", dependencies=[Depends(get_current_active_superuser)])
def export_users(session: SessionDep) -> Response:
    """
    Export users as CSV.
    """
    statement = select(User).order_by(col(User.created_at).desc())
    users = session.exec(statement).all()
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\\r\\n")
    writer.writerow(USER_EXPORT_COLUMNS)
    for user in users:
        row = UserPublic.model_validate(user).model_dump(mode="json")
        writer.writerow(
            [
                "" if row[name] is None else str(row[name]).lower() if isinstance(row[name], bool) else row[name]
                for name in USER_EXPORT_COLUMNS
            ]
        )
    return Response(
        content=buffer.getvalue(),
        media_type="text/csv",
        headers={{"Content-Disposition": 'attachment; filename="users.csv"'}},
    )
'''
    edits = [
        Edit(rel, "insert_before", "import uuid\n", "import csv\nimport io\n", note="stdlib csv writer"),
        Edit(rel, "replace", "from fastapi import APIRouter, Depends, HTTPException\n",
             "from fastapi import APIRouter, Depends, HTTPException, Response\n"),
        Edit(rel, "insert_after", "    return UsersPublic(data=users_public, count=count)\n", handler,
             note="registered before /{user_id} so 'export' is not parsed as an id"),
    ]
    header = ",".join(cols)
    test_rel = f"{r.tests}/test_users_export.py"
    n = {"rows": "test_export_has_header_and_one_row_per_user", "values": "test_export_values_match_the_json_api",
         "quote": "test_export_quotes_commas_and_quotes", "forbidden": "test_export_is_superuser_only",
         "secret": "test_export_never_contains_password_hashes", "order": "test_export_rows_are_newest_first"}
    tests = f'''import csv
import io
import uuid

from fastapi.testclient import TestClient
from sqlmodel import Session

from app import crud
from app.core.config import settings
from app.models import User, UserCreate
from tests.utils.utils import random_lower_string

URL = f"{{settings.API_V1_STR}}/users/export"
HEADER = "{header}"


def _user(db: Session, full_name: str | None = None) -> User:
    return crud.create_user(
        session=db,
        user_create=UserCreate(
            email=f"export-{{uuid.uuid4().hex[:10]}}@example.com",
            password=random_lower_string(),
            full_name=full_name,
        ),
    )


def _rows(text: str) -> list[dict[str, str]]:
    return list(csv.DictReader(io.StringIO(text, newline="")))


def {n["rows"]}(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    a = _user(db, "Ada")
    b = _user(db)
    r = client.get(URL, headers=superuser_token_headers)
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/csv")
    assert 'filename="users.csv"' in r.headers["content-disposition"]
    assert r.text.split("\\r\\n")[0] == HEADER
    rows = _rows(r.text)
    listed = client.get(
        f"{{settings.API_V1_STR}}/users/", headers=superuser_token_headers, params={{"limit": 100000}}
    ).json()
    assert len(rows) == listed["count"]
    ids = [row["id"] for row in rows]
    assert str(a.id) in ids and str(b.id) in ids


def {n["values"]}(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    user = _user(db, "Grace Hopper")
    r = client.get(URL, headers=superuser_token_headers)
    row = next(row for row in _rows(r.text) if row["id"] == str(user.id))
    api = client.get(
        f"{{settings.API_V1_STR}}/users/{{user.id}}", headers=superuser_token_headers
    ).json()
    assert row == {{
        "id": api["id"],
        "email": api["email"],
        "full_name": api["full_name"],
        "is_active": "true",
        "is_superuser": "false",
        "created_at": api["created_at"],
    }}
    nameless = _user(db)
    r = client.get(URL, headers=superuser_token_headers)
    row = next(row for row in _rows(r.text) if row["id"] == str(nameless.id))
    assert row["full_name"] == ""


def {n["quote"]}(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    tricky = 'Doe, Jane "JD"'
    user = _user(db, tricky)
    r = client.get(URL, headers=superuser_token_headers)
    assert '"Doe, Jane ""JD"""' in r.text
    row = next(row for row in _rows(r.text) if row["id"] == str(user.id))
    assert row["full_name"] == tricky


def {n["forbidden"]}(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    r = client.get(URL, headers=normal_user_token_headers)
    assert r.status_code == 403
    assert r.json()["detail"] == "The user doesn't have enough privileges"


def {n["secret"]}(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    user = _user(db, "Secretive")
    r = client.get(URL, headers=superuser_token_headers)
    assert r.status_code == 200
    assert user.hashed_password not in r.text
    assert "password" not in r.text.split("\\r\\n")[0]


def {n["order"]}(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    older = _user(db)
    newer = _user(db)
    ids = [row["id"] for row in _rows(client.get(URL, headers=superuser_token_headers).text)]
    assert ids.index(str(newer.id)) < ids.index(str(older.id))
'''
    spec = {
        "title": cand["name"],
        "problem_statement": cand["user_problem"] + " Add a CSV download of the users list for superusers.",
        "interface": {"method": "GET", "path": "/api/v1/users/export",
                      "response": "200 text/csv with Content-Disposition: attachment; filename=\"users.csv\""},
        "requirements": [
            "`GET /api/v1/users/export` returns `text/csv` with header `Content-Disposition: attachment; filename=\"users.csv\"`.",
            f"The first line is exactly `{header}`; lines end with CRLF (RFC 4180).",
            "There is one data row per User, the same Users as GET /api/v1/users/ (all of them, not one page), newest `created_at` first.",
            "Each value is the same text the JSON API returns for that field (GET /api/v1/users/{user_id}); booleans are `true`/`false`; a missing full name is an empty field.",
            "Values containing commas, quotes or line breaks are quoted per RFC 4180 (quotes doubled).",
            "Only superusers may export; others get 403 with detail \"The user doesn't have enough privileges\", as for GET /api/v1/users/.",
            "Password hashes and other fields outside the public User representation are never exported.",
        ],
        "acceptance_criteria": [
            {"id": "AC1", "given": "two Users", "when": "a superuser calls GET /api/v1/users/export",
             "then": "200, content type text/csv, the header row, and one row per User including both", "source": "phase3:AC1"},
            {"id": "AC2", "given": "a regular user", "when": "they call GET /api/v1/users/export",
             "then": "403 with detail \"The user doesn't have enough privileges\" (Users they cannot list are never exposed)",
             "source": "phase3:AC2"},
            {"id": "AC3", "given": "a User whose full name is `Doe, Jane \"JD\"`", "when": "it is exported",
             "then": "the field is written as `\"Doe, Jane \"\"JD\"\"\"` and parses back to the original", "source": "phase3:AC3"},
            {"id": "AC4", "given": "a User", "when": "it is exported",
             "then": "id, email, full_name and created_at equal the JSON API values; is_active/is_superuser are true/false",
             "source": "adapter"},
            {"id": "AC5", "given": "any User", "when": "exported", "then": "the password hash appears nowhere", "source": "adapter"},
            {"id": "AC6", "given": "two Users created one after the other", "when": "exported", "then": "the newer one comes first",
             "source": "adapter"},
        ],
        "non_functional": ["Use the standard library csv module; no new dependencies."] + _common_nfr(),
        "edge_cases": ["A missing full name is an empty field.", "Commas, quotes and line breaks in values are quoted.",
                       "The route must not be captured by GET /api/v1/users/{user_id} ('export' is not a UUID)."],
        "out_of_scope": ["Streaming very large exports.", "Column selection or other formats.", "Frontend changes."],
        "preserve": ["GET /api/v1/users/ and GET /api/v1/users/{user_id} behave exactly as before.",
                     "All existing tests pass unchanged."],
        "decisions": [
            {"topic": "columns", "choice": header, "basis": "phase3 column set (public User fields), ordered as listed"},
            {"topic": "visibility", "choice": "superusers only, all Users", "basis": "phase3: same rule as the list endpoint"},
            {"topic": "booleans and nulls", "choice": "true/false and empty field", "basis": "adapter: exact text so tests and implementers agree"},
        ],
    }
    defects = [
        {"name": "no-quoting", "description": "values are joined with commas without CSV quoting", "path": rel,
         "find": "    writer = csv.writer(buffer, lineterminator=\"\\r\\n\")\n",
         "replace": "    writer = csv.writer(buffer, lineterminator=\"\\r\\n\", quoting=csv.QUOTE_NONE, escapechar=\"\\\\\")\n"},
        {"name": "no-authorization", "description": "any logged-in user may export", "path": rel,
         "find": '@router.get("/export", dependencies=[Depends(get_current_active_superuser)])', "replace": '@router.get("/export")'},
        {"name": "python-booleans", "description": "booleans written as True/False", "path": rel,
         "find": "str(row[name]).lower() if isinstance", "replace": "str(row[name]) if isinstance"},
        {"name": "oldest-first", "description": "rows ordered oldest first", "path": rel,
         "find": "select(User).order_by(col(User.created_at).desc())\n    users = session.exec(statement).all()\n    buffer",
         "replace": "select(User).order_by(col(User.created_at))\n    users = session.exec(statement).all()\n    buffer"},
    ]
    return Plan(NAME, spec, edits, {test_rel: tests}, [test_rel.removeprefix(r.project + "/")],
                ac_tests={"AC1": [n["rows"]], "AC2": [n["forbidden"]], "AC3": [n["quote"]], "AC4": [n["values"]],
                          "AC5": [n["secret"]], "AC6": [n["order"]]},
                defects=defects,
                test_kinds={n["rows"]: ["feature", "api"], n["values"]: ["feature", "api"], n["quote"]: ["edge"],
                            n["forbidden"]: ["negative"], n["secret"]: ["negative"], n["order"]: ["feature"]})


PATTERNS = {"list-filter": list_filter, "child-collection": child_collection, "uniqueness-rule": uniqueness,
            "csv-export": csv_export}
