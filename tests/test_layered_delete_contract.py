"""Check generated layered-delete contract assertions without executing a target app."""

import ast

import pytest

from forgebench.tasks.adapters import plan_for
from test_layered import API, _cand, _repo


@pytest.mark.parametrize("status", [200, 204])
def test_delete_tests_cover_the_documented_response_contract(tmp_path, status):
    tree = _repo(
        tmp_path,
        **{"backend/src/things/api.py": API.replace("status_code=204", f"status_code={status}")},
    )
    plan, declines = plan_for(tree, None, _cand())
    assert plan is not None, declines
    (generated,) = plan.test_files.values()
    functions = {
        node.name: ast.unparse(node)
        for node in ast.parse(generated).body
        if isinstance(node, ast.FunctionDef)
    }

    handles_unknown = functions["test_delete_unknown_thing_is_not_found"]
    assert (
        handles_unknown.index("missing = client.get(url")
        < handles_unknown.index("assert missing.status_code == 404")
        < handles_unknown.index("rsp = client.delete(url")
    )
    assert "assert rsp.status_code == missing.status_code" in handles_unknown
    assert "assert rsp.content == missing.content" in handles_unknown

    removes = functions["test_delete_thing_removes_it"]
    assert (
        removes.index("rsp = client.delete(url")
        < removes.index("missing = client.get(url")
        < removes.index("assert missing.status_code == 404")
        < removes.index("repeated = client.delete(url")
    )
    assert f"assert rsp.status_code == {status}" in removes
    assert "assert repeated.status_code == missing.status_code" in removes
    assert "assert repeated.content == missing.content" in removes
    assert ('assert rsp.content == b\'\'' in removes) == (status == 204)
    assert ("empty body" in plan.spec["interface"]["success"]) == (status == 204)
    assert plan.ac_tests == {
        "AC1": ["test_delete_thing_removes_it", "test_deleted_thing_leaves_the_list",
                "test_delete_thing_removes_its_parts"],
        "AC2": ["test_delete_unknown_thing_is_not_found"],
        "AC3": ["test_delete_thing_requires_authentication", "test_delete_thing_follows_read_visibility"],
    }
