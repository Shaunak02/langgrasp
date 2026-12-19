import pytest

from langgrasp.language.command import names_no_object, parse_command
from langgrasp.language.reasoning import parse_names


@pytest.mark.parametrize(
    ("command", "expected"),
    [
        ("pick up the mug", "mug"),
        ("Pick up the green mug.", "green mug"),
        ("please grab a pair of red scissors", "pair of red scissors"),
        ("Could you please hand me the can opener?", "can opener"),
        ("give me the jar of instant coffee, please", "jar of instant coffee"),
        ("pick the hammer up", "hammer"),
        ("take the pill bottle from the table", "pill bottle"),
        ("screwdriver with a blue handle", "screwdriver with a blue handle"),
        ("  toy   rhino ", "toy rhino"),
        ("hand me something to drink from", "something to drink from"),
    ],
)
def test_parse_command(command: str, expected: str) -> None:
    assert parse_command(command) == expected


def test_empty_command_is_rejected() -> None:
    with pytest.raises(ValueError, match="empty"):
        parse_command("  ")


@pytest.mark.parametrize(
    ("request_text", "expected"),
    [
        ("something to drink from", True),
        ("the thing with caffeine in it", True),
        ("the animal that died out millions of years ago", True),
        ("mug", False),
        ("screwdriver with a blue handle", False),
        ("toolbox", False),
    ],
)
def test_names_no_object(request_text: str, expected: bool) -> None:
    assert names_no_object(request_text) is expected


@pytest.mark.parametrize(
    ("answer", "expected"),
    [
        ("cup, glass, bottle", ["cup", "glass", "bottle"]),
        (" **Mug**, mug, cup.\nBecause tea is hot", ["mug", "cup"]),
        ("a, b, c, d", ["a", "b", "c"]),
        ("", []),
        (" , ", []),
    ],
)
def test_parse_names(answer: str, expected: list[str]) -> None:
    assert parse_names(answer) == expected
