set shell := ["bash", "-lc"]

export UV_MANAGED_PYTHON := "1"

manager := "uv run python scripts/manage.py"

install target="all":
    {{manager}} install {{target}}

start mode="dev" target="all":
    {{manager}} start {{mode}} {{target}}

stop mode="dev" target="all":
    {{manager}} stop {{mode}} {{target}}

status mode="dev" target="all":
    {{manager}} status {{mode}} {{target}}

restart mode="dev" target="all":
    {{manager}} restart {{mode}} {{target}}

test target="all" suite="" selector="":
    {{manager}} test {{target}} {{suite}} {{selector}}

health:
    {{manager}} health dev

db-revision message:
    {{manager}} db-revision "{{message}}"

db-upgrade:
    {{manager}} db-upgrade

db-downgrade revision="-1":
    {{manager}} db-downgrade {{revision}}
