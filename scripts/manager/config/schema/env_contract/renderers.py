from __future__ import annotations

from pathlib import Path

from manager.config.schema.env_contract.constants import OPS_BACKEND_BOOTSTRAP_ENV_NAMES
from manager.config.schema.env_contract.loader import load_schema
from manager.config.schema.env_contract.models import EnvVar
from manager.config.schema.env_contract.paths import ROOT


def _example_value(item: EnvVar) -> str:
    if item.default is not None:
        return item.default
    if item.secret:
        return ""
    return item.example or ""


def _render_env_example(target: str, items: list[EnvVar]) -> str:
    if target == "backend":
        return _render_backend_local_env_example(items)
    lines = [
        f"# {target}/.env.example is generated from config/bootstrap.env.schema.toml.",
        "# Do not put real secrets in this file.",
        "",
    ]
    for item in items:
        if item.target != target:
            continue
        attrs = []
        attrs.append("required" if item.required else "optional")
        if item.secret:
            attrs.append("secret")
        if item.local_only:
            attrs.append("local-only")
        lines.append(f"# {item.description}")
        lines.append(f"# {', '.join(attrs)}")
        lines.append(f"{item.name}={_example_value(item)}")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def _render_backend_local_env_example(items: list[EnvVar]) -> str:
    item_by_name = {item.name: item for item in items if item.target == "backend"}
    ordered_names = [
        "SCENE_MAP_MYSQL_USER",
        "SCENE_MAP_MYSQL_PASSWORD",
        "SCENE_MAP_CLICKHOUSE_USER",
        "SCENE_MAP_CLICKHOUSE_PASSWORD",
        "SCENE_MAP_AUTH_CLIENT_ID",
        "SCENE_MAP_AUTH_CLIENT_SECRET",
        "SCENE_MAP_OSS_ACCESS_KEY_ID",
        "SCENE_MAP_OSS_ACCESS_KEY_SECRET",
        "SCENE_MAP_AUTH_TEST_GENERAL_USERNAME",
        "SCENE_MAP_AUTH_TEST_GENERAL_PASSWORD",
        "SCENE_MAP_AUTH_TEST_OPERATOR_USERNAME",
        "SCENE_MAP_AUTH_TEST_OPERATOR_PASSWORD",
        "SCENE_MAP_AUTH_TEST_ADMIN_USERNAME",
        "SCENE_MAP_AUTH_TEST_ADMIN_PASSWORD",
        "NACOS_USERNAME",
        "NACOS_PASSWORD",
        "NACOS_ACCESS_KEY",
        "NACOS_SECRET_KEY",
    ]
    lines = [
        "# backend/.env.example is the example for backend/.env.",
        "# backend/.env is only read by the local manager as a local secret source.",
        "# Do not put topology or business config here; keep those in config/dev.toml or Nacos.",
        "",
    ]
    for name in ordered_names:
        item = item_by_name.get(name)
        if item is None:
            continue
        lines.append(f"# {item.description}")
        lines.append(f"{item.name}={_example_value(item)}")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def _markdown_table(target: str, items: list[EnvVar]) -> list[str]:
    rows = [
        f"## {target}",
        "",
        "| 变量 | 必填 | 敏感 | 默认值 | 示例 | 说明 |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for item in items:
        if item.target != target or item.local_only:
            continue
        if target == "backend" and item.name not in OPS_BACKEND_BOOTSTRAP_ENV_NAMES:
            continue
        rows.append(
            "| "
            f"`{item.name}` | "
            f"{'是' if item.required else '否'} | "
            f"{'是' if item.secret else '否'} | "
            f"{_cell(item.default)} | "
            f"{_cell(item.example)} | "
            f"{item.description} |"
        )
    rows.append("")
    return rows


def _cell(value: str | None) -> str:
    if value is None or value == "":
        return "-"
    return f"`{value}`"


def _render_ops_doc(items: list[EnvVar]) -> str:
    lines = [
        "# 运维环境变量清单",
        "",
        (
            "本文由 `config/bootstrap.env.schema.toml` 生成，用于维护测试/生产 "
            "backend bootstrap 配置。完整后端运行配置写入 Nacos。"
        ),
        (
            "测试/生产发布必须显式设置 `SCENE_MAP_CONFIG_PROVIDER=nacos`。"
            "`local` 只用于本地 manager 脚手架。"
        ),
        (
            "正式发布只需要 backend、frontend 两个发布单元；统一网关由运维平台配置。"
            "backend 容器内部固定监听 `8000`，frontend 容器内部固定监听 `8080`。"
        ),
        "",
    ]
    lines.extend(_markdown_table("backend", items))
    lines.extend(_markdown_table("frontend", items))
    lines.extend(
        [
            "## 前端变量说明",
            "",
            (
                "当前 backend 镜像容器内部固定监听 `8000`，frontend 镜像容器内部固定监听 `8080`。业务 API 使用相对路径 `/api`，"
                "由运维统一网关转发到 backend。frontend 镜像内部的 nginx 不是平台统一网关，"
                "不代理 `/api`。"
            ),
            "",
            (
                "后续如需新增 `VITE_*` 变量，需要先确认它是构建期变量"
                "还是运行期变量。构建期变量会被写入 JS bundle，容器启动后"
                "再注入通常不会生效；运行期变量应优先通过 nginx 启动时"
                "生成的 runtime config 暴露给前端。"
            ),
            "",
        ]
    )
    return "\n".join(lines)


def render_artifacts(items: list[EnvVar] | None = None) -> list[Path]:
    if items is None:
        items = load_schema()
    outputs = {
        ROOT / "backend" / ".env.example": _render_env_example("backend", items),
        ROOT / "frontend" / ".env.example": _render_env_example("frontend", items),
        ROOT / "docs" / "运维环境变量清单.md": _render_ops_doc(items),
    }
    for path, content in outputs.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
    return list(outputs)
