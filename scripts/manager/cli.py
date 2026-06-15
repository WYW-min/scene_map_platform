from __future__ import annotations

from manager.commands import build_parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    args._manager_execute(args)
