from __future__ import annotations

import argparse

from manager.commands.base import Command


class TestCommand(Command):
    name = "test"
    help = "运行测试"
    description = "运行测试并写入 logs/test。"
    order = 100

    def configure_parser(self, parser: argparse.ArgumentParser) -> None:
        from manager.testing.targets import available_test_targets

        targets = available_test_targets()
        parser.add_argument(
            "target",
            nargs="?",
            default="all",
            choices=targets,
            metavar="target",
            help=f"测试目标，默认 all；可选 {'/'.join(targets)}",
        )
        parser.add_argument("suite", nargs="?", default="", help="测试套件或文件分类，可留空")
        parser.add_argument("selector", nargs="?", default="", help="pytest/playwright 选择器，可留空")
        parser.add_argument("extra_args", nargs=argparse.REMAINDER, help="透传给底层测试命令的额外参数")

    def execute(self, args: argparse.Namespace) -> None:
        _run_test(args.target, args.suite, args.selector, args.extra_args)


def _run_test(target: str, suite: str, selector: str, extra_args: list[str]) -> None:
    from manager.testing import test

    test(target, suite, selector, extra_args)


COMMANDS: tuple[Command, ...] = (TestCommand(),)

__all__ = ["COMMANDS"]
