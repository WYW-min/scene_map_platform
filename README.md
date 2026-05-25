# 场景地图标注平台

当前版本推进到 `标准规则库` 提测版。前端页面风格和应用外壳参考 `https://git.niimbot.info/data001/labelweb`，业务对象、状态、权限、接口和数据口径以 `scene_map_docs/开发设计文档.md` 为准。

## 当前范围

当前已实现 `信息配置 / 项目信息`、`信息配置 / 场景信息` 与 `标准规则库` 的基础闭环：

- 项目列表、筛选、详情、新增、编辑、启用、停用、软删除。
- 项目负责人和创建人来自认证中心应用用户快照；mock 与 unified 认证适配器对外接口一致。
- 项目依赖数据源接入 ClickHouse，字段元数据支持数据库快照兜底。
- 场景信息按一级分类、二级分类、三级分类三层实体持久化，支持列表筛选、候选查询、新增向导、编辑三级分类、删除三级分类和 Excel 导入校验/写入。
- 标准规则库按规则主体、规则版本、规则项三层持久化，支持列表筛选、详情、快速创建、编辑生成新版本、发布、下线、删除策略和 Excel 导入校验/写入。
- 项目删除已增加场景分类引用保护；三级分类被标准规则引用时拒绝删除。
- 权限按认证中心菜单、按钮、接口资源归一化，当前覆盖项目信息、场景信息和标准规则库。
- 业务操作审计日志和服务运行实例记录已落库，运行实例记录由配置开关控制。

## 技术栈

- 前端：Vue3 + TypeScript + Vite + Ant Design Vue。
- 后端：FastAPI + SQLAlchemy + Alembic。
- 数据库：MySQL 作为业务库，ClickHouse 作为外部数据源元数据来源。
- 认证：支持本地 mock 认证和统一认证中心 unified 适配器。
- 本地脚手架：根目录 `just` + Python manager 负责渲染本地环境变量、启动本地服务和执行自动化测试。

## 目录导读

```text
backend/                 FastAPI 服务、Alembic 迁移、后端测试
frontend/                Vue 前端、静态文件服务镜像、前端测试
config/dev.toml          本地开发脚手架配置入口
config/bootstrap.env.schema.toml
                         bootstrap、本地密钥和本地测试变量契约
db/ddl/                 DMS 建表 SQL 生成产物目录，SQL 不提交
docker/                  本地 gateway 模拟和 docker compose 开发脚手架
scripts/manager/         本地启动、测试、配置渲染脚本
tests/                   跨前后端 smoke/e2e 和外部连通性测试
docs/                    部署、认证、运维变量和开发记录
```

## 本地启动

首次准备：

```bash
just install all
just check-config
```

热更新开发模式：

```bash
just start local
just status
just stop
```

容器化验证模式：

```bash
just start docker
just status
just stop
```

`just start local` 会以本机进程启动 backend 和 frontend，并用一个 nginx 容器模拟运维统一网关。`just start docker` 会启动 backend、frontend、gateway 三个独立容器，用于提测前验证 Dockerfile 和容器拓扑。

默认本地地址：

```text
frontend Vite:    http://127.0.0.1:5173
backend FastAPI:  http://127.0.0.1:8000
local gateway:    http://10.10.13.107:8080
```

本地配置由 manager 渲染到 `backend/.generated/bootstrap.env`、`backend/.generated/backend.<toml|json|yaml>`、`frontend/.generated/env` 和 `docker/.generated/env`。后端只读取 bootstrap env，再通过 local 或 nacos 配置适配器读取完整配置；`provider=nacos` 时，生成的 `backend.<format>` 可作为录入 Nacos 的样例。运行态索引写入 `.generated/runtime.json`，日志写入 `logs/<run_id>/`，并通过 `logs/backend.log`、`logs/frontend.log` 指向当前热更新日志。

`just start` 默认使用 `./config/dev.toml` 生成配置并启动；`just restart` 默认使用上次启动记录的 `run_config_path` 重新生成配置并重启。需要临时手工调整 `.generated`、`backend/.generated`、`frontend/.generated` 或 `docker/.generated` 下的产物进行验证时，可使用 `-nog`、`--no-generate` 或 `--skip-generate` 复用已有生成文件；此时会沿用 `.generated/runtime.json` 中记录的 `generated_config_path`。`-nog` 与 `--config` 互斥：

```bash
just start local --no-generate
just restart --no-generate
```

`just stop` 和 `just status` 只根据当前运行态停止或查看服务，不会重新生成配置。

查看本地运行日志：

```bash
just logs
just logs frontend
just logs gateway -n 300
just logs backend -nof
```

`just logs` 默认查看 backend 最近 200 行并实时刷新；`frontend` 查看前端日志，`gateway` 查看本地模拟网关或 docker gateway 容器日志，`-nof` / `--no-follow` 只查看尾部不持续刷新。

`just check-config`、`just start`、`just restart` 可通过 `--config` 指定本地原始配置文件：

```bash
just check-config --config ./config/dev.toml
just start local --config ./config/dev.toml
just restart --config ./config/dev.toml
```

清理生成物：

```bash
just clear
```

`just clear` 会停止当前本地运行形态，并清理 `.generated/`、各发布单元 `.generated/`、`logs/`、`db/ddl/*.sql`、前端 `dist/`、测试报告和缓存；不会删除 `backend/.env`、`node_modules`、`.venv` 或环境变量契约文档。

## 测试

开发自测建议执行：

```bash
just test all
just test backend api test_projects.py -q
just test backend api test_scene_categories.py -q
just test backend api test_standard_rules.py -q
just test frontend unit projects.api.test.ts
just test frontend unit sceneCategories.api.test.ts
just test frontend unit standardRules.api.test.ts
just test frontend pages ProjectInformationPage.test.ts
just test frontend pages SceneInformationPage.test.ts
just test frontend pages StandardRulePage.test.ts
just test backend external test_unified_auth_contract.py -q
just test smoke
just test e2e
```

测试分层：

```text
backend/tests                         后端单元、API、适配器、外部契约测试
frontend/tests                        前端 API 封装、页面组件、路由和交互测试
tests/external_connectivity.py        外部连通性测试
tests/smoke/information_project.*     项目信息真实链路只读冒烟
tests/smoke/information_scene.*       场景信息真实链路只读冒烟
tests/smoke/standard_rule.*           标准规则库真实链路只读冒烟
tests/e2e/information_project.*       项目信息真实链路新增、编辑、停用、删除回归
tests/e2e/information_scene.*         场景信息真实链路新增、编辑、导入、删除和权限回归
tests/e2e/standard_rule.*             标准规则库状态机、导入和权限回归
```

根级 `smoke/e2e` 只作为提测前本地自测，强制使用真实统一认证中心和真实 ClickHouse。`e2e` 会写入并清理项目信息、场景信息、标准规则库测试数据，不面向正式测试/生产环境执行。

`just test` 支持把尾部参数继续传给测试命令，例如：

```bash
just test backend external test_unified_auth_contract.py -s -rs
just test backend external -- -s
```

## 数据库

当前 Alembic head 为 `20260519_001`。本地升级：

```bash
just db-upgrade
just db-upgrade --config ./config/dev.toml
```

测试/生产数据库建表通过 DMS 执行 SQL，不直接运行 Alembic。生成当前最新版本空库初始化 SQL：

```bash
just db-ddl
```

生成从已落库版本升级到当前最新版本的增量 SQL：

```bash
just db-ddl upgrade 20260515_006
```

默认产物写入 `db/ddl/`，`head` 会解析为具体 Alembic 版本号，例如 `init_schema_20260519_001.sql`。`db/ddl/*.sql` 是生成产物，不提交源码仓库；DMS 执行约定见 `db/ddl/README.md`。

## 部署交付

正式测试/生产发布由运维分别基于以下文件构建镜像：

```text
backend/Dockerfile
frontend/Dockerfile
```

测试/生产不读取根目录 `config/dev.toml`、`.generated/`、`just` 或外层 Python manager。发布平台只需要直接注入 Nacos bootstrap 环境变量和 Secret；完整清单见：

```text
docs/部署环境变量说明.md
docs/运维环境变量清单.md
```

部署拓扑：

```text
浏览器 -> 运维统一网关
  /    -> frontend 容器
  /api -> backend 容器
```

前后端可以部署在不同主机。后端完整运行配置从 Nacos 读取，其中 `app.public_base_url` 必须配置为浏览器访问平台的统一网关外部入口，认证中心回调 URL 也应注册到该入口下的 `/api/auth/callback`。

frontend 镜像内部的 nginx 只服务 Vite 构建后的 `dist/`，不代理 `/api`，也不是平台统一网关。frontend 容器内部固定监听 `8080`；业务 API 使用相对路径 `/api`，由运维统一网关转发到 backend。

backend 容器内部固定监听 `8000`，该端口由 `backend/Dockerfile` 直接声明，不通过 Nacos、`backend.<format>` 或环境变量配置。本地 `config/dev.toml` 中的 `local.hot_reload.backend_port` 只服务本机热更新进程和本地 gateway 转发。

## 关键文档

```text
docs/部署环境变量说明.md                    测试/生产部署边界和变量说明
docs/运维环境变量清单.md                    由 config/bootstrap.env.schema.toml 生成的运维录入清单
docs/认证配置建议_信息配置-项目信息.md      当前模块认证中心菜单、按钮、接口配置建议
docs/认证配置建议_信息配置-场景信息.md      场景信息认证中心菜单、按钮、接口配置建议
docs/认证配置建议_标准规则库.md            标准规则库认证中心菜单、按钮、接口配置建议
docs/认证中心注册配置.md                    开发/测试/生产认证中心应用注册建议
docs/记录.md                                已固化的设计经验、命名规则和测试口径
docs/命令使用说明.md                        just 启停、配置、日志、测试、数据库命令说明
tests/README.md                             根级 smoke/e2e 用例说明
config/README.md                            本地配置和环境变量契约说明
```
