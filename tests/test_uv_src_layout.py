from types import SimpleNamespace

from forgebench.harbor.environment import Stack, agent_dockerfile
from forgebench.tasks import profiles


def test_root_uv_source_layout_uses_the_checkout_and_formats_only_changed_files(tmp_path):
    (tmp_path / "pyproject.toml").write_text(
        '[project]\nname = "cli-tool"\n'
        '[build-system]\nbuild-backend = "flit_core.buildapi"\nrequires = ["flit_core>=3.11,<4"]\n',
        encoding="utf-8",
    )
    (tmp_path / "uv.lock").touch()
    (tmp_path / "tests").mkdir()
    package = tmp_path / "src" / "cli_tool"
    package.mkdir(parents=True)
    (package / "__init__.py").touch()
    intel = SimpleNamespace(a={"tech": {"package_managers": []}})

    profile = profiles.detect(intel, tmp_path, "cli-tool")
    assert profile.project_dir == "."
    assert profile.env() == {"PYTHONPATH": "/work/src"}
    _, recipe = profile.image_spec(tmp_path, tmp_path / "deps")
    assert f"--no-deps {profiles.FLIT_CORE}" in recipe
    assert f"cd /work/. && {profiles.UV_EDITABLE_INSTALL} && python -m pytest" in profile.test_script(None)

    files = ["src/cli_tool/core.py", "tests/test_feature.py", "README.md"]
    paths = "src/cli_tool/core.py tests/test_feature.py"
    assert profile.format_script(files) == (
        f"cd /work/. && (ruff check --fix --no-cache {paths}; ruff format --no-cache {paths})"
    )
    assert profile.lint_script(files) == (
        f"cd /work/. && ruff check --no-cache {paths} && ruff format --no-cache --check {paths}"
    )

    stack = Stack({"profile": profile.to_json(), "test_env": profile.env()}, recipe)
    assert stack.test_env == {"PYTHONPATH": "/app/src"}
    assert agent_dockerfile(stack, "cli-tool").endswith(f"RUN {profiles.UV_EDITABLE_INSTALL}\n")
