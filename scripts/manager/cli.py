from __future__ import annotations

import argparse

from . import services


def main() -> None:
    parser = argparse.ArgumentParser(prog="scene-map-manager")
    sub = parser.add_subparsers(dest="command", required=True)

    for name in ("install",):
        p = sub.add_parser(name)
        p.add_argument("target", nargs="?", default="all")

    for name in ("start", "stop", "status", "restart"):
        p = sub.add_parser(name)
        p.add_argument("mode", choices=("dev", "prod"))
        p.add_argument("target", nargs="?", default="all")

    p = sub.add_parser("test")
    p.add_argument("target", nargs="?", default="all")
    p.add_argument("suite", nargs="?", default="")
    p.add_argument("selector", nargs="?", default="")

    p = sub.add_parser("health")
    p.add_argument("mode", nargs="?", default="dev", choices=("dev", "prod"))

    p = sub.add_parser("db-revision")
    p.add_argument("message")

    sub.add_parser("db-upgrade")

    p = sub.add_parser("db-downgrade")
    p.add_argument("revision", nargs="?", default="-1")

    args = parser.parse_args()
    match args.command:
        case "install":
            services.install(args.target)
        case "start":
            services.start(args.mode, args.target)
        case "stop":
            services.stop(args.mode, args.target)
        case "status":
            services.status(args.mode, args.target)
        case "restart":
            services.stop(args.mode, args.target)
            services.start(args.mode, args.target)
        case "test":
            services.test(args.target, args.suite, args.selector)
        case "health":
            services.health(args.mode)
        case "db-revision":
            services.db_revision(args.message)
        case "db-upgrade":
            services.db_upgrade()
        case "db-downgrade":
            services.db_downgrade(args.revision)
