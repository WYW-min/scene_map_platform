# import job item 清理策略与实现

## 背景

`scm_import_job` 是通用导入任务表，用于保留导入历史、状态、统计和审计定位信息。`scm_import_job_item` 是导入任务明细暂存表，保存校验通过后的规范化行数据 payload，主要服务“写入数据”和“中断后继续写入”。

因此清理边界为：

- 保留 `scm_import_job`。
- 清理 `scm_import_job_item`。
- 清理必须以 `job_id / job_code` 为单位整任务清理，不能只删除同一个任务的一部分明细。

## 可清理状态

只清理已经没有继续执行意义的终态任务明细：

```text
succeeded
failed
cancelled
expired
validation_rejected
validation_error
```

以下状态不清理，因为任务仍可能继续、恢复、取消收尾或被写入线程处理：

```text
validating
validated
running
paused
resetting
cancelling
failed_retryable
```

状态判断以 `scm_import_job.status` 为准。`scm_import_job_item.status` 是明细处理状态，不作为整任务是否可清理的依据。

## 触发条件

清理有两个触发条件。

第一类是时间保留：

任务进入终态后，超过 `retain_days`，清理其 `scm_import_job_item`。

第二类是全局兜底：

每轮扫描会统计 `scm_import_job_item` 总行数。若总行数超过 `item_count_threshold`，则触发一轮清理。该触发条件仍然只清理终态任务，且仍然按整 job 清理。`item_count_threshold <= 0` 表示关闭该兜底触发条件。

## 执行方式

第一版使用 FastAPI `lifespan + asyncio.create_task` 启动内置后台循环，不引入 APScheduler、Celery 或独立 scheduler 服务。

后台循环、数据库锁、清理 session、运行实例标识和 duration 解析已抽到公共清理基础设施：

```text
app/services/cleanup/periodic.py
app/services/cleanup/locks.py
app/services/cleanup/runtime.py
app/services/cleanup/durations.py
```

`import_job_item` 清理只保留自身业务语义：终态任务筛选、按整 job 删除 item、item 总行数兜底和导入任务相关日志字段。

执行节奏为：

```text
sleep interval_seconds
执行一轮清理
sleep interval_seconds
执行下一轮清理
```

如果一次清理耗时 30 秒，`interval_seconds` 为 60 秒，则实际节奏是清理 30 秒后再等待 60 秒。这种方式不会重叠执行，更适合低频清理任务。

清理函数是同步阻塞函数，内部使用同步 SQLAlchemy / PyMySQL 访问数据库。后台循环通过 `asyncio.to_thread(cleanup_import_job_items_once)` 调用，避免阻塞事件循环。

## 生命周期要求

后台循环必须捕获普通异常：

```python
try:
    await asyncio.to_thread(cleanup_import_job_items_once)
except Exception:
    logger.exception("import job item cleanup loop iteration failed; will retry")
```

这样一次数据库异常不会导致整个后台循环退出。

应用关闭时必须先 `cancel()`，再 `await task`：

```python
task.cancel()
with suppress(asyncio.CancelledError):
    await task
```

这样可以确保后台任务在服务关闭时正常收尾。

`cleanup_import_job_items_once()` 内部自己创建数据库连接和 session，并在函数内部关闭，不允许把请求线程或主线程中的 session 传入后台线程。

## 并发控制

多 worker / 多容器部署时，使用 MySQL `GET_LOCK` 做互斥锁：

```sql
SELECT GET_LOCK('scene_map_import_job_item_cleanup', 0);
SELECT RELEASE_LOCK('scene_map_import_job_item_cleanup');
```

拿不到锁时跳过本轮并记录日志。清理 SQL 本身也必须幂等，重复执行不会造成错误结果。

非 MySQL 方言下，当前实现使用本地 no-op 锁策略，便于单进程开发和单元测试。

## 批量控制

每轮最多清理 `batch_job_limit` 个任务的明细，避免一次删除过多 item 造成长事务、锁等待或数据库压力。

删除语义为：

```text
先选出符合条件的 job
再按 job_id 批量删除这些 job 的 scm_import_job_item
提交事务
```

不会删除 `scm_import_job` 主表记录。

## 配置项

后端运行配置新增：

```toml
[import_job_item_cleanup]
enabled = true
interval_seconds = 3600
retain_days = 7
batch_job_limit = 50
item_count_threshold = 1000000
```

字段含义：

- `enabled`：是否启用后台清理。
- `interval_seconds`：每轮清理完成后的等待秒数。
- `retain_days`：终态任务明细保留天数。
- `batch_job_limit`：每轮最多清理的任务数。
- `item_count_threshold`：`scm_import_job_item` 总行数兜底阈值，`0` 表示关闭该触发条件。

本地配置源为 `config/dev.toml` 的 `[runtime.import_job_item_cleanup]`。manager 会渲染到后端实际运行配置 `backend.<toml|yaml|json>` 的 `[import_job_item_cleanup]`。

## 日志字段

每一轮清理都会输出结构化日志，包括成功、无候选、跳过和异常。

核心字段：

```text
cleanup_run_id
owner_instance
status
skipped_reason
lock_enabled
lock_acquired
lock_strategy
retain_days
batch_job_limit
item_count_threshold
item_total_count
threshold_exceeded
candidate_job_count
cleaned_job_count
deleted_item_count
cleaned_job_codes
```

异常日志会保留堆栈，避免后台任务静默失败。

## 测试覆盖

当前测试重点覆盖：

- 只清理超过保留期的终态任务明细。
- 不清理运行中、已校验、可恢复失败等非终态任务。
- 全局 `item_count_threshold` 超限时，只清理终态任务。
- `batch_job_limit` 以整 job 为单位限制清理，不会删除半个任务。
- 重复执行清理保持幂等。
- `enabled = false` 时跳过。
- 后台循环捕获普通异常后继续下一轮。
- 服务关闭时 cancel 后 await 后台任务。
- `Settings` 和 manager 渲染包含完整配置项。

## 后续可选优化

第一版保持最小必要实现。后续如果 `scm_import_job` 规模明显增长，可以考虑增加面向清理查询的复合索引，例如按 `status + completed_at / updated_at` 优化候选任务扫描。

如果未来导入任务量、后台任务类型或调度精度要求显著上升，再考虑 APScheduler、独立 scheduler 服务、Celery、Redis 锁或数据库清理日志表。
