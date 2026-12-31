"""What GitHub would do with a text, as far as the tests need it: which part of it is code, and what is alive in the rest.

It does not look at how the program writes: it reads what comes out, with the rules of CommonMark for code and for the escaped signs.
"""

import re

PIECE = re.compile(r"\\.|`+|[^\\`]+|\\")
FENCE = re.compile(r"(?ms)^(`{3,})(\w*)\n(.*?)\n\1$")
# What the factory itself writes, and is not of anybody else
OWN = re.compile(r"</?details>|</?summary>|<!-- project-factory: [^>]* -->")
ALIVE = {
    "an image or a link": re.compile(r"\]\(|\]\[|!\["),
    "a tag": re.compile(r"<"),
    "an address": re.compile(r"(?i)(https?|ftp):|www\.\w"),
    "a mention": re.compile(r"@"),
    "a block that takes the rest": re.compile(r"~~~"),
    "an issue": re.compile(r"(?i)#\d|\bgh-\d"),
    "a formula": re.compile(r"\$"),
    "a sign of code without its pair": re.compile(r"`"),
}


def blocks(text: str) -> list[tuple[str, str]]:
    """Each fenced block: its language, and what is in it."""
    return [(found[2], found[3]) for found in FENCE.finditer(text)]


def without_code(text: str) -> str:
    """The text that GitHub interprets. A sign of code that has no pair stays, so that it can be seen."""
    said = []
    # In a table each cell is read alone: a «|» opens another one also inside of code
    text = re.sub(r"(?m)^\|.*", lambda row: re.sub(r"(?<!\\)\|", "\n", row[0]), FENCE.sub("", text))
    for line in text.split("\n"):  # here no text goes on in the next line, and code does not go from one to another
        place = 0
        while found := PIECE.match(line, place):
            piece, place = found[0], found.end()
            if piece[0] == "`" and (closes := re.compile(rf"(?<!`){piece}(?!`)").search(line, place)):
                piece, place = " code ", closes.end()
            said.append(piece)
        said.append("\n")
    return "".join(said)


def alive(interpreted: str) -> list[str]:
    """What would do something when a person opens it, in a text that is already without code."""
    plain = re.sub(r"\\[\[\]!<`]", "", OWN.sub("", interpreted))  # escaped, these are only signs. A «@» or a «$» does the same with «\\»
    return [name for name, sign in ALIVE.items() if sign.search(plain)]
