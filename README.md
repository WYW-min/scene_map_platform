# 场景地图标注平台

本仓库是场景地图标注平台的一期工程仓库，当前已进入信息配置模块的本地适配开发阶段。

## 当前边界

- 前端页面风格和应用外壳参考 `/home/wyw/code/labelweb` 产品原型。
- 业务内容、对象、状态、权限、接口和数据口径以 `scene_map_docs/开发设计文档.md` 为准。
- 初始开发顺序聚焦信息配置模块；当前已有 `场景信息` 本地 mock / 本地适配版。

## 技术栈

- 前端：Vue3 + TypeScript + Vite + Ant Design Vue。
- 后端：FastAPI + SQLAlchemy + Alembic。
- 入口：Docker Nginx 统一入口。
- 配置：`config/*.toml` 保存非敏感拓扑，真实密钥放在 `backend/.env` 或部署 Secret。

## 目录

```text
scene_map_platform/
  backend/
    migration/
  frontend/
  config/
  nginx/
  docker/
  scripts/
  tests/
  docs/
```

完整目录职责沿用开发设计文档第 7.2 节。

## 常用命令

```bash
just install all
just start dev all
just stop dev all
just restart dev all
just status dev all
just test all
just db-upgrade
```

`just start dev all` 会启动本地后端、前端，并尝试通过 Docker Compose 启动开发态 Nginx。运行态写入 `.generated/dev/runtime.json`，环境变量文件写入 `.generated/dev/env`，日志按 `logs/dev/<run_id>/` 分组。`runtime.json` 记录当前运行的 `run_id` 和各进程的 `log_pattern`；`logs/dev/backend.log`、`logs/dev/frontend.log` 是指向当前运行日志的兼容软链接。

开发态默认地址：

- 前端 Vite：`http://127.0.0.1:5173`
- 后端 FastAPI：`http://127.0.0.1:8000`
- 统一入口 Nginx：`http://10.10.13.107:8080`

`dev.toml` 中入口端口只维护 `nginx.port`；`PUBLIC_BASE_URL` 默认由
`app.public_host` 和 `nginx.port` 按 HTTP 推导生成。如果 `8080` 已被非本项目服务占用，
管理器会跳过 Nginx 并在 `just status dev all` 中标记为 `unmanaged-listening`。
