# scm_file_asset 清理策略与实现

## 背景

`scm_file_asset` 是通用文件资产表，用于记录上传文件在对象存储中的元数据，例如文件编号、存储适配器、对象 key、文件大小、内容类型和创建人等。

当前第一类使用场景是“场景信息图片”：一条三级场景记录最多绑定 5 张图片。用户编辑场景信息时，如果删除或替换图片，业务表会断开图片引用，但对象存储中的真实文件不应该在请求链路中立即删除，以免保存失败、事务回滚或并发编辑导致文件状态和业务状态不一致。

因此需要一个后台清理任务，定期清理已经没有业务引用的文件资产。

## 设计目标

- 文件上传、业务保存和物理删除解耦。
- 不在用户请求链路中做高风险物理删除。
- 只清理确定没有业务引用的文件。
- 保留统一文件资产能力，支持后续更多上传场景。
- 第一版实现保持简单，不引入 APScheduler、Celery 或独立 scheduler 服务。
- 清理日志必须完整，便于排查误清理、漏清理和对象存储异常。

## 文件状态模型

第一版使用两状态模型：

```text
active
inactive
```

状态语义：

- `active`：文件资产有效，可能被业务使用，也可能已经没有业务引用但仍处于保留期。
- `inactive`：文件资产已经进入不可用状态，通常表示对象文件已清理或资产已废弃。

不在 `scm_file_asset.status` 中表达“已引用 / 未引用”。引用关系必须从业务绑定表实时推导，例如场景信息图片通过 `scm_scene_category_image.file_asset_id` 判断是否仍被引用。

这样可以避免文件资产状态和业务引用关系出现双写不一致。

## 清理边界

第一版只清理以下文件：

```text
asset_scope = scene_category_image
status = active
is_deleted = false
没有任何场景信息图片绑定关系
超过对应保留时间
```

不清理以下文件：

- 仍被业务表引用的文件。
- 非 `active` 状态的文件。
- 不属于当前清理 scope 的文件。
- 刚刚断开引用、仍在保留期内的文件。
- 对象存储删除失败的文件。

本地开发数据也不允许被整目录清空。测试清理只能删除测试用例自己创建并记录的对象，不能按目录前缀或用户前缀批量删除全部历史本地文件。

## scope 设计

`scm_file_asset` 建议增加 `asset_scope` 字段，用于标识文件来源场景。

第一版：

```text
scene_category_image
```

后续如果新增标准规则附件、标注任务附件、项目文档等上传场景，应新增独立 scope，并为该 scope 配置自己的引用检查逻辑和清理参数。

整体原则是：

- 文件资产表、清理任务、后台循环保持统一。
- 引用检查、容量口径、保留时间按 scope 独立配置。
- 不同业务场景不要互相复用引用判断条件。

## 引用检查通用流程

清理任务应从 `scm_file_asset` 出发，而不是从各业务表反向扫描。

通用流程：

```text
1. 从 scm_file_asset 中按 asset_scope / status / is_deleted / updated_at 找到候选文件。
2. 按 asset_scope 分组。
3. 通过 scope 注册表定位引用检查策略。
4. 基于对应业务引用表批量判断文件是否仍被引用。
5. 只有确认未被引用的文件才进入对象存储删除流程。
```

scope 注册表示例：

```text
scene_category_image -> scm_scene_category_image.file_asset_id
future_attachment -> scm_xxx_attachment.file_asset_id
```

引用检查必须使用批量 SQL，例如 `NOT EXISTS` 或 `LEFT JOIN ... IS NULL`，不能对候选文件逐条执行 N+1 查询。

以场景信息图片为例：

```sql
SELECT fa.id
FROM scm_file_asset fa
WHERE fa.asset_scope = 'scene_category_image'
  AND fa.status = 'active'
  AND fa.is_deleted = false
  AND fa.updated_at < :cutoff
  AND NOT EXISTS (
    SELECT 1
    FROM scm_scene_category_image img
    WHERE img.file_asset_id = fa.id
  )
LIMIT :batch_limit;
```

如果遇到未知 `asset_scope`，清理任务必须 fail closed：不清理该 scope 的文件，只记录 warning 日志。这样可以避免新增业务场景后，因为遗漏引用检查策略而误删文件。

如果某个 scope 未来可能被多个业务表引用，则该 scope 的引用检查策略必须同时检查所有引用表。只有所有引用表都不存在引用记录时，文件才视为未引用。

为保证清理查询性能，建议索引口径为：

```text
scm_file_asset(asset_scope, status, is_deleted, updated_at)
各业务引用表(file_asset_id)
```

## 场景信息图片引用判断

`scene_category_image` 的引用判断以业务绑定表为准：

```text
scm_scene_category_image.file_asset_id = scm_file_asset.id
```

只要存在绑定关系，文件就视为仍被引用，不允许清理。

用户在编辑场景信息时删除或替换图片，只删除 `scm_scene_category_image` 绑定关系。被解绑的 `scm_file_asset` 仍保持 `active`，等待后台清理。

为了让保留期从“解绑时间”开始计算，解绑旧图片时应更新对应 `scm_file_asset.updated_at`。

## 触发条件

第一版只保留一个清理条件：

```text
active + 未引用 + updated_at 早于 unreferenced_retention
```

例如 `unreferenced_retention = "1W"` 表示文件解绑超过 1 周后才允许清理。

第一版不做容量兜底。原因是容量阈值会引入额外解释成本，并且容易让“为什么扫到了但没删”变得不直观。后续如果文件资产规模明显增长，再按 scope 增加独立容量策略。

## 时间配置

清理配置中的时间使用字符串表达，避免散落 `seconds`、`days` 等不同单位字段。

支持单位：

```text
S = 秒
M = 分钟
H = 小时
D = 天
W = 周
m = 月，按 30 天折算
Y = 年，按 365 天折算
```

单位大小写敏感，`M` 表示分钟，`m` 表示月。

示例：

```text
30S
10M
1H
7D
2W
1m
1Y
```

第一版只需要支持单段表达式，不需要支持 `1H30M` 这类组合表达式。

## 配置项

建议配置结构如下：

```toml
[runtime.file_asset_cleanup]
enabled = true
scan_interval = "1H"
unreferenced_retention = "1W"
batch_limit = 100
```

字段含义：

- `enabled`：是否启用文件资产清理后台任务。
- `scan_interval`：每轮清理完成后的等待时间，即多久扫描一次。
- `unreferenced_retention`：文件断开业务引用后至少保留多久才允许物理删除。
- `batch_limit`：每轮最多清理的文件数量，避免长事务和对象存储瞬时压力。

配置流向保持平台现有口径：

```text
config/*.toml -> backend.yaml -> Settings
```

## 执行方式

第一版使用 FastAPI `lifespan + asyncio.create_task` 启动内置后台循环。

后台循环、数据库锁、清理 session、运行实例标识和 duration 解析复用公共清理基础设施：

```text
app/services/cleanup/periodic.py
app/services/cleanup/locks.py
app/services/cleanup/runtime.py
app/services/cleanup/durations.py
```

`scm_file_asset` 清理只保留自身业务语义：按 scope 检查引用表、调用文件存储适配器删除对象，并将成功清理的资产标记为 `inactive`。

执行节奏：

```text
sleep scan_interval
执行一轮清理
sleep scan_interval
执行下一轮清理
```

如果一次清理耗时 30 秒，`scan_interval = "1H"`，则实际节奏是清理完成后再等待 1 小时。该方式天然不会重叠执行。

清理函数使用同步 SQLAlchemy / PyMySQL 访问数据库时，后台循环应通过 `asyncio.to_thread(cleanup_file_assets_once)` 执行，避免阻塞事件循环。

`cleanup_file_assets_once()` 必须在函数内部自己创建和关闭数据库 session，不能把请求线程或主线程创建的 session 传入后台线程。

## 生命周期要求

后台循环必须捕获普通异常，防止一次数据库异常或对象存储异常导致整个清理任务永久退出。

```python
try:
    await asyncio.to_thread(cleanup_file_assets_once)
except Exception:
    logger.exception("file asset cleanup loop iteration failed; will retry")
```

应用关闭时必须先 `cancel()`，再 `await task`：

```python
task.cancel()
with suppress(asyncio.CancelledError):
    await task
```

这样可以保证后台任务在服务关闭时正常收尾。

## 并发控制

多 worker / 多容器部署时，使用数据库锁避免多实例同时清理同一批文件。

MySQL 下建议使用：

```sql
SELECT GET_LOCK('scene_map_file_asset_cleanup', 0);
SELECT RELEASE_LOCK('scene_map_file_asset_cleanup');
```

拿不到锁时跳过本轮并记录日志。

清理逻辑本身也必须幂等：即使多实例重复执行，也不能删除仍被引用的文件，不能因为对象已经不存在而报错中断整轮清理。

## 清理流程

单轮清理建议流程：

```text
1. 读取配置，判断全局清理是否启用。
2. 获取数据库互斥锁，拿不到则跳过。
3. 根据 unreferenced_retention 查询候选文件。
4. 对候选文件再次确认无业务引用。
5. 按 batch_limit 限制本轮处理数量。
6. 逐个调用对象存储适配器删除 object_key。
7. 删除成功后，将 scm_file_asset 标记为 inactive / is_deleted = true。
8. 删除失败的文件保持 active，记录异常，等待下一轮重试。
9. 提交事务并释放锁。
```

对象存储删除建议保持幂等：如果对象文件已经不存在，可视为删除成功，然后将资产标记为 `inactive`。

## 日志字段

每一轮清理都需要输出结构化日志，包括成功、无候选、跳过和异常。

核心字段：

```text
cleanup_run_id
owner_instance
status
skipped_reason
lock_enabled
lock_acquired
lock_strategy
scope
scan_interval
unreferenced_retention
batch_limit
active_asset_count
referenced_asset_count
unreferenced_asset_count
candidate_asset_count
cleaned_asset_count
failed_asset_count
cleaned_file_codes
failed_file_codes
storage_provider
```

异常日志必须保留堆栈，同时记录 `file_code`、`object_key`、`storage_provider` 和 `asset_scope`。

## 权限口径

后台清理任务不暴露用户操作入口，因此第一版不需要新增接口权限或按钮权限。

如果后续增加“手动触发清理”“查看清理记录”“恢复文件资产”等管理功能，再单独补充权限迁移说明。

## 测试覆盖

后端测试至少覆盖：

- 被业务表引用的 `active` 文件不会被清理。
- 未引用但未超过 `unreferenced_retention` 的文件不会被清理。
- 未引用且超过 `unreferenced_retention` 的文件会被删除对象并标记为 `inactive`。
- 对象存储删除失败时，文件保持 `active`，并记录异常。
- 对象已不存在时，删除动作幂等成功。
- `batch_limit` 限制单轮清理数量。
- 重复执行清理保持幂等。
- `enabled = false` 时跳过。
- 后台循环捕获普通异常后继续下一轮。
- 服务关闭时 cancel 后 await 后台任务。
- duration 字符串解析覆盖 `S/M/H/D/W/m/Y`。

## 后续可选优化

第一版只实现后台物理清理，不引入文件回收站、清理记录表或用户可见恢复能力。

后续如果文件资产规模明显增大，可以考虑：

- 为 `asset_scope + status + is_deleted + updated_at` 增加复合索引。
- 增加文件清理审计表，记录每个文件的清理原因和对象存储删除结果。
- 对不同 storage provider 做并发删除限流。
- 将清理任务迁移到独立 scheduler、Celery 或平台统一后台任务系统。
