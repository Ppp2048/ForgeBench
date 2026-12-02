"""A trusted fixture failing to stage is not a valid model/control score."""

import json

import pytest

from forgebench.evaluation.failures import parse_trial


@pytest.mark.parametrize("error", ["RuntimeError", "ControlStagingError"])
def test_control_staging_fault_invalidates_nominal_reward(tmp_path, error):
    (tmp_path / "result.json").write_text(json.dumps({
        "id": "fixture-1", "agent_info": {"name": "forgebench-control"},
        "verifier_result": {"rewards": {"reward": 0.0}}, "reward_valid": True,
        "exception_info": {"exception_type": error,
                           "exception_message": "copying files into /app failed (exit 1): Permission denied"},
    }))
    result = parse_trial(tmp_path)
    assert result["outcome"] == "infrastructure"
    assert result["reward_valid"] is False
    assert result["category"] == "environment"


def test_other_agent_runtime_error_retains_ordinary_classification(tmp_path):
    (tmp_path / "result.json").write_text(json.dumps({
        "id": "fixture-2", "agent_info": {"name": "candidate"},
        "verifier_result": {"rewards": {"reward": 0.0}}, "reward_valid": True,
        "exception_info": {"exception_type": "RuntimeError",
                           "exception_message": "copying files into /app failed (exit 1): Permission denied"},
    }))
    result = parse_trial(tmp_path)
    assert result["outcome"] == "fail"
    assert result["reward_valid"] is True
    assert result["category"] == "tool-use"
