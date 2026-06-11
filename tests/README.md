# 根级测试用例

根目录 `tests` 只维护跨服务、跨前后端的提测前本地验证用例，不承载普通模块单测细节。

当前分层：

- `tests/external_connectivity.py`：外部连通性测试，目标是先确认本地服务入口、MySQL、ClickHouse 和认证中心可达。
- `tests/smoke`：提测前最小冒烟用例，目标是快速确认关键入口、登录、菜单和核心接口可用。
- `tests/e2e`：完整业务路径用例，目标是覆盖接近真实用户操作的跨前后端流程。

普通模块测试继续放在：

- `backend/tests`：后端单元、API、适配器、外部契约测试。
- `frontend/tests`：前端 API 封装、页面组件、路由和交互测试。

普通后端测试默认排除 `backend/tests/external`，避免真实外部契约用例在日常测试里以 skipped 形式混入摘要。需要验证真实 ClickHouse 或统一认证中心契约时，显式执行 `just test backend external ...`。

当前根级用例使用 Playwright 执行，依赖维护在 `frontend/package.json`，配置维护在 `frontend/playwright.config.ts`。

常用命令：

```bash
just test all
just test lint
just test connectivity
just test smoke
just test e2e
```

根级 Playwright 用例只支持本地 `dev` manager 模式，并强制使用真实外部依赖。强制方式不是进程环境变量覆盖，而是测试启动前由 manager 渲染测试专用 `backend/.generated/backend.toml`，其中 `runtime.auth.provider=unified`、`runtime.datasource.default_connection=ck_local`。

Playwright 默认会启动专用本地测试端口。`smoke` 以只读验证为主；`e2e` 会写入项目信息、场景信息、标准规则库和数据标注测试数据，只允许作为提测前本地验证使用。

当前根级业务用例：

```text
tests/smoke/information_project.smoke.spec.ts
tests/smoke/information_scene.smoke.spec.ts
tests/smoke/standard_rule.smoke.spec.ts
tests/smoke/annotation_management.smoke.spec.ts
tests/e2e/information_project.e2e.spec.ts
tests/e2e/information_scene.e2e.spec.ts
tests/e2e/standard_rule.e2e.spec.ts
tests/e2e/annotation_management.e2e.spec.ts
```

`just test all` 会按类别执行并在最后输出摘要：

```text
Lint 检查 -> 外部连通性测试 -> 后端测试 -> 前端测试 -> Smoke 测试 -> E2E 测试
```

正式测试/生产环境不运行仓库内自动化测试；它们只消费 `backend/Dockerfile`、`frontend/Dockerfile`、运维注入的环境变量和运维统一网关。
