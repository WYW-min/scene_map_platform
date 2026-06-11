# E2E-INFO-PROJECT 信息配置-项目信息完整链路

## 目的

提测前验证项目信息模块的真实跨前后端核心业务链路，覆盖真实统一认证中心三类角色、真实 ClickHouse 元数据读取，以及项目创建、重复校验、详情展示、更新、停用和删除。

## 自动化脚本

```bash
just test e2e
```

对应脚本：

```text
tests/e2e/information_project.e2e.spec.ts
```

## 覆盖点

- 使用真实统一认证中心的管理员、运营人员、通用角色登录。
- 通过真实后端 API 拉取项目负责人、ClickHouse 数据源和字段元信息。
- 管理员创建唯一名称的测试项目。
- 验证重复项目名会返回业务错误。
- 在前端项目信息列表中看到新项目。
- 打开项目详情弹窗并确认项目编码、负责人、依赖数据源可见。
- 通用角色只能查看，新增和删除接口返回无权限。
- 运营人员可新增、编辑、启用、停用项目，但删除接口返回无权限。
- 管理员删除项目。
- 再次查询确认软删除项目不在默认列表中。

## 运行说明

Playwright 会使用专用端口启动本地测试服务：

```text
frontend: http://127.0.0.1:15173
backend:  http://127.0.0.1:18080
```

测试启动后端时会读取 `config/dev.toml`，并由 manager 渲染测试专用 `backend/.generated/backend.toml`，其中 `runtime.auth.provider=unified`、`runtime.datasource.default_connection=ck_local`。

该用例会写入项目信息测试数据，只允许作为提测前本地验证使用，不面向正式测试/生产环境执行。
