"""How an agent ends, whichever it is."""

from dataclasses import dataclass


@dataclass(frozen=True)
class End:
    """`kind`: done (`why` is its last message), failed (it counts as an attempt), quota, limit, account, broken or cut (they do not)."""

    kind: str
    why: str = ""
    back: float = 0  # when the quota comes back
