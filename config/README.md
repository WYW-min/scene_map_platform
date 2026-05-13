# 配置说明

`dev.toml` 和 `prod.toml` 只保存非敏感拓扑配置，以及敏感值对应的环境变量名称。

真实数据库密码、统一认证 secret、ClickHouse 密码等放在 `backend/.env` 或部署平台 Secret 中。

开发环境的统一入口地址由 `app.public_host` 和 `nginx.port` 推导生成，
默认使用 `http`。如需非 HTTP 协议，可额外配置 `app.public_scheme`。
入口端口只需要维护 `nginx.port`。

如果生产环境存在外层网关、负载均衡或默认 443 域名，可直接配置
`app.public_base_url` 覆盖推导结果。

`datasource.provider` 用于选择数据源适配实现，当前支持 `static` 和
`clickhouse`。该配置会渲染为
`SCENE_MAP_DATASOURCE_PROVIDER` 供后端读取。

`auth.provider` 用于选择身份权限适配实现，当前支持 `mock`，后续真实
统一认证中心接入后切换为 `unified`。该配置会渲染为
`SCENE_MAP_AUTH_PROVIDER` 供后端读取。
