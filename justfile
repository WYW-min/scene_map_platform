set shell := ["bash", "-lc"]
set positional-arguments

export UV_MANAGED_PYTHON := "1"

manager := "uv run python scripts/manage.py"

install target="all":
    {{manager}} install {{target}}

config-check *args:
    {{manager}} config-check {{args}}

check_config *args:
    {{manager}} config-check {{args}}

env-check *args:
    {{manager}} env-check {{args}}

clear:
    {{manager}} clear

start kind="local" *args:
    {{manager}} start {{kind}} {{args}}

stop:
    {{manager}} stop

status:
    {{manager}} status

restart *args:
    {{manager}} restart {{args}}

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
