# DMS 建表 SQL 生成说明

本目录用于放置从 Alembic 迁移脚本导出的 DMS 可执行 SQL。

## 生成命令

生成当前最新版本的空库初始化 SQL：

```bash
just db-ddl
```

等价于：

```bash
just db-ddl init head
```

生成指定目标版本的空库初始化 SQL：

```bash
just db-ddl init 20260518_002
```

生成从已落库版本升级到最新版本的增量 SQL：

```bash
just db-ddl upgrade 20260515_006
```

等价于：

```bash
just db-ddl upgrade 20260515_006 head
```

如需基于指定配置文件生成：

```bash
just db-ddl -c config/nacos_dev.toml
just db-ddl upgrade 20260515_006 -c config/nacos_dev.toml
```

## 产物规则

默认产物示例：

```text
db/ddl/init_schema_20260518_002.sql
db/ddl/upgrade_20260515_006_to_20260518_002.sql
```

`head` 会在文件名中解析为当前 Alembic 具体版本号，便于 DMS 审批、归档和回溯。

`*.sql` 是生成产物，默认不提交到源码仓库。需要提测或发布时，将对应 SQL 文件交给 DMS 流程执行。

## 执行约定

- 在 DMS 中选择目标 schema 后执行 SQL，不建议在 SQL 中硬编码数据库名。
- 新库建表优先使用 `init_schema_<revision>.sql`。
- 已有库升级使用 `upgrade_<from>_to_<to>.sql`。
- 执行前确认目标库当前 Alembic 版本与 `from_revision` 一致。
- 执行后确认 `alembic_version` 表版本为目标版本。
