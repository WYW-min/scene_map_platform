from __future__ import annotations

import argparse

from manager.commands.base import Command
from manager.common.constants import LOG_TARGETS, RUN_MODES, LogScope
from manager import run


class StartCommand(Command):
    name = "start"
    help = "启动服务"
    description = "启动平台服务。local 为本机热更新模式；docker 为容器化验证模式。"
    order = 50

    def configure_parser(self, parser: argparse.ArgumentParser) -> None:
        parser.add_argument(
            "kind",
            nargs="?",
            default=None,
            choices=RUN_MODES,
            help="启动模式：local=热更新，docker=容器化验证；默认读取 manager.default_run_kind",
        )
        parser.add_argument(
            "-nog",
            "--no-generate",
            "--skip-generate",
            action="store_true",
            help="复用已生成配置；docker 模式会校验 gateway upstream 是否为容器地址",
        )
        parser.add_argument("-c", "--config", default=None, help="配置文件路径，默认 config/dev.toml")

    def execute(self, args: argparse.Namespace) -> None:
        run.start(args.kind, generate=not args.no_generate, config_path=args.config)


class StopCommand(Command):
    name = "stop"
    help = "停止服务"
    description = "停止当前记录的 local/docker 运行态。"
    order = 60

    def execute(self, _args: argparse.Namespace) -> None:
        run.stop()


class StatusCommand(Command):
    name = "status"
    help = "查看状态"
    description = "查看当前运行模式、入口地址和服务状态。"
    order = 70

    def execute(self, _args: argparse.Namespace) -> None:
        run.status()


class LogsCommand(Command):
    name = "logs"
    help = "查看日志"
    description = "查看 server/test 日志视图或指定 target 原始日志。"
    order = 80

    def configure_parser(self, parser: argparse.ArgumentParser) -> None:
        parser.add_argument(
            "scope",
            nargs="?",
            default=LogScope.SERVER.value,
            choices=(LogScope.SERVER.value, LogScope.TEST.value, *LOG_TARGETS),
            help="日志范围，默认 server；兼容旧写法 backend/frontend/gateway",
        )
        parser.add_argument("target", nargs="?", default="view", help="日志目标，默认 view")
        parser.add_argument("-n", "--lines", type=int, default=200, help="显示最近多少行，默认 200")
        parser.add_argument("-nof", "--no-follow", action="store_true", help="只输出一次，不持续跟随")

    def execute(self, args: argparse.Namespace) -> None:
        run.logs(args.scope, target=args.target, lines=args.lines, follow=not args.no_follow)


class RestartCommand(Command):
    name = "restart"
    help = "重启服务"
    description = "按当前运行模式重启服务；可通过 -c 切换配置文件。"
    order = 90

    def configure_parser(self, parser: argparse.ArgumentParser) -> None:
        parser.add_argument(
            "-nog",
            "--no-generate",
            "--skip-generate",
            action="store_true",
            help="复用已生成配置，不重新渲染配置文件",
        )
        parser.add_argument("-c", "--config", default=None, help="配置文件路径，默认沿用当前运行态")

    def execute(self, args: argparse.Namespace) -> None:
        run.restart(generate=not args.no_generate, config_path=args.config)


COMMANDS: tuple[Command, ...] = (
    StartCommand(),
    StopCommand(),
    StatusCommand(),
    LogsCommand(),
    RestartCommand(),
)

__all__ = ["COMMANDS"]
