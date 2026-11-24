"""Dependency/lockfile detection on synthetic trees (no network, no repository code executed)."""

from __future__ import annotations

import json

from conftest import write_tree

from forgebench.intel.detect import detect


def _files(root, paths):
    return [{"path": p, "bytes": (root / p).stat().st_size, "blob": None} for p in paths]


def test_package_lock_sorted_before_package_json_still_attaches(tmp_path):
    # "package-lock.json" < "package.json" in path order; locked versions must still attach
    write_tree(tmp_path, {
        "package.json": json.dumps({"name": "a", "dependencies": {"express": "^4.19.0"}}),
        "package-lock.json": json.dumps({"lockfileVersion": 3, "packages": {
            "": {"name": "a"}, "node_modules/express": {"version": "4.19.2"},
            "node_modules/express/node_modules/x": {"version": "9.9.9"}}}),
    })
    t = detect(tmp_path, _files(tmp_path, ["package-lock.json", "package.json"]))
    express = next(d for d in t["dependencies"] if d["name"] == "express")
    assert express["locked_version"] == "4.19.2" and express["locked_in"] == "package-lock.json"


def test_workspace_member_uses_root_uv_lock(tmp_path):
    write_tree(tmp_path, {
        "backend/pyproject.toml": '[project]\nname = "b"\nversion = "0"\ndependencies = ["FastAPI>=0.110"]\n',
        "uv.lock": 'version = 1\n\n[[package]]\nname = "fastapi"\nversion = "0.115.6"\n',
    })
    t = detect(tmp_path, _files(tmp_path, ["backend/pyproject.toml", "uv.lock"]))
    d = next(d for d in t["dependencies"] if d["key"] == "fastapi")
    assert d["locked_version"] == "0.115.6" and d["locked_in"] == "uv.lock"
    assert "uv" in {p["name"] for p in t["package_managers"]}


def test_bun_text_lock_and_oversized_lock_passed_separately(tmp_path):
    write_tree(tmp_path, {
        "web/package.json": json.dumps({"name": "w", "dependencies": {"react": "^19.0.0", "@types/node": "*"}}),
        "web/bun.lock": '{\n  "lockfileVersion": 1,\n  "packages": {\n'
                        '    "react": ["react@19.1.0", "", {}, "sha512-x"],\n'
                        '    "@types/node": ["@types/node@22.1.0", "", {}, "sha512-y"],\n'
                        '    "react/scheduler": ["scheduler@0.1.0", "", {}, "sha512-z"],\n  },\n}\n',
    })
    # bun.lock deliberately NOT in the file list: it arrives as an oversized lockfile
    t = detect(tmp_path, _files(tmp_path, ["web/package.json"]), ["web/bun.lock"])
    got = {d["name"]: d["locked_version"] for d in t["dependencies"]}
    assert got == {"react": "19.1.0", "@types/node": "22.1.0"}
    assert [l["path"] for l in t["lockfiles"]] == ["web/bun.lock"]


def test_malformed_manifest_is_a_warning_not_a_crash(tmp_path):
    write_tree(tmp_path, {"package.json": "{not json", "pyproject.toml": "[project\n"})
    t = detect(tmp_path, _files(tmp_path, ["package.json", "pyproject.toml"]))
    assert {w["file"] for w in t["warnings"]} == {"package.json", "pyproject.toml"}
