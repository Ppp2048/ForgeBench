"""Phase 7: the layout-independent FastAPI adapter, the uv sub-project profile and the relative work path.

The repository below is synthetic (a small "layered" FastAPI + SQLModel project in backend/, like FlashNotes);
nothing in it is executed. The tests check what ForgeBench reads and generates from it.
"""

from __future__ import annotations

import ast
import subprocess
from pathlib import Path

import pytest

from forgebench.tasks import edits, mutation, profiles, workspace
from forgebench.tasks.adapters import fastapi_layered, plan_for
from forgebench.tasks.edits import AdapterDecline

API = '''import uuid
from typing import Any

from fastapi import APIRouter, HTTPException

from src.auth.services import CurrentUser, SessionDep

from . import services
from .schemas import Thing, ThingList

router = APIRouter()


@router.get("/things", response_model=ThingList)
def list_things(session: SessionDep, current_user: CurrentUser) -> Any:
    return services.get_things(session=session, user_id=current_user.id)


@router.get("/things/{thing_id}", response_model=Thing)
def read_thing(
    session: SessionDep,
    current_user: CurrentUser,
    thing_id: uuid.UUID,
) -> Any:
    """Read one thing"""
    thing = services.get_thing(session=session, thing_id=thing_id, user_id=current_user.id)
    if not thing:
        raise HTTPException(status_code=404, detail="Thing not found")
    return thing


@router.delete("/boxes/{box_id}", status_code=204)
def delete_box(session: SessionDep, current_user: CurrentUser, box_id: uuid.UUID) -> None:
    return
'''

MODELS = '''import uuid

from sqlmodel import Field, Relationship, SQLModel


class Thing(SQLModel, table=True):
    id: uuid.UUID | None = Field(default_factory=uuid.uuid4, primary_key=True)
    user_id: uuid.UUID = Field(foreign_key="user.id", index=True)
    parts: list["Part"] = Relationship(back_populates="thing", cascade_delete=True)


class Part(SQLModel, table=True):
    id: uuid.UUID | None = Field(default_factory=uuid.uuid4, primary_key=True)
    thing_id: uuid.UUID = Field(foreign_key="thing.id", index=True)
    thing: Thing = Relationship(back_populates="parts")
'''

CONFTEST = '''import pytest


@pytest.fixture
def db():
    yield None


@pytest.fixture
def client():
    yield None


@pytest.fixture
def superuser_token_headers(client):
    return {}


@pytest.fixture
def normal_user_token_headers(client, db):
    return {}
'''

RELATED_TESTS = '''from typing import Any

import pytest
from fastapi.testclient import TestClient

from src.things.schemas import Part


def _payload() -> dict[str, str]:
    return {"name": "x"}


@pytest.fixture
def test_thing(client: TestClient, normal_user_token_headers: dict[str, str]) -> dict[str, Any]:
    rsp = client.post("/api/v1/things", json=_payload(), headers=normal_user_token_headers)
    return rsp.json()


def test_read_thing(client: TestClient, test_thing: dict[str, Any]) -> None:
    assert test_thing
'''

FILES = {
    "backend/pyproject.toml": '[project]\nname = "app"\ndependencies = ["fastapi", "sqlmodel", "psycopg[binary]"]\n',
    "backend/uv.lock": "version = 1\n",
    "backend/Dockerfile": "FROM python:3.12\n",
    "backend/prestart.sh": "alembic upgrade head\n",
    "backend/alembic.ini": "[alembic]\n",
    "backend/.env.example": "POSTGRES_SERVER=localhost\n",
    ".github/workflows/test.yml": "jobs:\n  t:\n    steps:\n      - run: mv .env.example .env\n",
    "backend/src/core/config.py": "POSTGRES_SERVER: str\nPOSTGRES_USER: str\n",
    "backend/src/things/api.py": API,
    "backend/src/things/models.py": MODELS,
    "backend/tests/conftest.py": CONFTEST,
    "backend/tests/things/test_api.py": RELATED_TESTS,
    "frontend/package.json": "{}\n",
}


def _repo(tmp_path: Path, **over: str | None) -> Path:
    for rel, text in {**FILES, **over}.items():
        if text is None:
            continue
        p = tmp_path / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(text.encode())
    return tmp_path


def _cand(**over) -> dict:
    c = {
        "id": "F-test", "name": "Delete Thing via the API", "pattern": "crud-gap", "family": "crud:delete",
        "entity": "Thing", "user_problem": "Users cannot delete a Thing.",
        "behavior": {"interface": {"method": "DELETE", "path": "/api/v1/things/{thing_id}"}},
        "components": [
            {"action": "create", "layer": "api", "file": "backend/src/things/api.py",
             "target": "new:backend/src/things/api.py#delete_thing"},
            {"action": "modify", "layer": "test", "file": "backend/tests/things/test_api.py",
             "target": "backend/tests/things/test_api.py"},
        ],
        "reused": [
            {"name": "existing list operation GET /api/v1/things", "ref": "backend/src/things/api.py#list_things"},
            {"name": "existing read operation GET /api/v1/things/{thing_id}", "ref": "backend/src/things/api.py#read_thing"},
        ],
        "acceptance_criteria": [{"id": "AC1"}, {"id": "AC2"}, {"id": "AC3"}],
    }
    c.update(over)
    return c


# ----------------------------------------------------------------------------- profile
def test_uv_subproject_profile_comes_from_the_repositorys_own_files(tmp_path):
    tree = _repo(tmp_path)
    p = profiles.detect(type("Ix", (), {"a": {"tech": {"package_managers": []}}})(), tree, "demo")
    assert p is not None and p.project_dir == "backend" and p.uv_root == "backend"
    assert p.py_base == profiles.PY_BASES["3.12"] and "@sha256:" in p.py_base          # from backend/Dockerfile, pinned
    assert p.lockfile_paths == ["backend/uv.lock", "backend/pyproject.toml"]
    assert p.env()["POSTGRES_SERVER"] == "db" and "DATABASE_URL" not in p.env()      # settings read POSTGRES_* parts
    script = p.test_script(["tests/x.py"])
    assert "cp -n .env.example .env && bash prestart.sh" in script                    # as the repository's CI does
    tag, df = p.image_spec(tree, tmp_path / "ctx")
    assert "cd /deps/backend && uv sync --frozen --no-install-project" in df and df.startswith(f"FROM {p.py_base}\n")


def test_uv_subproject_needs_a_pinned_python_and_ci_evidence_for_the_env_file(tmp_path):
    ix = type("Ix", (), {"a": {"tech": {"package_managers": []}}})()
    assert profiles.detect(ix, _repo(tmp_path / "a", **{"backend/Dockerfile": "FROM python:3.9\n"}), "x") is None
    p = profiles.detect(ix, _repo(tmp_path / "b", **{".github/workflows/test.yml": "jobs: {}\n"}), "x")
    assert p.env_example is None and "cp -n" not in p.test_script(None)


def test_workspace_profile_text_is_unchanged():
    """Existing images are tagged by a hash of the recipe text: the workspace form must not change."""
    p = profiles.PythonUv(None, "fastapi-template", "backend", True, True, ["backend"], "scripts/prestart.sh",
                          {"FASTAPI_ENV": "development"})
    assert p.env() == {"PYTHONPATH": "/work/backend", "FASTAPI_ENV": "development",
                       "DATABASE_URL": "postgresql://postgres:forgebench@db:5432/app"}
    assert "uv_root" not in p.to_json() and p.lockfile_paths == ["uv.lock", "pyproject.toml", "backend/pyproject.toml"]


# ----------------------------------------------------------------------------- adapter
def test_delete_plan_is_derived_from_the_read_handler(tmp_path):
    tree = _repo(tmp_path)
    plan, declines = plan_for(tree, None, _cand())
    assert plan is not None and plan.adapter == "fastapi-layered"
    assert [d["adapter"] for d in declines] == ["fastapi-sqlmodel", "spring-mvc-jpa"]
    touched = edits.apply(tree, plan.edits)
    api = (tree / "backend/src/things/api.py").read_text()
    assert touched == ["backend/src/things/api.py"]
    assert '@router.delete("/things/{thing_id}", status_code=204)\ndef delete_thing(' in api     # sibling convention
    new = api.split("def delete_thing(", 1)[1].split("\n@router", 1)[0]
    assert "thing = services.get_thing(session=session, thing_id=thing_id, user_id=current_user.id)" in new
    assert 'raise HTTPException(status_code=404, detail="Thing not found")' in new
    assert new.rstrip().endswith("session.delete(thing)\n    session.commit()")
    ast.parse(api)
    # tests: new file next to the related one, fixture + helper copied, cascade checked through the models module
    (rel, text), = plan.test_files.items()
    assert rel == "backend/tests/things/test_thing_delete.py"
    mod = ast.parse(text)
    names = {n.name for n in mod.body if isinstance(n, ast.FunctionDef)}
    assert {"test_thing", "_payload", "test_delete_thing_removes_it", "test_delete_unknown_thing_is_not_found",
            "test_delete_thing_requires_authentication", "test_delete_thing_follows_read_visibility",
            "test_deleted_thing_leaves_the_list", "test_delete_thing_removes_its_parts"} <= names
    assert "test_read_thing" not in names                                    # only the fixture closure is copied
    assert "from src.things import models as orm" in text and "select(orm.Part)" in text
    assert plan.feature_selection == ["tests/things/test_thing_delete.py"]
    assert set(plan.ac_tests) == {"AC1", "AC2", "AC3"}
    # every semantic defect can be placed in the edited file
    for m in mutation.semantic({"backend/src/things/api.py": api}, plan.defects):
        assert m.status == "pending", (m.name, m.reason)


@pytest.mark.parametrize("over, reason", [
    ({"backend/src/things/models.py": MODELS.replace(", cascade_delete=True", "")}, "without a declared cascade"),
    ({"backend/src/things/api.py": API.replace("    return thing\n", "    return {'id': thing.id}\n")},
     "does not end with `return <object>`"),
    ({"backend/src/things/api.py": API.replace("status_code=204", "status_code=200").replace(
        "def list_things", '@router.delete("/x/{x_id}", status_code=204)\ndef d(x_id: int) -> None:\n    return\n\n\n'
                           '@router.get("/things", response_model=ThingList)\ndef list_things').replace(
        '@router.get("/things", response_model=ThingList)\n@router.delete', "@router.delete")},
     "disagree on the status code"),
    ({"backend/tests/things/test_api.py": RELATED_TESTS.replace("def test_thing(", "def a_thing(")}, "no fixture test_thing"),
])
def test_delete_declines_with_a_reason(tmp_path, over, reason):
    tree = _repo(tmp_path, **over)
    with pytest.raises(AdapterDecline, match=reason):
        repo, why = fastapi_layered.applies(tree, None, _cand())
        assert repo is not None, why
        fastapi_layered.crud_delete(repo, _cand())


def test_other_operations_are_declined_not_guessed(tmp_path):
    tree = _repo(tmp_path)
    plan, declines = plan_for(tree, None, _cand(family="crud:update",
                                                behavior={"interface": {"method": "PUT", "path": "/api/v1/things/{thing_id}"}}))
    assert plan is None and "only the delete operation" in declines[-1]["reason"]
    plan, declines = plan_for(tree, None, _cand(pattern="uniqueness-rule"))
    assert plan is None and declines[-1]["reason"] == "no generator for pattern 'uniqueness-rule'"


# ----------------------------------------------------------------------------- workspace
def test_clone_at_accepts_a_relative_destination(tmp_path, monkeypatch):
    src = tmp_path / "src"
    src.mkdir()
    for args in (["init", "-q"], ["-c", "user.email=t@t", "-c", "user.name=t", "commit", "-q", "--allow-empty", "-m", "x"]):
        subprocess.run(["git", *args], cwd=src, check=True, capture_output=True)
    commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=src, capture_output=True, text=True).stdout.strip()
    monkeypatch.chdir(tmp_path)
    info = workspace.clone_at(src, commit, Path("work/demo/base"))
    assert info["commit"] == commit and (tmp_path / "work/demo/base/.git").exists()
    assert not (tmp_path / "work/demo/work").exists()                 # the old bug nested the clone here
