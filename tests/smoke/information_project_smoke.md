# SMK-INFO-PROJECT-001 信息配置-项目信息最小冒烟

## 目的

提测前快速确认项目信息模块的入口、真实认证登录、列表、筛选区、真实 ClickHouse 数据源读取和新增弹窗基础链路可用。

## 自动化脚本

```bash
just test smoke
```

对应脚本：

```text
tests/smoke/information_project.smoke.spec.ts
```

## 覆盖点

- 使用真实统一认证中心管理员账号登录。
- 进入 `信息配置 / 项目信息`。
- 校验列表页基础控件：新增项目、项目名称、项目负责人、创建人筛选。
- 校验列表接口返回后页面正常展示总数。
- 校验依赖数据源接口可从真实 ClickHouse 适配器返回数据源。
- 打开新增项目信息弹窗。
- 校验弹窗内基础信息、依赖数据源、任务列表字段配置入口可见。

## 关联模块测试

- `backend/tests/api/test_projects.py`
- `frontend/tests/pages/ProjectInformationPage.test.ts`
- `frontend/tests/unit/projects.api.test.ts`
