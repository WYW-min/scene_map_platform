# 配置说明

`config/dev.toml` 是本地开发脚手架的默认取值入口，按语义拆成三层：

- `config.*`：后端配置适配器 bootstrap。`provider=local` 读取本地生成的 `backend.toml`；`provider=nacos` 从 Nacos 读取完整后端配置。
- `local.*`：只服务本地 manager，包括本机端口、容器名、gateway 模拟和 Docker Compose 上游。
- `runtime.*`：后端完整运行配置的原始来源，manager 会渲染为 `backend/.generated/backend.toml`；Nacos 模式下该文件作为录入 Nacos `Data ID=backend` 的 TOML 样例。

文件顶部的 `[config]` 选择配置适配器：

- `provider = "local"`：manager 会把 `runtime.*` 编译为 `backend/.generated/backend.toml`，并在 `backend/.generated/bootstrap.env` 中指向这个本地配置文件。
- `provider = "nacos"`：manager 会在 `backend/.generated/bootstrap.env` 中写入 Nacos bootstrap 变量；同时仍会把 `runtime.*` 编译为 `backend/.generated/backend.toml`，作为录入 Nacos `Data ID=backend` 的 TOML 样例。此时后端运行只读取 Nacos，不读取本地 `backend.toml`。

敏感值不直接写入 `config/dev.toml`，而是通过 `*_env` 指向 `backend/.env` 或当前 shell 环境变量。

真实数据库密码、统一认证 secret、ClickHouse 密码等放在 `backend/.env` 或当前 shell 环境变量中。正式测试/生产部署不读取本目录配置，由运维平台注入 Nacos bootstrap 环境变量，完整后端运行配置存放在 Nacos。

配置边界必须保持清晰：

- `config/dev.toml`：本地配置源，内部用 `config.*`、`local.*`、`runtime.*` 区分 bootstrap、本地脚手架和后端运行配置。
- `config/nacos_dev.toml`：本地模拟正式 Nacos 读取路径的联调配置示例，只保存非敏感地址、命名空间、Group 和 Data ID；账号、密码、AK/SK 仍从 `backend/.env` 或当前 shell 环境读取。
- `backend/.env`：只保存本机密钥，例如 `SCENE_MAP_MYSQL_PASSWORD`、`SCENE_MAP_CLICKHOUSE_PASSWORD`、`SCENE_MAP_AUTH_CLIENT_SECRET`、`NACOS_ACCESS_KEY`、`NACOS_SECRET_KEY`。
- `config/bootstrap.env.schema.toml`：bootstrap、本地密钥和本地测试变量契约。它不描述完整后端运行配置；完整后端运行配置由 `backend.toml` / Nacos TOML 和 `Settings` 校验。
- `backend/.generated/bootstrap.env`：由 manager 自动生成，告诉后端使用 local 或 nacos 配置适配器，以及适配器启动所需的最小变量。
- `backend/.generated/backend.toml`：由 manager 根据 `config/dev.toml` 和敏感环境变量自动生成。local 模式下它是本地后端实际读取的完整运行配置；nacos 模式下它是可复制到 Nacos `Data ID=backend` 的配置样例。不手工编辑，不提交；该文件可能包含已解析后的密钥值。
- `frontend/.generated/env`：由 manager 自动生成，作为本地 frontend Vite 进程或容器环境变量文件。
- `docker/.generated/env`：由 manager 自动生成，作为本地 Docker Compose gateway 环境变量文件，不提交。
- `.generated/runtime.json`：由 manager 自动生成，记录本机脚手架运行态，例如 env 路径、run_id、run_kind、进程日志 pattern。

不要在 `backend/.env` 中重复维护 `MYSQL_HOST`、`MYSQL_DATABASE`、`CLICKHOUSE_HOST` 等运行拓扑配置。日常启动、测试和本地数据库迁移命令应通过 `just`/manager 执行，由 manager 注入 `backend/.generated/bootstrap.env` 并让后端 local 配置适配器读取 `backend/.generated/backend.toml`。

`dev.toml` 中的 `username_env`、`password_env`、`client_id_env`、`client_secret_env` 表示“从哪个环境变量读取敏感值”。变量名应与正式部署保持一致，例如统一使用 `SCENE_MAP_MYSQL_USER`、`SCENE_MAP_AUTH_CLIENT_ID`。

后端配置读取链路为：

```text
bootstrap env -> ConfigProvider(local|nacos) -> backend config -> Settings 校验
```

开发环境的统一入口地址由 `runtime.app.public_host` 和 `local.gateway.port` 推导生成，默认使用 `http`。如需非 HTTP 协议，可额外配置 `runtime.app.public_scheme`。入口端口只需要维护 `local.gateway.port`。

`runtime.datasource.provider` 用于选择数据源适配实现，当前支持 `static` 和 `clickhouse`。本地会写入 `backend.toml`；测试/生产应写入 Nacos 后端配置。

`runtime.auth.provider` 用于选择身份权限适配实现，当前支持 `mock` 和 `unified`。本地会写入 `backend.toml`；测试/生产应写入 Nacos 后端配置。

`runtime.dependency_health` 用于配置运行期外部依赖定时健康检查。检查范围和启动期一致：MySQL 必查；config 只检查 `nacos`，auth 只检查 `unified`，datasource 只检查 `clickhouse`。`local`、`mock`、`static` 属于本地/模拟实现，不参与外部依赖健康检查。`interval_seconds` 控制实际检查频率；`success_log_interval_seconds` 和 `failure_log_interval_seconds` 控制持续健康/持续失败日志的最小记录间隔，不要求是检查间隔的整数倍，实际日志会落在达到最小间隔后的下一轮检查完成时。状态从失败恢复健康时立即记录 `success`，从健康变为失败时立即记录 `warning`。

本地需要模拟生产 Nacos 时，将 `config.provider` 改为 `nacos`，并填写 `[config.nacos]` 的地址、命名空间、Group、Data ID；敏感鉴权值仍放在 `backend/.env`。鉴权方式三选一且不能混用：不鉴权、`NACOS_USERNAME/NACOS_PASSWORD`、`NACOS_ACCESS_KEY/NACOS_SECRET_KEY`。如生产只使用阿里云 AK/SK 鉴权，则在基础 Nacos 地址、命名空间、Group、Data ID 外额外注入 `NACOS_ACCESS_KEY` 和 `NACOS_SECRET_KEY` 即可。

`runtime.runtime_instance.enabled` 用于控制后端是否向 `sys_log_runtime_instance` 写入服务运行实例记录。该开关只影响运行实例表，不影响 `audit_operation_log` 业务操作审计日志。`heartbeat_interval_seconds` 控制心跳写入间隔，`stale_after_seconds` 控制视图推断 stale 的过期窗口。

新增或调整 bootstrap、本地密钥或本地测试变量后，执行 `just check-config`。它会刷新 `backend/.env.example`、`frontend/.env.example`、`docs/运维环境变量清单.md`，并检查后端配置适配器 bootstrap 变量、`Settings` 与 provider 配置映射、manager 渲染变量、frontend 静态服务变量和本地 Node 侧测试变量是否仍然对齐。`just env-check` 仅作为旧命令别名保留。

`just check-config` 和 `just start` 不传 `--config` 时默认读取 `./config/dev.toml`；`just restart` 不传 `--config` 时默认读取当前运行态记录的 `run_config_path`。使用自定义配置启动后，manager 会把配置路径写入 `.generated/runtime.json`，后续 `just stop` 和 `just status` 会按当前运行态记录的配置路径识别端口和容器名。

不需要运维注入但仍被代码统一引用的内部常量保留在 `Settings` 的 `ClassVar` 中，例如 ClickHouse 协议固定为 `http`、平台会话 Cookie 名固定为 `scene_map_session`、当前后端服务名固定为 `backend`。

本地启动形态分两种：

- `just start local`：热更新模式，backend 和 frontend 是本机进程，gateway 是 nginx 容器。
- `just start docker`：容器化验证模式，backend、frontend、gateway 都是独立容器。

`just start` 默认使用 `./config/dev.toml` 重新生成本地配置产物并启动；`just restart` 默认使用运行态记录的 `run_config_path` 重新生成并重启。追加 `-nog`、`--no-generate` 或 `--skip-generate` 时，会直接使用现有生成文件，适合验证手工修改后的生成产物；此时配置来源沿用运行态记录的 `generated_config_path`。`-nog` 与 `--config` 互斥。`just stop` 和 `just status` 不执行配置生成，只读取当前运行态。

本地 gateway 只用于开发时模拟运维统一网关的 `/` 和 `/api` 路由。热更新模式默认上游为：

```text
/    -> host.docker.internal:<local.frontend.port>
/api -> host.docker.internal:<local.backend.port>
```

容器化验证模式默认上游为：

```text
/    -> frontend:<local.frontend.container_port>
/api -> backend:<local.backend.port>
```

正式测试/生产发布时，运维分别基于 `backend/Dockerfile` 和 `frontend/Dockerfile` 构建镜像，并在发布平台注入 Nacos bootstrap 环境变量，同时在统一网关配置路由。完整后端运行配置维护在 Nacos。根目录 `config/dev.toml`、`config/bootstrap.env.schema.toml`、`.generated/`、`backend/.generated/`、`frontend/.generated/`、`docker/.generated/` 和外层 Python manager 不需要进入正式容器，也不应作为正式发布依赖。

正式环境只有运维统一网关入口需要暴露给浏览器。backend 和 frontend 容器只需要被统一网关在内网访问；如果前后端在不同主机，运维网关需要分别能访问 frontend 和 backend 的容器端口。

注意区分两个 nginx 语义：

- `docker/nginx/gateway.conf.template`：仅本地开发脚手架使用的 gateway 容器配置，用来模拟运维统一网关。
- `frontend/static-server/default.conf.template`：frontend 镜像内部静态文件服务配置，只服务 Vite 构建后的 `dist/`，不代理 `/api`，不是平台统一网关。

测试/生产数据库建表与升级通过 DMS 执行 SQL，不直接在目标环境运行 Alembic。开发侧使用 `just db-ddl` 从 Alembic 迁移脚本导出 SQL，产物默认写入 `db/ddl/`。完整部署变量清单见 `docs/运维环境变量清单.md`，部署边界说明见 `docs/部署环境变量说明.md`。

清理本地生成物时使用 `just clear`。该命令会先停止当前本地运行形态，再删除 `.generated/`、`backend/.generated/`、`frontend/.generated/`、`docker/.generated/`、`logs/`、前端构建产物、测试报告和缓存；不会删除 `backend/.env`、`node_modules`、`.venv`、`config/bootstrap.env.schema.toml` 或由 schema 生成的运维清单。
