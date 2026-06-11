# OSS 文件存储适配设计与实现

## 背景

场景信息图片第一版先接入通用文件资产能力。开发阶段使用 `local` 文件存储适配器，测试/生产统一使用阿里云 OSS。开发和测试环境需要共用同一个非生产 bucket，并通过 bucket 内部前缀区分 `dev/fat`；生产环境使用独立 bucket。

本次接入目标不是引入 OSS 全量能力，而是让现有文件资产系统可以从 `local` 平滑切到 `oss`，并保持业务表、前端操作和清理任务的语义稳定。

## 核心边界

文件资产系统第一版只做两类能力：

- 知道系统里有哪些文件，并能按业务引用获取文件。
- 支持文件新增、获取、删除和无引用文件清理。

因此文件资产元数据和连接配置必须分层：

```text
数据库：文件目录、业务身份、内容指纹、存储相对定位符
配置：当前环境的连接上下文
适配器：组合连接上下文与相对定位符，执行真实读写删除
业务表：引用文件资产，而不是引用物理路径
```

## 字段语义

`scm_file_asset` 中的关键字段分工如下：

| 字段 | 语义 | 是否是业务身份 |
| --- | --- | --- |
| `id` / `file_code` | 文件资产在系统内的业务身份，用于引用、审计、权限和删除 | 是 |
| `sha256` | 文件二进制内容指纹，用于判断内容是否一致 | 否 |
| `object_key` | 存储后端内的相对定位符 | 否 |
| `storage_provider` | 文件创建时的存储来源，用于排查和迁移筛选 | 否 |
| `asset_scope` | 文件来源业务场景，例如 `scene_category_image` | 否 |

系统判断“是不是同一个业务文件对象”时，应以同一条 `file_asset` 记录为准，而不是只看 `object_key` 或 `sha256`。

原因是：

- `object_key` 是路径，同名不一定同内容。
- `sha256` 是内容指纹，同内容不一定同业务事件。
- `file_code` / `id` 才能稳定表达谁上传、何时上传、属于哪个业务引用、是否删除、如何审计。

## 统一定位模型

本次将 local 与 OSS 统一为：

```text
真实定位 = provider.root + object_key
```

local：

```text
file_storage.local.root = local_storage/object-storage
object_key = scene-category/2026/06/09/xxx.png

真实定位 = local_storage/object-storage/scene-category/2026/06/09/xxx.png
```

OSS：

```text
file_storage.oss.root = scene-map-nonprod/fat
file_storage.oss.endpoint = oss-cn-xxx.aliyuncs.com
object_key = scene-category/2026/06/09/xxx.png

真实定位 = oss://scene-map-nonprod/fat/scene-category/2026/06/09/xxx.png
```

`file_storage.oss.root` 的语义是 `bucket/key-prefix`：

- `scene-map-nonprod/dev`：开发环境。
- `scene-map-nonprod/fat`：测试环境。
- `scene-map-prod/prod`：生产环境。

`object_key` 保持业务相对路径，不把 dev/fat/prod 环境前缀写进业务生成逻辑。

## 配置结构

后端运行配置示例：

```yaml
file_storage:
  provider: oss
  upload_max_size: "10M"
  local:
    root: local_storage/object-storage
  oss:
    root: scene-map-nonprod/fat
    endpoint: oss-cn-xxx.aliyuncs.com
    access_key_id: "***"
    access_key_secret: "***"
    connect_timeout: "5S"
```

本地配置链路仍然是：

```text
config/dev.toml -> backend/.generated/backend.<format> -> Settings
```

测试/生产配置链路是：

```text
Nacos 后端运行配置 -> Settings
```

AK/SK 不写入业务数据库。本地开发时通过 `config/dev.toml` 的 `access_key_id_env`、`access_key_secret_env` 从 `backend/.env` 或当前 shell 环境变量读取，再由 manager 渲染到生成配置；测试/生产由运维写入 Nacos 后端运行配置。

## 适配器行为

`FileStorageProvider` 保持统一接口：

```text
put_object(object_key, data, content_type)
get_object(object_key)
delete_object(object_key)
exists(object_key)
```

`OssFileStorageProvider` 的职责：

- 解析 `file_storage.oss.root` 得到 bucket 和 key prefix。
- 对业务传入的 `object_key` 做安全规范化。
- 使用 `key_prefix + object_key` 调用 OSS SDK。
- 返回给业务层的 `StoredObject.object_key` 仍然是业务相对路径。
- 将 OSS 异常翻译为系统统一错误。
- 实现外部依赖健康检查。

## 新旧存储切换

全局 `file_storage.provider` 表示当前环境唯一启用的文件系统。

因此读、写、删、清理都应使用当前全局 provider：

```text
当前 provider = oss
读取 FILE-001 -> oss.root/object_key
删除 FILE-001 -> 删除 oss.root/object_key
```

`scm_file_asset.storage_provider` 不参与读取路由，只记录文件创建时的存储来源，方便排查和迁移筛选。这样环境配置语义更清楚：当配置切到 OSS 后，系统不会同时透明读取 local 和 OSS 两套文件系统。

迁移到 OSS 时，推荐迁移方式是：

```text
1. 复制 local.root/object_key 到 oss.root/object_key
2. 校验 sha256 不变
3. 切换当前环境 file_storage.provider = oss
4. object_key、file_code、业务引用保持不变
5. 可按需要将 storage_provider 从 local 更新为 oss，作为来源记录的迁移完成标记
```

这样前端和业务系统仍认为它是同一个文件资产，只是后端读取来源发生变化。

如果迁移后文件不可访问，前端展示灰色不可访问占位图，预览区展示同样的不可访问状态，但删除操作仍可执行。删除的业务语义是解除文件资产引用，不要求图片内容必须可读取。

## 清理策略

文件物理删除可能失败，例如 OSS 网络异常、权限异常或历史 local 文件丢失。因此删除应保持两层：

- 用户操作解除业务引用。
- 后台清理任务扫描无引用 `scm_file_asset` 并调用当前全局文件存储适配器删除物理对象。

清理任务从 `scm_file_asset` 出发，根据 `asset_scope` 定位引用表。第一版只处理 `scene_category_image`，即通过 `scm_scene_category_image.file_asset_id` 判断是否仍被引用。

## 方法论沉淀

这套设计对应成熟软件工程思想的组合：

- 端口与适配器架构：业务层只依赖 `FileStorageProvider` 端口，local/OSS 是不同适配器。
- 依赖倒置：高层业务不依赖 OSS SDK、磁盘路径和连接细节。
- 配置外置化：endpoint、bucket/root、AK/SK 属于环境配置，不进入业务表。
- 资源定位解耦：业务库保存相对定位符，配置保存连接上下文。
- 防腐层：OSS 的 SDK、异常、连接检查被隔离在适配器内，不污染业务模型。

可沉淀为统一原则：

```text
业务库保存稳定身份和相对定位符；
环境配置保存连接上下文；
适配器负责组合二者并屏蔽外部系统差异。
```

这个原则也适用于其他适配器，例如 ClickHouse 的 `database + source_identifier`、认证中心的 `provider + external_uid`、Nacos 的 `namespace/group + data_id`。
