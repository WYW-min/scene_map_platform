# 配置说明

`config/dev.toml` 是本地开发脚手架的默认取值入口，按语义拆成六个顶级域：

- `meta.*`：配置档案自身信息，例如环境名和说明。
- `secrets.*`：本地密钥文件来源声明，不进入后端运行配置。
- `manager.*`：只服务外层 manager，包括本机端口、容器名、gateway 模拟和 Docker Compose 上游。
- `startup.*`：后端启动配置。`provider=local` 读取本地生成的 `backend.<format>`；`provider=nacos` 从 Nacos 读取完整后端配置。
- `runtime.*`：后端完整运行配置的原始来源，manager 会按 `startup.backend.format` 渲染为 `backend/.generated/backend.<toml|json|yaml>`；Nacos 模式下该文件作为录入 Nacos 的样例。
- `test.*`：本地自动化测试配置，不进入后端运行配置。

文件顶部的 `[startup]` 选择配置适配器：

- `provider = "local"`：manager 会把 `runtime.*` 编译为 `backend/.generated/backend.<format>`，并在 `backend/.generated/bootstrap.env` 中指向这个本地配置文件。
- `provider = "nacos"`：manager 会在 `backend/.generated/bootstrap.env` 中写入 Nacos bootstrap 变量；同时仍会把 `runtime.*` 编译为 `backend/.generated/backend.<format>`，作为录入 Nacos 的配置样例。此时后端运行只读取 Nacos，不读取本地生成配置。

敏感值不直接写入 `config/dev.toml`。当前过渡期仍通过 `*_env` 声明密钥名，实际值可以来自当前 shell 环境变量、`[secrets].path` 指定的密钥文件，或兼容入口 `backend/.env`。

真实数据库密码、统一认证 secret、ClickHouse 密码等优先放在 `[secrets].path` 指定的密钥文件中，也可以继续兼容 `backend/.env` 或当前 shell 环境变量。正式测试/生产部署不读取本目录配置，由运维平台注入 Nacos bootstrap 环境变量，完整后端运行配置存放在 Nacos。

配置边界必须保持清晰：

- `config/dev.toml`：本地配置源，内部用 `meta.*`、`secrets.*`、`manager.*`、`startup.*`、`runtime.*`、`test.*` 区分配置档案、密钥来源、外层编排、后端启动、后端运行和测试配置。
- `config/secret/dev.toml`：本机密钥推荐入口，不提交。例如 `SCENE_MAP_MYSQL_PASSWORD`、`SCENE_MAP_CLICKHOUSE_PASSWORD`、`SCENE_MAP_AUTH_CLIENT_SECRET`、`NACOS_ACCESS_KEY`、`NACOS_SECRET_KEY`。
- `backend/.env`：本机密钥兼容入口，后续不再推荐作为主要人工配置入口。
- `config/bootstrap.env.schema.toml`：bootstrap、本地密钥和本地测试变量契约。它不描述完整后端运行配置；完整后端运行配置由 `backend.<format>` / Nacos 配置和 `Settings` 校验。
- `backend/.generated/bootstrap.env`：由 manager 自动生成，告诉后端使用 local 或 nacos 配置适配器，以及适配器启动所需的最小变量。
- `backend/.generated/backend.<toml|json|yaml>`：由 manager 根据 `config/dev.toml` 和敏感环境变量自动生成。local 模式下它是本地后端实际读取的完整运行配置；nacos 模式下它是可复制到 Nacos 的配置样例。不手工编辑，不提交；该文件可能包含已解析后的密钥值。
- `frontend/.generated/env`：由 manager 自动生成，作为本地 frontend Vite 进程或容器环境变量文件。
- `docker/.generated/env`：由 manager 自动生成，作为本地 Docker Compose gateway 环境变量文件，不提交。
- `.generated/runtime.json`：由 manager 自动生成，记录本机脚手架运行态，例如 env 路径、run_id、run_kind、进程日志 pattern。

不要在 `backend/.env` 中重复维护 `MYSQL_HOST`、`MYSQL_DATABASE`、`CLICKHOUSE_HOST` 等运行拓扑配置。日常启动、测试和本地数据库迁移命令应通过 `just`/manager 执行，由 manager 注入 `backend/.generated/bootstrap.env` 并让后端 local 配置适配器读取 `backend/.generated/backend.<format>`。

`dev.toml` 中的 `username_env`、`password_env`、`client_id_env`、`client_secret_env` 表示“从哪个环境变量读取敏感值”。变量名应与正式部署保持一致，例如统一使用 `SCENE_MAP_MYSQL_USER`、`SCENE_MAP_AUTH_CLIENT_ID`。

后端配置读取链路为：

```text
bootstrap env -> ConfigProvider(local|nacos) -> ConfigParser(toml|json|yaml) -> Settings 校验
```

`ConfigProvider` 只负责从 local 文件或 Nacos 获取配置文本；`ConfigParser` 由 `SCENE_MAP_BACKEND_CONFIG_FORMAT` 选择 `toml/json/yaml` 解析方式，解析后的字典再进入 `Settings`。

开发环境的统一入口地址显式配置在 `runtime.app.public_base_url`，对应后端 `Settings` 的 `APP_PUBLIC_BASE_URL`。本地启动时，该地址的端口需要和 `manager.gateway.port` 保持一致；测试/生产则填写运维统一网关外部入口。

后端容器内部监听端口固定为 `8000`，frontend 容器内部监听端口固定为 `8080`，二者属于镜像启动契约，不进入 `runtime.*`、`backend.<format>` 或 Nacos 配置。`manager.run.local.backend_port` 和 `manager.run.local.frontend_port` 只用于本地热更新模式下 backend/frontend 进程监听端口，以及本地 gateway 转发到这些进程的端口。

`test.*` 只服务本地自动化测试，不进入 `backend.<format>`、Nacos 后端运行配置或后端 `Settings`。当前 `test.auth.unified.accounts` 显式声明真实认证中心契约测试使用哪些角色账号，以及这些账号从密钥文件、`backend/.env` 或当前 shell 的哪些环境变量读取。manager 会把配置中的 `username_env`、`password_env` 映射为测试代码使用的 `SCENE_MAP_AUTH_TEST_<ROLE>_USERNAME/PASSWORD`，因此后续更换本地变量名时只需要调整 `test.*`。

`runtime.datasource` 使用连接注册表配置。`runtime.datasource.default_connection` 指定默认连接编码，`runtime.datasource.connections.<connection_code>` 配置具体连接；每个连接通过 `provider` 选择数据源适配实现，当前支持 `static` 和 `clickhouse`。ClickHouse 连接使用 `root` 表示数据库名，并通过 `host`、`port`、`username_env`、`password_env` 和 `request_timeout` 配置连接。本地会写入 `backend.<format>`；测试/生产应写入 Nacos 后端配置。项目数据源表只保存 `connection_code` 和 `source_identifier`，不保存连接密钥。

`runtime.database.provider` 用于选择业务数据库适配实现，当前默认 `mysql`，本地可选 `sqlite`。`runtime.database.mysql` 用于配置 MySQL 连接；`runtime.database.sqlite.path` 用于配置 SQLite 本地落盘路径。

`runtime.file_storage.provider` 用于选择当前环境唯一启用的文件/对象存储适配实现，当前支持 `local` 和 `oss`。文件读、写、删和后台清理都使用当前全局 provider；`scm_file_asset.storage_provider` 仅记录文件创建时的存储来源，用于排查和迁移筛选，不参与读取路由。`runtime.file_storage.upload_max_size` 用于控制单文件上传大小，支持 `10M`、`10MB`、`1024K`、`1G` 这类容量字符串；当前场景图片类型固定为 jpg/jpeg/png，不开放配置。`runtime.file_storage.local.root` 用于配置本地对象存储根目录。`runtime.file_storage.oss.root` 用于配置 OSS 的 `bucket/key-prefix`，例如非生产桶下的 `scene-map-nonprod/fat`；`runtime.file_storage.oss.endpoint`、`access_key_id_env`、`access_key_secret_env` 和 `connect_timeout` 用于配置 OSS 连接。测试/生产接入 OSS 后，应在 Nacos 后端配置中切换为 `file_storage.provider = "oss"` 并补齐 `file_storage.oss` 配置。

`runtime.file_asset_cleanup` 用于配置通用文件资产后台清理。`scan_interval` 表示多久执行一轮扫描，`unreferenced_retention` 表示文件断开业务引用后至少保留多久才允许物理删除，二者使用时间字符串，支持 `S/M/H/D/W/m/Y`，分别表示秒、分钟、小时、天、周、月、年。第一版仅清理已经没有场景图片绑定关系的 `scm_file_asset` 对象；后台清理不暴露用户操作入口，不需要额外按钮或接口权限。

`runtime.import_job_item_cleanup` 用于配置通用导入任务明细暂存数据的后台清理。`scan_interval` 表示多久执行一轮扫描，`finished_item_retention` 表示导入任务进入终态后明细至少保留多久，二者使用时间字符串，支持 `S/M/H/D/W/m/Y`。清理只删除 `scm_import_job_item`，保留 `scm_import_job` 导入历史，并且始终按整 job 清理。

`runtime.annotation_sampling` 用于控制数据标注样本抽取。`max_sample_count` 是单次新建标注批次允许抽取的最大样本数；`candidate_multiplier` 是 ClickHouse 保存抽样时的候选池倍率，即先取 `limit_count * candidate_multiplier` 条候选，再在候选池内随机抽取 `limit_count` 条。

`runtime.auth.provider` 用于选择身份权限适配实现，当前支持 `mock` 和 `unified`。`runtime.auth.unified` 用于配置统一认证中心地址、超时和客户端密钥来源。本地会写入 `backend.<format>`；测试/生产应写入 Nacos 后端配置。

`runtime.dependency_health` 用于配置运行期外部依赖定时健康检查。检查范围和启动期一致：当前启用适配器中继承 `ExternalDependencyProvider` 的实现会进入健康检查，例如 `database(mysql)`、`config(nacos)`、`auth(unified)`、`datasource(clickhouse)`，后续 OSS 接入后还会包含 `file_storage(oss)`。`local`、`mock`、`static`、`sqlite` 属于本地/模拟实现，不参与外部依赖健康检查。`check_interval` 控制实际检查频率；`check_timeout` 控制单个外部依赖健康检查的超时时间，不影响正常业务请求超时；`success_log_interval` 和 `failure_log_interval` 控制持续健康/持续失败日志的最小记录间隔，不要求是检查间隔的整数倍，实际日志会落在达到最小间隔后的下一轮检查完成时。状态从失败恢复健康时立即记录 `success`，从健康变为失败时立即记录 `warning`。

本地需要模拟生产 Nacos 时，将 `startup.provider` 改为 `nacos`，按 Nacos 实际支持能力设置 `startup.backend.format` 为 `json` 或 `yaml`，并填写 `[startup.nacos]` 的地址、命名空间、Group、Data ID；敏感鉴权值推荐放在 `[secrets].path` 指定的密钥文件中，也兼容 `backend/.env`。鉴权方式三选一且不能混用：不鉴权、`NACOS_USERNAME/NACOS_PASSWORD`、`NACOS_ACCESS_KEY/NACOS_SECRET_KEY`。如生产只使用阿里云 AK/SK 鉴权，则在基础 Nacos 地址、命名空间、Group、Data ID 外额外注入 `NACOS_ACCESS_KEY` 和 `NACOS_SECRET_KEY` 即可。

`runtime.runtime_instance.db_log_enabled` 用于控制后端是否向 `sys_log_runtime_instance` 写入服务运行实例记录。该开关只影响运行实例表，不影响 `audit_operation_log` 业务操作审计日志。`heartbeat_interval` 控制心跳写入间隔，`stale_after` 控制视图推断 stale 的过期窗口。

新增或调整 bootstrap、本地密钥或本地测试变量后，执行 `just check-config`。它会刷新 `backend/.env.example`、`frontend/.env.example`、`docs/运维环境变量清单.md`，并检查后端配置适配器 bootstrap 变量、`Settings` 与 provider 配置映射、manager 渲染变量、frontend 静态服务变量和本地 Node 侧测试变量是否仍然对齐。

`just check-config` 和 `just start` 不传 `--config` 时默认读取 `./config/dev.toml`；`just restart` 不传 `--config` 时默认读取当前运行态记录的 `run_config_path`。使用自定义配置启动后，manager 会把配置路径写入 `.generated/runtime.json`，后续 `just stop` 和 `just status` 会按当前运行态记录的配置路径识别端口和容器名。

不需要运维注入但仍被代码统一引用的内部常量保留在 `Settings` 的 `ClassVar` 中，例如 ClickHouse 协议固定为 `http`、平台会话 Cookie 名固定为 `scene_map_session`、当前后端服务名固定为 `backend`。

本地启动形态分两种：

- `just start local`：热更新模式，backend 和 frontend 是本机进程，gateway 是 nginx 容器。
- `just start docker`：容器化验证模式，backend、frontend、gateway 都是独立容器。

`just start` 默认使用 `./config/dev.toml` 重新生成本地配置产物，并按 `manager.default_run_kind` 选择启动形态；显式执行 `just start local` 或 `just start docker` 时会覆盖该默认值。`just restart` 默认使用运行态记录的 `run_config_path` 重新生成并重启。追加 `-nog`、`--no-generate` 或 `--skip-generate` 时，会直接使用现有生成文件，适合验证手工修改后的生成产物；此时配置来源沿用运行态记录的 `generated_config_path`。`-nog` 与 `--config` 互斥。`just stop` 和 `just status` 不执行配置生成，只读取当前运行态。

本地 gateway 只用于开发时模拟运维统一网关的 `/` 和 `/api` 路由。热更新模式默认上游为：

```text
/    -> host.docker.internal:<manager.run.local.frontend_port>
/api -> host.docker.internal:<manager.run.local.backend_port>
```

容器化验证模式默认上游为：

```text
/    -> frontend:8080
/api -> backend:8000
```

Docker 模式下 backend/frontend 的 `8000`、`8080` 只存在于 Docker 内部网络，不映射到宿主机；宿主机只暴露 `manager.gateway.port`。因此 `manager` 中不再维护 backend/frontend 容器端口，只保留 gateway 入口、容器名称和热更新端口。

正式测试/生产发布时，运维分别基于 `backend/Dockerfile` 和 `frontend/Dockerfile` 构建镜像，并在发布平台注入 Nacos bootstrap 环境变量，同时在统一网关配置路由。完整后端运行配置维护在 Nacos。根目录 `config/dev.toml`、`config/bootstrap.env.schema.toml`、`.generated/`、`backend/.generated/`、`frontend/.generated/`、`docker/.generated/` 和外层 Python manager 不需要进入正式容器，也不应作为正式发布依赖。

正式环境只有运维统一网关入口需要暴露给浏览器。backend 和 frontend 容器只需要被统一网关在内网访问；如果前后端在不同主机，运维网关需要分别能访问 frontend 和 backend 的容器端口。

注意区分两个 nginx 语义：

- `docker/nginx/gateway.conf.template`：仅本地开发脚手架使用的 gateway 容器配置，用来模拟运维统一网关。
- `frontend/static-server/default.conf`：frontend 镜像内部静态文件服务配置，固定监听 `8080`，只服务 Vite 构建后的 `dist/`，不代理 `/api`，不是平台统一网关。

测试/生产数据库建表与升级通过 DMS 执行 SQL，不直接在目标环境运行 Alembic。开发侧使用 `just db-ddl` 从 Alembic 迁移脚本导出 SQL，产物默认写入 `db/ddl/`。完整部署变量清单见 `docs/运维环境变量清单.md`，部署边界说明见 `docs/部署环境变量说明.md`。

清理本地生成物时使用 `just clear`。该命令会先停止当前本地运行形态，再删除 `.generated/`、`backend/.generated/`、`frontend/.generated/`、`docker/.generated/`、`logs/`、前端构建产物、测试报告和缓存；不会删除 `backend/.env`、`node_modules`、`.venv`、`config/bootstrap.env.schema.toml` 或由 schema 生成的运维清单。
