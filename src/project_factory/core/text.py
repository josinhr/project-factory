"""Texts that an agent may have written."""

import re
from collections.abc import Iterable
from typing import Any


def clean(text: str) -> str:
    """Without colours or orders for the terminal."""
    return "".join(c for c in re.sub(r"\x1b\[[\d;]*m", "", text) if c.isprintable() or c in "\n\t")


def clean_all(data: Any) -> Any:
    if isinstance(data, str):
        return clean(data)
    if isinstance(data, list):
        return [clean_all(x) for x in data]
    return {key: clean_all(value) for key, value in data.items()} if isinstance(data, dict) else data


def names(files: Iterable[str]) -> str:
    """File names, to show them. One can have any letter, also a new line."""
    return ", ".join("".join(c if c.isprintable() else "·" for c in file) for file in files)


def short(text: str, most: int, end: int = 0) -> str:
    """What was code still is. `end`: the letters of its end that also stay."""
    if len(text) <= most:
        return text
    start, last = text[: most - end], text[len(text) - end :]
    if (space := start.rfind(" ")) > len(start) // 2:  # with a very long word, in the middle of it
        start = start[:space]
    return f"{start}{'`' * (start.count('`') % 2)}…{'`' * (last.count('`') % 2)}{last}"
