"""Rule-based parsing of direct commands such as "pick up the mug"."""

import re

_POLITE = r"(?:(?:please|robot|can you|could you|would you|i want you to|i need you to)\b[,\s]*)*"
_VERBS = "pick up|pick|grab|grasp|take|lift up|lift|fetch|get|bring|hand|give|pass|find"
_VERB = rf"(?:{_VERBS}|i need|i want)"
_RECEIVER = r"(?:\s+(?:me|us))?"
_ARTICLE = r"(?:(?:the|a|an|that|this|my)\s+)?"
_COMMAND = re.compile(rf"^{_POLITE}(?:{_VERB}\b{_RECEIVER}\s+)?{_ARTICLE}(?P<object>.+)$")
_INDIRECT = re.compile(r"(?:something|anything|(?:the |a |an )?(?:thing|object|tool|animal)\b)")
_ENDING = re.compile(r"(?:[,\s]+(?:please|up|for me|from the table|on the table))+$")


def parse_command(command: str) -> str:
    """Description of the object to pick up, to be used as a prompt for the detector.

    A command without a known verb is taken as the description itself.
    """
    text = re.sub(r"\s+", " ", command.strip().lower()).rstrip(".!? ")
    match = _COMMAND.match(_ENDING.sub("", text))
    if match is None:
        raise ValueError("the command is empty")
    return match["object"]


def names_no_object(request: str) -> bool:
    """Whether a parsed command only describes its object, like "something to drink from".

    A simple check of the first words. "The king of the jungle" is not recognized.
    """
    return _INDIRECT.match(request) is not None
