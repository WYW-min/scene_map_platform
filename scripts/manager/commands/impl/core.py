from __future__ import annotations

import argparse

from manager.commands.base import Command
from manager.tasks import ops


class InstallCommand(Command):
    name = "install"
    help = "安装依赖"
    description = "安装项目依赖。target 可选 all/backend/frontend。"
    order = 10

    def configure_parser(self, parser: argparse.ArgumentParser) -> None:
        parser.add_argument("target", nargs="?", default="all", help="安装目标，默认 all")

    def execute(self, args: argparse.Namespace) -> None:
        ops.install(args.target)


class ClearCommand(Command):
    name = "clear"
    help = "清理本地生成物"
    description = "清理 manager 生成的本地运行态、日志或临时文件。"
    order = 40

    def execute(self, _args: argparse.Namespace) -> None:
        ops.clear()


class FmtCommand(Command):
    name = "fmt"
    help = "格式化/静态检查"
    description = "运行格式化或静态检查辅助命令。target 可选 all/backend/manager。"
    order = 110

    def configure_parser(self, parser: argparse.ArgumentParser) -> None:
        parser.add_argument(
            "target",
            nargs="?",
            default="all",
            choices=("all", "backend", "manager"),
            help="格式化目标，默认 all",
        )

    def execute(self, args: argparse.Namespace) -> None:
        ops.fmt(args.target)


class HealthCommand(Command):
    name = "health"
    help = "健康检查"
    description = "检查当前服务健康状态和关键外部依赖。"
    order = 120

    def execute(self, _args: argparse.Namespace) -> None:
        ops.health()


COMMANDS: tuple[Command, ...] = (
    InstallCommand(),
    ClearCommand(),
    FmtCommand(),
    HealthCommand(),
)

__all__ = ["COMMANDS"]
