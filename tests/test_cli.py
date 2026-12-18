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


@pytest.mark.parametrize("command", ["scene", "perceive", "run", "benchmark"])
def test_unimplemented_commands_fail(command: str) -> None:
    result = runner.invoke(app, [command])
    assert result.exit_code == 1
    assert "not implemented" in result.output
