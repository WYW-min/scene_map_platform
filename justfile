set shell := ["bash", "-lc"]
set positional-arguments

export UV_MANAGED_PYTHON := "1"

manager := "uv run python scripts/manage.py"

install target="all":
    {{manager}} install {{target}}

env-check:
    {{manager}} env-check

clear:
    {{manager}} clear

start kind="local":
    {{manager}} start {{kind}}

stop:
    {{manager}} stop

status:
    {{manager}} status

restart:
    {{manager}} restart

test target="all" suite="" selector="" *args:
    {{manager}} test "$1" "$2" "$3" "${@:4}"

health:
    {{manager}} health

db-revision message:
    {{manager}} db-revision "{{message}}"

db-upgrade:
    {{manager}} db-upgrade

db-downgrade revision="-1":
    {{manager}} db-downgrade {{revision}}
