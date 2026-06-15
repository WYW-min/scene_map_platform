from __future__ import annotations

from abc import ABC, abstractmethod
from typing import ClassVar, Generic, TypeVar

from manager.common.constants import RuntimeKind

IdentifierT = TypeVar("IdentifierT")


class RuntimeStatusProbe(ABC, Generic[IdentifierT]):
    kind: ClassVar[RuntimeKind]

    @abstractmethod
    def is_running(self, identifier: IdentifierT) -> bool:
        raise NotImplementedError

    @abstractmethod
    def state(self, identifier: IdentifierT) -> str:
        raise NotImplementedError
