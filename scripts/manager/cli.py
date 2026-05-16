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

    sub.add_parser("env-check")
    sub.add_parser("clear")

    p = sub.add_parser("start")
    p.add_argument("kind", nargs="?", default="local", choices=START_KINDS)

    for name in ("stop", "status", "restart"):
        sub.add_parser(name)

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
        case "env-check":
            services.env_check()
        case "clear":
            services.clear()
        case "start":
            services.start(args.kind)
        case "stop":
            services.stop()
        case "status":
            services.status()
        case "restart":
            services.restart()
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
