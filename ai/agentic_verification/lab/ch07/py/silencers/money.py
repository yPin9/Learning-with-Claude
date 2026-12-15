from dataclasses import dataclass


@dataclass(frozen=True)
class Money:
    minor: int
    currency: str
