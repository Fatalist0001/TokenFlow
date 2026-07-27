from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Iterator, List, Optional


@dataclass(frozen=True)
class TokenEvent:
    token_id: int
    position: int


class TokenStream(ABC):
    @abstractmethod
    def __iter__(self) -> Iterator[TokenEvent]:
        ...

    @abstractmethod
    def close(self):
        ...


class ListTokenStream(TokenStream):
    def __init__(self, token_ids: List[int]):
        self._token_ids = token_ids
        self._closed = False

    def __iter__(self) -> Iterator[TokenEvent]:
        for i, tid in enumerate(self._token_ids):
            if self._closed:
                break
            yield TokenEvent(token_id=tid, position=i)

    def close(self):
        self._closed = True
