import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from langgrasp import __version__
from langgrasp.cli import app

runner = CliRunner()


def test_version() -> None:
    result = runner.invoke(app, ["--version"])
    assert result.exit_code == 0
    assert result.output.strip() == f"langgrasp {__version__}"


def test_help_lists_commands() -> None:
    result = runner.invoke(app, ["--help"])
    assert result.exit_code == 0
    for command in ("scene", "perceive", "run", "benchmark"):
        assert command in result.output


@pytest.mark.needs_assets
def test_run_rejects_object_that_is_not_in_the_scene() -> None:
    result = runner.invoke(app, ["run", "--scene", "0", "--object", "piano"])
    assert result.exit_code == 2


@pytest.mark.needs_assets
def test_oracle_benchmark_writes_results(tmp_path: Path) -> None:
    out = tmp_path / "result.json"
    result = runner.invoke(
        app, ["benchmark", "oracle", "--scenes", "1", "--workers", "1", "--out", str(out)]
    )
    assert result.exit_code == 0, result.output
    data = json.loads(out.read_text())
    assert data["overall"]["episodes"] == len(data["episodes"]) > 0


def test_run_needs_exactly_one_target() -> None:
    assert runner.invoke(app, ["run"]).exit_code == 2
    assert runner.invoke(app, ["run", "--command", "grab it", "--object", "mug"]).exit_code == 2
