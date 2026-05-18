from __future__ import annotations

import argparse

from . import services

START_KINDS = ("local", "docker")


def main() -> None:
    parser = argparse.ArgumentParser(prog="scene-map-manager")
    sub = parser.add_subparsers(dest="command", required=True)

    for name in ("install",):
        p = sub.add_parser(name)
        p.add_argument("target", nargs="?", default="all")

    p = sub.add_parser("config-check")
    p.add_argument("-c", "--config", default=None)

    p = sub.add_parser("env-check")
    p.add_argument("-c", "--config", default=None)

    sub.add_parser("clear")

    p = sub.add_parser("start")
    p.add_argument("kind", nargs="?", default="local", choices=START_KINDS)
    p.add_argument("-nog", "--no-generate", "--skip-generate", action="store_true")
    p.add_argument("-c", "--config", default=None)

    for name in ("stop", "status"):
        sub.add_parser(name)

    p = sub.add_parser("restart")
    p.add_argument("-nog", "--no-generate", "--skip-generate", action="store_true")
    p.add_argument("-c", "--config", default=None)

    p = sub.add_parser("test")
    p.add_argument("target", nargs="?", default="all")
    p.add_argument("suite", nargs="?", default="")
    p.add_argument("selector", nargs="?", default="")
    p.add_argument("extra_args", nargs=argparse.REMAINDER)

    p = sub.add_parser("health")

    p = sub.add_parser("db-revision")
    p.add_argument("message")

    sub.add_parser("db-upgrade")

    p = sub.add_parser("db-downgrade")
    p.add_argument("revision", nargs="?", default="-1")

    args = parser.parse_args()
    match args.command:
        case "install":
            services.install(args.target)
        case "config-check":
            services.config_check(config_path=args.config)
        case "env-check":
            services.env_check(config_path=args.config)
        case "clear":
            services.clear()
        case "start":
            services.start(args.kind, generate=not args.no_generate, config_path=args.config)
        case "stop":
            services.stop()
        case "status":
            services.status()
        case "restart":
            services.restart(generate=not args.no_generate, config_path=args.config)
        case "test":
            services.test(args.target, args.suite, args.selector, args.extra_args)
        case "health":
            services.health()
        case "db-revision":
            services.db_revision(args.message)
        case "db-upgrade":
            services.db_upgrade()
        case "db-downgrade":
            services.db_downgrade(args.revision)
