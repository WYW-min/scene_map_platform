from __future__ import annotations

import argparse
from collections.abc import Iterable

from manager.commands import impl
from manager.commands.base import Command
from manager.common.registry import ModuleConstantRegistry


class CommandRegistry(ModuleConstantRegistry[Command]):
    @classmethod
    def build(cls) -> "CommandRegistry":
        registry = cls(
            impl_package=impl,
            constant_name="COMMANDS",
            item_type=Command,
        )
        registry.discover()
        registry.validate_not_empty()
        registry.validate_command_orders()
        return registry

    def get_key(self, impl: Command) -> str:
        return impl.name

    def validate_impl(self, impl: Command) -> None:
        invalid_fields = [
            field_name
            for field_name in ("name", "help", "description")
            if not str(getattr(impl, field_name, "")).strip()
        ]
        if not isinstance(impl.order, int):
            invalid_fields.append("order")
        if invalid_fields:
            fields = ", ".join(invalid_fields)
            raise RuntimeError(f"Invalid manager command {impl.__class__.__name__}: {fields}")

    def validate_not_empty(self) -> None:
        if not self.keys():
            raise RuntimeError("No manager commands were discovered")

    def validate_command_orders(self) -> None:
        command_orders = tuple(command.order for command in self.values())
        duplicate_orders = sorted(
            {order for order in command_orders if command_orders.count(order) > 1}
        )
        if duplicate_orders:
            raise RuntimeError(
                f"Invalid manager command registry: duplicate_orders={duplicate_orders}"
            )

    def ordered_commands(self) -> tuple[Command, ...]:
        return tuple(sorted(self.values(), key=lambda command: command.order))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="scene-map-manager",
        description="场景地图平台本地开发与验证命令入口。",
        epilog=(
            "常用示例:\n"
            "  just start local                    启动本地热更新模式\n"
            "  just start docker                   启动容器化验证模式\n"
            "  just test backend                   运行后端测试\n"
            "  just test smoke                     运行最小冒烟测试\n"
            "  just logs server backend -n 100     查看服务后端日志\n"
            "  just config-export nacos -c config/fat.toml  导出 Nacos 配置包\n"
            "  just check-config -c config/dev.toml 生成并校验配置\n"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    subparsers = parser.add_subparsers(dest="command", required=True, title="commands")
    for command in command_registry():
        subparser = subparsers.add_parser(
            command.name,
            help=command.help,
            description=command.description,
        )
        command.configure_parser(subparser)
        subparser.set_defaults(_manager_execute=command.execute)
    return parser


def command_registry() -> tuple[Command, ...]:
    return CommandRegistry.build().ordered_commands()


def command_specs() -> Iterable[Command]:
    return command_registry()
