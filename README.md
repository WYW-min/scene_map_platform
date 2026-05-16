# 场景地图标注平台

当前版本为 `信息配置-项目信息` 提测版。前端页面风格和应用外壳参考 `https://git.niimbot.info/data001/labelweb`，业务对象、状态、权限、接口和数据口径以 `scene_map_docs/开发设计文档.md` 为准。

## 当前范围

本次提测聚焦 `信息配置 / 项目信息`：

- 项目列表、筛选、详情、新增、编辑、启用、停用、软删除。
- 项目负责人和创建人来自认证中心应用用户快照；mock 与 unified 认证适配器对外接口一致。
- 项目依赖数据源接入 ClickHouse，字段元数据支持数据库快照兜底。
- 权限按认证中心菜单、按钮、接口资源归一化，当前只配置和校验项目信息权限。
- 业务操作审计日志和服务运行实例记录已落库，运行实例记录由配置开关控制。

`场景信息` 相关代码和测试骨架已在仓库中作为下一阶段基础，但不是本次提测范围。当前真实认证契约不授予 `menu.information.scenes`，前端不会向已配置的项目信息角色暴露场景信息入口。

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
config/env.schema.toml   backend/frontend 环境变量契约
docker/                  本地 gateway 模拟和 docker compose 开发脚手架
scripts/manager/         本地启动、测试、配置渲染脚本
tests/                   跨前后端 smoke/e2e 和外部连通性测试
docs/                    部署、认证、运维变量和开发记录
```

## 本地启动

首次准备：

```bash
just install all
just env-check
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

本地环境变量由 manager 渲染到 `backend/.generated/env`、`frontend/.generated/env` 和 `docker/.generated/env`。运行态索引写入 `.generated/runtime.json`，日志写入 `logs/<run_id>/`，并通过 `logs/backend.log`、`logs/frontend.log` 指向当前热更新日志。

清理生成物：

```bash
just clear
```

`just clear` 会停止当前本地运行形态，并清理 `.generated/`、各发布单元 `.generated/`、`logs/`、前端 `dist/`、测试报告和缓存；不会删除 `backend/.env`、`node_modules`、`.venv` 或环境变量契约文档。

## 测试

项目信息提测前建议执行：

```bash
just test all
just test backend api test_projects.py -q
just test frontend unit projects.api.test.ts
just test frontend pages ProjectInformationPage.test.ts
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
tests/e2e/information_project.*       项目信息真实链路新增、编辑、停用、删除回归
```

根级 `smoke/e2e` 只作为提测前本地自测，强制使用真实统一认证中心和真实 ClickHouse。`e2e` 会写入并清理项目信息测试数据，不面向正式测试/生产环境执行。

`just test` 支持把尾部参数继续传给测试命令，例如：

```bash
just test backend external test_unified_auth_contract.py -s -rs
just test backend external -- -s
```

## 数据库

当前 Alembic head 为 `20260515_006`。本地升级：

```bash
just db-upgrade
```

测试/生产数据库迁移不依赖根目录 manager。正式发布时，应在 backend 镜像或等价后端运行环境中注入同名环境变量后执行 Alembic `upgrade head`。

## 部署交付

正式测试/生产发布由运维分别基于以下文件构建镜像：

```text
backend/Dockerfile
frontend/Dockerfile
```

测试/生产不读取根目录 `config/dev.toml`、`.generated/`、`just` 或外层 Python manager。发布平台需要直接注入环境变量和 Secret；完整清单见：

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

前后端可以部署在不同主机。`APP_PUBLIC_BASE_URL` 必须配置为浏览器访问平台的统一网关外部入口，认证中心回调 URL 也应注册到该入口下的 `/api/auth/callback`。

frontend 镜像内部的 nginx 只服务 Vite 构建后的 `dist/`，不代理 `/api`，也不是平台统一网关。frontend 当前只需要 `FRONTEND_STATIC_SERVER_PORT`；业务 API 使用相对路径 `/api`，由运维统一网关转发到 backend。

## 关键文档

```text
docs/部署环境变量说明.md                    测试/生产部署边界和变量说明
docs/运维环境变量清单.md                    由 config/env.schema.toml 生成的运维录入清单
docs/认证配置建议_信息配置-项目信息.md      当前模块认证中心菜单、按钮、接口配置建议
docs/认证中心注册配置.md                    开发/测试/生产认证中心应用注册建议
docs/记录.md                                已固化的设计经验、命名规则和测试口径
tests/README.md                             根级 smoke/e2e 用例说明
config/README.md                            本地配置和环境变量契约说明
```
