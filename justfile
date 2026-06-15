set shell := ["bash", "-lc"]
set positional-arguments

export UV_MANAGED_PYTHON := "1"

manager := "uv run python scripts/manage.py"

# 显示可用 just 命令。
default:
    @just --list

# 显示 manager 帮助；也可查看单个命令：`just help start`。
help command="":
    @if [[ -z "{{command}}" ]]; then \
        {{manager}} -h; \
        echo; \
        just --list; \
    else \
        {{manager}} "{{command}}" -h; \
    fi

# 安装项目依赖。target: all/backend/frontend。
install target="all":
    {{manager}} install {{target}}

# 生成并校验配置。
check-config *args:
    {{manager}} check-config {{args}}

# 导出配置交付物。示例：`just config-export nacos -c config/fat.toml`。
config-export target="nacos" *args:
    {{manager}} config-export {{target}} {{args}}

# 清理本地生成物和运行态文件。
clear:
    {{manager}} clear

# 启动服务。kind 可选：local 热更新，docker 容器化验证；不填时读取 manager.default_run_kind。
start *args:
    {{manager}} start {{args}}

# 停止当前 local/docker 运行态。
stop:
    {{manager}} stop

# 查看当前运行状态。
status:
    {{manager}} status

# 查看日志。示例：`just logs backend`、`just logs gateway -n 100 -nof`。
logs *args:
    {{manager}} logs {{args}}

# 重启当前运行态；支持透传 `-c` 等 manager 参数。
restart *args:
    {{manager}} restart {{args}}

# 运行测试。示例：`just test manager`、`just test backend`、`just test smoke`、`just test all`。
test target="all" suite="" selector="" *args:
    @{{manager}} test "$1" "$2" "$3" "${@:4}"

# 格式化/静态检查。target: all/backend/manager。
fmt target="all":
    {{manager}} fmt {{target}}

# 检查后端运行健康状态和关键依赖。
health:
    {{manager}} health

# 创建 Alembic 迁移草稿。
db-revision message *args:
    {{manager}} db-revision "{{message}}" {{args}}

# 执行 Alembic 数据库升级。
db-upgrade *args:
    {{manager}} db-upgrade {{args}}

# 回滚 Alembic 数据库迁移。
db-downgrade *args:
    {{manager}} db-downgrade {{args}}

# 导出数据库 DDL 快照。
db-ddl *args:
    {{manager}} db-ddl {{args}}
