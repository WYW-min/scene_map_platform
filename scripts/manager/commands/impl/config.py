from __future__ import annotations

import argparse

from manager.commands.base import Command
from manager.config.commands import config_check
from manager.delivery.commands import config_export


class CheckConfigCommand(Command):
    name = "check-config"
    help = "生成并校验配置"
    description = "读取外层 TOML，生成 backend/frontend/docker 运行配置并做结构校验。"
    order = 20

    def configure_parser(self, parser: argparse.ArgumentParser) -> None:
        parser.add_argument("-c", "--config", default=None, help="配置文件路径，默认 config/dev.toml")

    def execute(self, args: argparse.Namespace) -> None:
        config_check(config_path=args.config)


class ConfigExportCommand(Command):
    name = "config-export"
    help = "导出配置交付物"
    description = "导出配置交付物。当前支持 nacos。"
    order = 30

    def configure_parser(self, parser: argparse.ArgumentParser) -> None:
        parser.add_argument(
            "target",
            nargs="?",
            default="nacos",
            choices=("nacos",),
            help="导出目标，默认 nacos",
        )
        parser.add_argument("-c", "--config", default=None, help="配置文件路径，默认 config/dev.toml")
        parser.add_argument("-o", "--output-dir", default=None, help="交付物输出目录")

    def execute(self, args: argparse.Namespace) -> None:
        config_export(args.target, config_path=args.config, output_dir=args.output_dir)


COMMANDS: tuple[Command, ...] = (CheckConfigCommand(), ConfigExportCommand())

__all__ = ["COMMANDS"]
