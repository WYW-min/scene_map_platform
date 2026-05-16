from __future__ import annotations

import ast
import re
import tomllib
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCHEMA_PATH = ROOT / "config" / "env.schema.toml"
BACKEND_SETTINGS_PATH = ROOT / "backend" / "app" / "core" / "config.py"
MANAGER_CONFIG_PATH = ROOT / "scripts" / "manager" / "config.py"
FRONTEND_STATIC_SERVER_TEMPLATE = (
    ROOT / "frontend" / "static-server" / "default.conf.template"
)
LOCAL_GATEWAY_TEMPLATE = ROOT / "docker" / "nginx" / "gateway.conf.template"
FRONTEND_NODE_CONFIG_DIR = ROOT / "frontend" / "config"
FRONTEND_NODE_ENTRYPOINTS = (
    ROOT / "frontend" / "vite.config.ts",
    ROOT / "frontend" / "playwright.config.ts",
)

SCHEMA_TARGETS = ("backend", "frontend")
ENV_NAME_PATTERN = re.compile(r"^[A-Z][A-Z0-9_]*$")
LOCAL_ENV_NAME_PATTERN = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
ENV_ASSIGNMENT_PATTERN = re.compile(r"[\"']([A-Z][A-Z0-9_]*)=")
TEMPLATE_ENV_PATTERN = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_]*)\}")
DIRECT_PROCESS_ENV_PATTERN = re.compile(r"process\.env\.([A-Za-z_][A-Za-z0-9_]*)")
QUOTED_ENV_NAME_PATTERN = re.compile(r"['\"]([A-Za-z_][A-Za-z0-9_]*)['\"]")

SCHEMA_META_KEYS = {
    "required",
    "secret",
    "description",
    "default",
    "example",
    "local_only",
}

LOCAL_MANAGER_ENV_NAMES = {
    "GATEWAY_PORT",
    "NGINX_PORT",
    "BACKEND_UPSTREAM",
    "FRONTEND_UPSTREAM",
    "VITE_BACKEND_PROXY_TARGET",
}

LOCAL_GATEWAY_ENV_NAMES = {
    "GATEWAY_PORT",
    "BACKEND_UPSTREAM",
    "FRONTEND_UPSTREAM",
}

FRONTEND_NODE_LOCAL_ENV_NAMES = {
    "FRONTEND_STATIC_SERVER_PORT",
    "VITE_BACKEND_PROXY_TARGET",
    "PW_FRONTEND_PORT",
    "PW_BACKEND_PORT",
    "PW_BASE_URL",
    "PW_BACKEND_URL",
    "PW_TEST_MODE",
    "SCENE_MAP_TEST_MODE",
    "SCENE_MAP_AUTH_PROVIDER",
    "SCENE_MAP_DATASOURCE_PROVIDER",
    "NO_PROXY",
    "no_proxy",
}


@dataclass(frozen=True)
class EnvVar:
    target: str
    name: str
    required: bool
    secret: bool
    description: str
    default: str | None = None
    example: str | None = None
    local_only: bool = False


@dataclass(frozen=True)
class EnvCheckResult:
    rendered_paths: list[Path]
    checked_items: int


def _load_raw_schema() -> dict:
    with SCHEMA_PATH.open("rb") as f:
        return tomllib.load(f)


def load_schema() -> list[EnvVar]:
    return _schema_items(_load_raw_schema())


def _schema_items(raw: dict) -> list[EnvVar]:
    items: list[EnvVar] = []
    for target in SCHEMA_TARGETS:
        section = raw.get(target, {})
        for name, meta in section.items():
            items.append(
                EnvVar(
                    target=target,
                    name=name,
                    required=bool(meta.get("required", False)),
                    secret=bool(meta.get("secret", False)),
                    description=str(meta.get("description", "")),
                    default=_optional_string(meta.get("default")),
                    example=_optional_string(meta.get("example")),
                    local_only=bool(meta.get("local_only", False)),
                )
            )
    return items


def _optional_string(value: object) -> str | None:
    if value is None:
        return None
    return str(value)


def _example_value(item: EnvVar) -> str:
    if item.default is not None:
        return item.default
    if item.secret:
        return ""
    return item.example or ""


def _render_env_example(target: str, items: list[EnvVar]) -> str:
    lines = [
        f"# {target}/.env.example is generated from config/env.schema.toml.",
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
            "本文由 `config/env.schema.toml` 生成，"
            "用于测试/生产发布时录入环境变量。"
        ),
        (
            "正式发布只需要 backend、frontend 两个发布单元；"
            "统一网关由运维平台配置。"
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
                "当前前端镜像只在容器内部静态文件服务启动时读取 "
                "`FRONTEND_STATIC_SERVER_PORT`。业务 API 使用相对路径 `/api`，"
                "由运维统一网关转发到 backend。frontend 镜像内部的 nginx "
                "不是平台统一网关，不代理 `/api`。"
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


def check_env_contract() -> EnvCheckResult:
    raw = _load_raw_schema()
    errors = _validate_schema(raw)
    rendered_paths: list[Path] = []
    checked_items = 0

    if not errors:
        items = _schema_items(raw)
        rendered_paths = render_artifacts(items)
        checks = [
            _validate_backend_settings(items),
            _validate_manager_env_names(items),
            _validate_frontend_env_names(items),
            _validate_rendered_artifacts(items, rendered_paths),
        ]
        for result in checks:
            errors.extend(result[0])
            checked_items += result[1]

    if errors:
        lines = ["env-check failed:"]
        lines.extend(f"- {error}" for error in errors)
        raise SystemExit("\n".join(lines))

    checked_items += len(raw)
    return EnvCheckResult(rendered_paths=rendered_paths, checked_items=checked_items)


def _validate_schema(raw: dict) -> list[str]:
    errors: list[str] = []
    for target in raw:
        if target not in SCHEMA_TARGETS:
            errors.append(f"config/env.schema.toml has unsupported top-level section `{target}`")

    for target in SCHEMA_TARGETS:
        section = raw.get(target)
        if not isinstance(section, dict):
            errors.append(f"config/env.schema.toml missing section `{target}`")
            continue
        for name, meta in section.items():
            if not ENV_NAME_PATTERN.fullmatch(name):
                errors.append(f"{target}.{name} is not an uppercase environment variable name")
            if not isinstance(meta, dict):
                errors.append(f"{target}.{name} must be a TOML table")
                continue

            unknown_keys = set(meta) - SCHEMA_META_KEYS
            for key in sorted(unknown_keys):
                errors.append(f"{target}.{name} has unsupported attribute `{key}`")

            for key in ("required", "secret"):
                if key not in meta:
                    errors.append(f"{target}.{name} missing required schema attribute `{key}`")
                elif not isinstance(meta[key], bool):
                    errors.append(f"{target}.{name}.{key} must be boolean")
            if "local_only" in meta and not isinstance(meta["local_only"], bool):
                errors.append(f"{target}.{name}.local_only must be boolean")

            description = meta.get("description")
            if not isinstance(description, str) or not description.strip():
                errors.append(f"{target}.{name}.description must be a non-empty string")

            for key in ("default", "example"):
                if key in meta and not isinstance(meta[key], str):
                    errors.append(f"{target}.{name}.{key} must be string when present")

            required = bool(meta.get("required", False))
            secret = bool(meta.get("secret", False))
            local_only = bool(meta.get("local_only", False))
            default = str(meta.get("default", ""))
            example = str(meta.get("example", ""))
            if secret and default:
                errors.append(f"{target}.{name} is secret and must not declare a default value")
            if required and not (secret or local_only or default or example):
                errors.append(
                    f"{target}.{name} is required and should provide example "
                    "or be secret/local-only"
                )
    return errors


def _schema_names(items: list[EnvVar], target: str | None = None) -> set[str]:
    return {item.name for item in items if target is None or item.target == target}


def _backend_settings_aliases() -> tuple[dict[str, tuple[str, ...]], list[str]]:
    tree = ast.parse(BACKEND_SETTINGS_PATH.read_text(encoding="utf-8"))
    settings_class = None
    for node in tree.body:
        if isinstance(node, ast.ClassDef) and node.name == "Settings":
            settings_class = node
            break
    if settings_class is None:
        return {}, ["backend Settings class was not found"]

    aliases: dict[str, tuple[str, ...]] = {}
    errors: list[str] = []
    for node in settings_class.body:
        if not isinstance(node, ast.AnnAssign) or not isinstance(node.target, ast.Name):
            continue
        if _is_class_var_annotation(node.annotation):
            continue
        field_name = node.target.id
        value = node.value
        if not isinstance(value, ast.Call) or _call_name(value.func) != "Field":
            errors.append(f"Settings.{field_name} must use Field(validation_alias=...)")
            continue
        env_aliases = _field_validation_aliases(value)
        if not env_aliases:
            errors.append(f"Settings.{field_name} is missing validation_alias")
            continue
        aliases[field_name] = env_aliases
    return aliases, errors


def _is_class_var_annotation(node: ast.expr) -> bool:
    if isinstance(node, ast.Name):
        return node.id == "ClassVar"
    if isinstance(node, ast.Subscript):
        return _is_class_var_annotation(node.value)
    if isinstance(node, ast.Attribute):
        return node.attr == "ClassVar"
    return False


def _call_name(node: ast.expr) -> str:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return node.attr
    return ""


def _field_validation_aliases(node: ast.Call) -> tuple[str, ...]:
    for keyword in node.keywords:
        if keyword.arg != "validation_alias":
            continue
        return _literal_aliases(keyword.value)
    return ()


def _literal_aliases(node: ast.expr) -> tuple[str, ...]:
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return (node.value,)
    if isinstance(node, ast.Call) and _call_name(node.func) == "AliasChoices":
        values = []
        for arg in node.args:
            if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
                values.append(arg.value)
        return tuple(values)
    return ()


def _validate_backend_settings(items: list[EnvVar]) -> tuple[list[str], int]:
    errors: list[str] = []
    schema_backend = _schema_names(items, "backend")
    aliases, alias_errors = _backend_settings_aliases()
    errors.extend(alias_errors)
    for field_name, env_names in aliases.items():
        for env_name in env_names:
            if env_name not in schema_backend:
                errors.append(
                    f"Settings.{field_name} uses `{env_name}`, "
                    "but it is missing from backend schema"
                )
            if not ENV_NAME_PATTERN.fullmatch(env_name):
                errors.append(f"Settings.{field_name} alias `{env_name}` is not uppercase")
    return errors, len(aliases)


def _validate_manager_env_names(items: list[EnvVar]) -> tuple[list[str], int]:
    schema_names = _schema_names(items)
    allowed = schema_names | LOCAL_MANAGER_ENV_NAMES
    names = set(ENV_ASSIGNMENT_PATTERN.findall(MANAGER_CONFIG_PATH.read_text(encoding="utf-8")))
    errors = [
        f"scripts/manager/config.py renders `{name}`, "
        "but it is not in env schema or local allowlist"
        for name in sorted(names - allowed)
    ]
    return errors, len(names)


def _validate_frontend_env_names(items: list[EnvVar]) -> tuple[list[str], int]:
    errors: list[str] = []
    frontend_schema = _schema_names(items, "frontend")

    static_names = set(
        TEMPLATE_ENV_PATTERN.findall(
            FRONTEND_STATIC_SERVER_TEMPLATE.read_text(encoding="utf-8")
        )
    )
    for name in sorted(static_names - frontend_schema):
        errors.append(
            f"frontend static server template uses `{name}`, but it is missing from frontend schema"
        )

    gateway_names = set(
        TEMPLATE_ENV_PATTERN.findall(LOCAL_GATEWAY_TEMPLATE.read_text(encoding="utf-8"))
    )
    for name in sorted(gateway_names - LOCAL_GATEWAY_ENV_NAMES):
        errors.append(f"local gateway template uses unsupported env `{name}`")

    node_names = _frontend_declared_node_env_names()
    for name in sorted(node_names - FRONTEND_NODE_LOCAL_ENV_NAMES):
        errors.append(f"frontend Node-side env key `{name}` is not in the local allowlist")

    for path in FRONTEND_NODE_ENTRYPOINTS:
        direct_names = set(DIRECT_PROCESS_ENV_PATTERN.findall(path.read_text(encoding="utf-8")))
        for name in sorted(direct_names):
            errors.append(
                f"{path.relative_to(ROOT)} reads process.env.{name} directly; "
                "use frontend/config env helpers"
            )

    return errors, len(static_names) + len(gateway_names) + len(node_names)


def _frontend_declared_node_env_names() -> set[str]:
    if not FRONTEND_NODE_CONFIG_DIR.exists():
        return set()
    names: set[str] = set()
    for path in FRONTEND_NODE_CONFIG_DIR.glob("*.ts"):
        content = path.read_text(encoding="utf-8")
        for value in QUOTED_ENV_NAME_PATTERN.findall(content):
            if LOCAL_ENV_NAME_PATTERN.fullmatch(value) and (
                value.isupper() or value == "no_proxy"
            ):
                names.add(value)
    return names


def _validate_rendered_artifacts(
    items: list[EnvVar], rendered_paths: list[Path]
) -> tuple[list[str], int]:
    errors: list[str] = []
    by_path = {path.name: path for path in rendered_paths}
    checks = 0
    for target in SCHEMA_TARGETS:
        path = ROOT / target / ".env.example"
        expected = _schema_names(items, target)
        actual = _env_example_names(path)
        checks += len(actual)
        if actual != expected:
            errors.append(
                f"{path.relative_to(ROOT)} is inconsistent with schema: "
                f"missing={sorted(expected - actual)}, extra={sorted(actual - expected)}"
            )
    ops_doc = ROOT / "docs" / "运维环境变量清单.md"
    if "运维环境变量清单.md" in by_path or ops_doc.exists():
        content = ops_doc.read_text(encoding="utf-8")
        for item in items:
            if not item.local_only and f"`{item.name}`" not in content:
                errors.append(f"{ops_doc.relative_to(ROOT)} missing `{item.name}`")
                checks += 1
    return errors, checks


def _env_example_names(path: Path) -> set[str]:
    names: set[str] = set()
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        name = line.split("=", 1)[0].strip()
        if name:
            names.add(name)
    return names
