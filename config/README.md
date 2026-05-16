# 配置说明

`config/dev.toml` 是本地开发脚手架的唯一取值入口，只保存非敏感拓扑配置，以及敏感值对应的环境变量名称。`config/env.schema.toml` 是环境变量契约入口，用于生成 `.env.example` 和运维环境变量清单。

真实数据库密码、统一认证 secret、ClickHouse 密码等放在 `backend/.env` 或当前 shell 环境变量中。正式测试/生产部署不读取本目录配置，由运维平台直接注入环境变量和 Secret。

配置边界必须保持清晰：

- `config/dev.toml`：本地端口、入口域名、数据库地址、数据库名、ClickHouse 地址、认证中心地址、provider 等非敏感拓扑。
- `backend/.env`：只保存本机密钥，例如 `SCENE_MAP_MYSQL_PASSWORD`、`SCENE_MAP_CLICKHOUSE_PASSWORD`、`SCENE_MAP_AUTH_CLIENT_SECRET`。
- `config/env.schema.toml`：backend/frontend 环境变量契约，描述变量归属、是否必填、是否敏感、默认值、示例值和说明。
- `backend/.generated/env`：由 manager 根据 `config/dev.toml` 和敏感环境变量自动生成，作为本地 backend 进程或容器环境变量文件，不手工编辑，不提交；该文件可能包含已解析后的密钥值。
- `frontend/.generated/env`：由 manager 自动生成，作为本地 frontend Vite 进程或容器环境变量文件。
- `docker/.generated/env`：由 manager 自动生成，作为本地 Docker Compose gateway 环境变量文件，不提交。
- `.generated/runtime.json`：由 manager 自动生成，记录本机脚手架运行态，例如 env 路径、run_id、run_kind、进程日志 pattern。

不要在 `backend/.env` 中重复维护 `MYSQL_HOST`、`MYSQL_DATABASE`、`CLICKHOUSE_HOST` 等拓扑配置。日常启动、测试和本地数据库迁移命令应通过 `just`/manager 执行，由 manager 注入 `backend/.generated/env`。

`dev.toml` 中的 `username_env`、`password_env`、`client_id_env`、`client_secret_env` 表示“从哪个环境变量读取敏感值”。变量名应与正式部署保持一致，例如统一使用 `SCENE_MAP_MYSQL_USER`、`SCENE_MAP_AUTH_CLIENT_ID`。

配置读取优先级为：

```text
manager 注入的进程环境变量 > backend/.env 密钥 > Settings 默认值
```

开发环境的统一入口地址由 `app.public_host` 和 `nginx.port` 推导生成，默认使用 `http`。如需非 HTTP 协议，可额外配置 `app.public_scheme`。入口端口只需要维护 `nginx.port`。

`datasource.provider` 用于选择数据源适配实现，当前支持 `static` 和 `clickhouse`。该配置会渲染为 `SCENE_MAP_DATASOURCE_PROVIDER` 供后端读取；该变量没有运行时默认值，测试/生产必须显式注入。

`auth.provider` 用于选择身份权限适配实现，当前支持 `mock` 和 `unified`。该配置会渲染为 `SCENE_MAP_AUTH_PROVIDER` 供后端读取；该变量没有运行时默认值，测试/生产必须显式注入。

`app.runtime_instance.enabled` 用于控制后端是否向 `sys_log_runtime_instance` 写入服务运行实例记录。该开关只影响运行实例表，不影响 `audit_operation_log` 业务操作审计日志。`heartbeat_interval_seconds` 控制心跳写入间隔，`stale_after_seconds` 控制视图推断 stale 的过期窗口。

新增或调整环境变量后，执行 `just env-check`。它会刷新 `backend/.env.example`、`frontend/.env.example`、`docs/运维环境变量清单.md`，并检查后端 `Settings` 的 `validation_alias`、manager 渲染变量、frontend 静态服务变量和本地 Node 侧测试变量是否仍与 `config/env.schema.toml` 对齐。

不需要运维注入但仍被代码统一引用的内部常量保留在 `Settings` 的 `ClassVar` 中，例如 ClickHouse 协议固定为 `http`、平台会话 Cookie 名固定为 `scene_map_session`、当前后端服务名固定为 `backend`。

本地启动形态分两种：

- `just start local`：热更新模式，backend 和 frontend 是本机进程，gateway 是 nginx 容器。
- `just start docker`：容器化验证模式，backend、frontend、gateway 都是独立容器。

本地 gateway 只用于开发时模拟运维统一网关的 `/` 和 `/api` 路由。热更新模式默认上游为：

```text
/    -> host.docker.internal:<frontend.port>
/api -> host.docker.internal:<backend.port>
```

容器化验证模式默认上游为：

```text
/    -> frontend:<frontend.container_port>
/api -> backend:<backend.port>
```

正式测试/生产发布时，运维分别基于 `backend/Dockerfile` 和 `frontend/Dockerfile` 构建镜像，并在发布平台注入环境变量，同时在统一网关配置路由。根目录 `config/dev.toml`、`config/env.schema.toml`、`.generated/`、`backend/.generated/`、`frontend/.generated/`、`docker/.generated/` 和外层 Python manager 不需要进入正式容器，也不应作为正式发布依赖。

正式环境只有运维统一网关入口需要暴露给浏览器。backend 和 frontend 容器只需要被统一网关在内网访问；如果前后端在不同主机，运维网关需要分别能访问 frontend 和 backend 的容器端口。

注意区分两个 nginx 语义：

- `docker/nginx/gateway.conf.template`：仅本地开发脚手架使用的 gateway 容器配置，用来模拟运维统一网关。
- `frontend/static-server/default.conf.template`：frontend 镜像内部静态文件服务配置，只服务 Vite 构建后的 `dist/`，不代理 `/api`，不是平台统一网关。

测试/生产数据库迁移不通过根目录 manager 执行，应由发布流程在 backend 镜像或等价后端运行环境中注入同名环境变量后执行 Alembic。完整部署变量清单见 `docs/运维环境变量清单.md`，部署边界说明见 `docs/部署环境变量说明.md`。

清理本地生成物时使用 `just clear`。该命令会先停止当前本地运行形态，再删除 `.generated/`、`backend/.generated/`、`frontend/.generated/`、`docker/.generated/`、`logs/`、前端构建产物、测试报告和缓存；不会删除 `backend/.env`、`node_modules`、`.venv`、`config/env.schema.toml` 或由 schema 生成的运维清单。
