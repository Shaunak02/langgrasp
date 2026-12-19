"""Turn a request such as "something to drink from" into object names for the detector."""

from typing import Protocol

from langgrasp.perception.base import Image

MAX_NAMES = 3

INSTRUCTION = (
    "You help a robot find objects. Reply with up to three short names of things that fit the "
    "request, best first, separated by commas."
)
# They show the model the expected format. None of these objects is used in the simulation.
EXAMPLES = (
    ("something to write with", "pen, pencil, marker"),
    ("something to sweep the floor", "broom, brush"),
    ("the animal that gives us milk", "cow, goat"),
)


class Reasoner(Protocol):
    def name_objects(self, request: str, rgb: Image | None = None) -> list[str]:
        """Names of objects that fit the request, best first. The image is optional."""
        ...


def parse_names(answer: str) -> list[str]:
    """Names from the first line of an answer, without repetitions."""
    lines = answer.strip().splitlines()
    names = [name.strip(" .*\"'").lower() for name in lines[0].split(",")] if lines else []
    return list(dict.fromkeys(name for name in names if name))[:MAX_NAMES]
