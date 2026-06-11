# E2E-INFO-SCENE 信息配置-场景信息完整链路

## 目的

提测前验证场景信息模块的真实跨前后端核心业务链路，覆盖真实统一认证中心三类角色、真实 ClickHouse 元数据支撑的项目准备，以及场景分类新增、重复校验、编辑、导入、删除和权限差异。

## 自动化脚本

```bash
just test e2e
```

对应脚本：

```text
tests/e2e/information_scene.e2e.spec.ts
```

## 覆盖点

- 使用真实统一认证中心的管理员、运营人员、通用角色登录。
- 通过真实后端 API 拉取项目负责人、ClickHouse 数据源和字段元信息，并准备独立测试项目。
- 管理员新增三级场景分类路径。
- 验证同一二级分类下重复三级分类会返回业务错误。
- 验证场景分类列表按项目和三级分类名称筛选。
- 通用角色只能查看，新增和删除接口返回无权限。
- 运营人员可新增、编辑、批量导入场景分类，但删除接口返回无权限。
- 管理员删除测试场景分类，并在无有效三级分类后清理测试项目。

## 运行说明

Playwright 会使用专用端口启动本地测试服务：

```text
frontend: http://127.0.0.1:15173
backend:  http://127.0.0.1:18080
```

测试启动后端时会读取 `config/dev.toml`，并由 manager 渲染测试专用 `backend/.generated/backend.toml`，其中 `runtime.auth.provider=unified`、`runtime.datasource.default_connection=ck_local`。

该用例会写入项目信息和场景信息测试数据，只允许作为提测前本地验证使用，不面向正式测试/生产环境执行。
