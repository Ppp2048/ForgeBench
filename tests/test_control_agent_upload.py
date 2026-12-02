"""Verify the scope and ordering of scripted control staging without a container."""

import asyncio
import os
import stat
from types import SimpleNamespace

import pytest

from forgebench.evaluation.control_agents import ControlStagingError, PartialAgent, STAGE


class RecordingEnvironment:
    def __init__(self, fail_step=None):
        self.calls = []
        self.fail_step = fail_step

    async def upload_dir(self, source_dir, target_dir):
        if os.name == "posix":
            assert stat.S_IMODE(source_dir.stat().st_mode) == 0o700
        assert (source_dir / "app" / "labels.py").read_text() == "label = 'Tea'\n"
        self.calls.append(("upload", target_dir))

    async def exec(self, command, user):
        self.calls.append((user, command))
        failed = self.fail_step is not None and command.startswith(self.fail_step)
        return SimpleNamespace(return_code=1 if failed else 0, stdout="", stderr="fixture error" if failed else "")


@pytest.mark.parametrize("fail_step", [None, "chmod", "cp"])
def test_control_upload_hands_only_its_private_stage_to_agent_and_cleans_up(fail_step):
    env = RecordingEnvironment(fail_step)
    agent = object.__new__(PartialAgent)  # File-transfer helper needs no Harbor trial context.
    transfer = agent.write_files(env, {"app/labels.py": "label = 'Tea'\n"})
    if fail_step:
        action = "preparing control upload" if fail_step == "chmod" else "copying files into /app"
        with pytest.raises(ControlStagingError, match=f"{action} failed .*fixture error"):
            asyncio.run(transfer)
    else:
        asyncio.run(transfer)

    expected = [
        ("upload", STAGE),
        ("root", f"chmod -R u=rwX,go= {STAGE} && chown -R agent:agent {STAGE}"),
    ]
    if fail_step != "chmod":
        expected.append(("agent", f"cp -R {STAGE}/. /app/"))
    expected.append(("root", f"rm -rf {STAGE}"))
    assert env.calls == expected
