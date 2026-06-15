from __future__ import annotations

import argparse
from abc import ABC, abstractmethod
from typing import ClassVar


class Command(ABC):
    name: ClassVar[str]
    help: ClassVar[str]
    description: ClassVar[str]
    order: ClassVar[int]

    def configure_parser(self, _parser: argparse.ArgumentParser) -> None:
        return

    @abstractmethod
    def execute(self, args: argparse.Namespace) -> None:
        ...
