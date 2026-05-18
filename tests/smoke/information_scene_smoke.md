# SMK-INFO-SCENE-001 信息配置-场景信息最小冒烟

## 目的

提测前快速确认场景信息模块的入口、真实认证登录、列表、筛选区、项目选项和新增弹窗基础链路可用。

## 自动化脚本

```bash
just test smoke
```

对应脚本：

```text
tests/smoke/information_scene.smoke.spec.ts
```

## 覆盖点

- 使用真实统一认证中心管理员账号登录。
- 进入 `信息配置 / 场景信息`。
- 校验新增场景分类、批量导入、筛选区和列表基础元素。
- 校验场景分类列表接口可用。
- 校验项目选项接口只返回启用项目。
- 打开新增场景分类弹窗。
- 校验三步向导入口可见。

## 关联模块测试

- `backend/tests/api/test_scene_categories.py`
- `frontend/tests/pages/SceneInformationPage.test.ts`
- `frontend/tests/unit/sceneCategories.api.test.ts`
