"""What is said to a person when something cannot be done."""


class Refused(Exception):
    """It cannot be done, and the text says why, in the language of the person."""


class Busy(Refused):
    """An agent is already working."""


class Spoiled(Refused):
    """What an agent has left cannot be collected: it counts as an attempt."""
