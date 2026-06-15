from __future__ import annotations

import argparse

from manager.commands.base import Command
from manager.tasks import database


class DbRevisionCommand(Command):
    name = "db-revision"
    help = "生成迁移草稿"
    description = "创建 Alembic migration 草稿，message 会作为迁移说明。"
    order = 130

    def configure_parser(self, parser: argparse.ArgumentParser) -> None:
        parser.add_argument("message", help="迁移说明，例如 add_scene_category_status")
        parser.add_argument("-c", "--config", default=None, help="配置文件路径，默认 config/dev.toml")

    def execute(self, args: argparse.Namespace) -> None:
        database.db_revision(args.message, config_path=args.config)


class DbUpgradeCommand(Command):
    name = "db-upgrade"
    help = "执行数据库升级"
    description = "执行 Alembic upgrade。"
    order = 140

    def configure_parser(self, parser: argparse.ArgumentParser) -> None:
        parser.add_argument("-c", "--config", default=None, help="配置文件路径，默认 config/dev.toml")

    def execute(self, args: argparse.Namespace) -> None:
        database.db_upgrade(config_path=args.config)


class DbDowngradeCommand(Command):
    name = "db-downgrade"
    help = "回滚数据库迁移"
    description = "执行 Alembic downgrade。默认回滚一个版本。"
    order = 150

    def configure_parser(self, parser: argparse.ArgumentParser) -> None:
        parser.add_argument("revision", nargs="?", default="-1", help="目标版本，默认 -1")
        parser.add_argument("-c", "--config", default=None, help="配置文件路径，默认 config/dev.toml")

    def execute(self, args: argparse.Namespace) -> None:
        database.db_downgrade(args.revision, config_path=args.config)


class DbDdlCommand(Command):
    name = "db-ddl"
    help = "导出数据库 DDL"
    description = "导出初始化或指定升级迁移涉及的 DDL，便于审阅和运维执行。"
    order = 160

    def configure_parser(self, parser: argparse.ArgumentParser) -> None:
        parser.add_argument("mode", nargs="?", default="init", choices=("init", "upgrade"), help="导出模式")
        parser.add_argument("revisions", nargs="*", help="upgrade 模式下指定的迁移版本")
        parser.add_argument("-c", "--config", default=None, help="配置文件路径，默认 config/dev.toml")
        parser.add_argument("-o", "--output-dir", default=None, help="DDL 输出目录")

    def execute(self, args: argparse.Namespace) -> None:
        database.db_ddl(
            args.mode,
            revisions=args.revisions,
            config_path=args.config,
            output_dir=args.output_dir,
        )

COMMANDS: tuple[Command, ...] = (
    DbRevisionCommand(),
    DbUpgradeCommand(),
    DbDowngradeCommand(),
    DbDdlCommand(),
)

__all__ = ["COMMANDS"]
