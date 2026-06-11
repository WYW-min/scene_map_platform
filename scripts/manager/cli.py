from __future__ import annotations

import argparse

from . import services

START_KINDS = ("local", "docker")


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="scene-map-manager",
        description="场景地图平台本地开发与验证命令入口。",
        epilog=(
            "常用示例:\n"
            "  just start local                    启动本地热更新模式\n"
            "  just start docker                   启动容器化验证模式\n"
            "  just test backend                   运行后端测试\n"
            "  just test smoke                     运行最小冒烟测试\n"
            "  just logs gateway -n 100 -nof       查看 gateway 最近 100 行日志\n"
            "  just check-config -c config/dev.toml 生成并校验配置\n"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    sub = parser.add_subparsers(dest="command", required=True, title="commands")

    p = sub.add_parser(
        "install",
        help="安装依赖",
        description="安装项目依赖。target 可选 all/backend/frontend。",
    )
    p.add_argument("target", nargs="?", default="all", help="安装目标，默认 all")

    p = sub.add_parser(
        "check-config",
        help="生成并校验配置",
        description="读取外层 TOML，生成 backend/frontend/docker 运行配置并做结构校验。",
    )
    p.add_argument("-c", "--config", default=None, help="配置文件路径，默认 config/dev.toml")

    sub.add_parser(
        "clear",
        help="清理本地生成物",
        description="清理 manager 生成的本地运行态、日志或临时文件。",
    )

    p = sub.add_parser(
        "start",
        help="启动服务",
        description=(
            "启动平台服务。local 为本机热更新模式；docker 为 backend/frontend/gateway "
            "全部容器化验证模式。"
        ),
    )
    p.add_argument(
        "kind",
        nargs="?",
        default="local",
        choices=START_KINDS,
        help="启动模式：local=热更新，docker=容器化验证；默认 local",
    )
    p.add_argument(
        "-nog",
        "--no-generate",
        "--skip-generate",
        action="store_true",
        help="复用已生成配置；docker 模式会校验 gateway upstream 是否为容器地址",
    )
    p.add_argument("-c", "--config", default=None, help="配置文件路径，默认 config/dev.toml")

    sub.add_parser("stop", help="停止服务", description="停止当前记录的 local/docker 运行态。")
    sub.add_parser("status", help="查看状态", description="查看当前运行模式、入口地址和服务状态。")

    p = sub.add_parser(
        "logs",
        help="查看日志",
        description="查看 backend/frontend/gateway 日志。docker 模式读取容器日志，local 模式读取本地日志文件。",
    )
    p.add_argument(
        "target",
        nargs="?",
        default="backend",
        choices=("backend", "frontend", "gateway"),
        help="日志目标，默认 backend",
    )
    p.add_argument("-n", "--lines", type=int, default=200, help="显示最近多少行，默认 200")
    p.add_argument("-nof", "--no-follow", action="store_true", help="只输出一次，不持续跟随")

    p = sub.add_parser(
        "restart",
        help="重启服务",
        description="按当前运行模式重启服务；可通过 -c 切换配置文件。",
    )
    p.add_argument(
        "-nog",
        "--no-generate",
        "--skip-generate",
        action="store_true",
        help="复用已生成配置，不重新渲染配置文件",
    )
    p.add_argument("-c", "--config", default=None, help="配置文件路径，默认沿用当前运行态")

    p = sub.add_parser(
        "test",
        help="运行测试",
        description=(
            "运行测试并写入 logs/test。target 常用值：all/backend/frontend/smoke/e2e/"
            "external/lint。suite/selector 用于进一步限定测试范围。"
        ),
    )
    p.add_argument("target", nargs="?", default="all", help="测试目标，默认 all")
    p.add_argument("suite", nargs="?", default="", help="测试套件或文件分类，可留空")
    p.add_argument("selector", nargs="?", default="", help="pytest/playwright 选择器，可留空")
    p.add_argument("extra_args", nargs=argparse.REMAINDER, help="透传给底层测试命令的额外参数")

    p = sub.add_parser(
        "fmt",
        help="格式化/静态检查",
        description="运行格式化或静态检查辅助命令。target 可选 all/backend/manager。",
    )
    p.add_argument(
        "target",
        nargs="?",
        default="all",
        choices=("all", "backend", "manager"),
        help="格式化目标，默认 all",
    )

    sub.add_parser("health", help="健康检查", description="检查当前服务健康状态和关键外部依赖。")

    p = sub.add_parser(
        "db-revision",
        help="生成迁移草稿",
        description="创建 Alembic migration 草稿，message 会作为迁移说明。",
    )
    p.add_argument("message", help="迁移说明，例如 add_scene_category_status")
    p.add_argument("-c", "--config", default=None, help="配置文件路径，默认 config/dev.toml")

    p = sub.add_parser("db-upgrade", help="执行数据库升级", description="执行 Alembic upgrade。")
    p.add_argument("-c", "--config", default=None, help="配置文件路径，默认 config/dev.toml")

    p = sub.add_parser(
        "db-downgrade",
        help="回滚数据库迁移",
        description="执行 Alembic downgrade。默认回滚一个版本。",
    )
    p.add_argument("revision", nargs="?", default="-1", help="目标版本，默认 -1")
    p.add_argument("-c", "--config", default=None, help="配置文件路径，默认 config/dev.toml")

    p = sub.add_parser(
        "db-ddl",
        help="导出数据库 DDL",
        description="导出初始化或指定升级迁移涉及的 DDL，便于审阅和运维执行。",
    )
    p.add_argument("mode", nargs="?", default="init", choices=("init", "upgrade"), help="导出模式")
    p.add_argument("revisions", nargs="*", help="upgrade 模式下指定的迁移版本")
    p.add_argument("-c", "--config", default=None, help="配置文件路径，默认 config/dev.toml")
    p.add_argument("-o", "--output-dir", default=None, help="DDL 输出目录")

    args = parser.parse_args()
    match args.command:
        case "install":
            services.install(args.target)
        case "check-config":
            services.config_check(config_path=args.config)
        case "clear":
            services.clear()
        case "start":
            services.start(args.kind, generate=not args.no_generate, config_path=args.config)
        case "stop":
            services.stop()
        case "status":
            services.status()
        case "logs":
            services.logs(args.target, lines=args.lines, follow=not args.no_follow)
        case "restart":
            services.restart(generate=not args.no_generate, config_path=args.config)
        case "test":
            services.test(args.target, args.suite, args.selector, args.extra_args)
        case "fmt":
            services.fmt(args.target)
        case "health":
            services.health()
        case "db-revision":
            services.db_revision(args.message, config_path=args.config)
        case "db-upgrade":
            services.db_upgrade(config_path=args.config)
        case "db-downgrade":
            services.db_downgrade(args.revision, config_path=args.config)
        case "db-ddl":
            services.db_ddl(
                args.mode,
                revisions=args.revisions,
                config_path=args.config,
                output_dir=args.output_dir,
            )
