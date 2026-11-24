"""Validate a manifest directory: schemas, artifact hashes, commit binding, evidence records."""

from __future__ import annotations

import json
from importlib import resources
from pathlib import Path

import jsonschema

from .util import sha256_file


def _schema(name: str) -> dict:
    return json.loads(resources.files("forgebench.intel.schemas").joinpath(name).read_text("utf-8"))


def _walk_evidence(obj, path="$"):
    """Yield (json_path, evidence_dict) for every dict stored under an 'evidence' key."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k == "evidence":
                items = v if isinstance(v, list) else [v]
                for i, e in enumerate(items):
                    if isinstance(e, dict) and "method" in e:
                        yield f"{path}.{k}[{i}]", e
            else:
                yield from _walk_evidence(v, f"{path}.{k}")
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            yield from _walk_evidence(v, f"{path}[{i}]")


def validate_dir(out_dir: Path) -> list[str]:
    errors: list[str] = []
    mpath = out_dir / "manifest.json" if out_dir.is_dir() else out_dir
    base = mpath.parent
    manifest = json.loads(mpath.read_text("utf-8"))
    v = jsonschema.Draft202012Validator(_schema("manifest.schema.json"))
    errors += [f"manifest: {e.message} at {'/'.join(map(str, e.path))}" for e in v.iter_errors(manifest)]
    art_schema = _schema("artifact.schema.json")
    ev_schema = {"$schema": art_schema["$schema"], **art_schema["$defs"]["evidence"]}
    required = art_schema["$defs"]["required_data_keys"]
    av = jsonschema.Draft202012Validator(art_schema)
    evv = jsonschema.Draft202012Validator(ev_schema)
    commit = manifest.get("repository", {}).get("commit")
    snap = manifest.get("repository", {}).get("snapshot_id")
    seen = set()
    for a in manifest.get("artifacts", []):
        p = base / a["path"]
        seen.add(a["name"])
        if not p.is_file():
            errors.append(f"{a['name']}: missing file {a['path']}")
            continue
        if sha256_file(p) != a["sha256"]:
            errors.append(f"{a['name']}: sha256 mismatch")
        doc = json.loads(p.read_text("utf-8"))
        errors += [f"{a['name']}: {e.message}" for e in av.iter_errors(doc)]
        if doc.get("commit") != commit or doc.get("snapshot_id") != snap:
            errors.append(f"{a['name']}: commit/snapshot_id differs from manifest")
        if doc.get("schema") != a["schema"]:
            errors.append(f"{a['name']}: schema name differs from manifest entry")
        missing = [k for k in required.get(a["name"], []) if k not in doc.get("data", {})]
        if missing:
            errors.append(f"{a['name']}: data is missing keys {missing}")
        bad = 0
        for jp, e in _walk_evidence(doc.get("data", {})):
            for err in evv.iter_errors(e):
                bad += 1
                if bad <= 5:
                    errors.append(f"{a['name']}: evidence {jp}: {err.message}")
        if bad > 5:
            errors.append(f"{a['name']}: {bad - 5} more invalid evidence records")
    for name in required:
        if name not in seen:
            errors.append(f"manifest: artifact '{name}' not listed")
    return errors
