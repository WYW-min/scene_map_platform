from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[5]
SCHEMA_PATH = ROOT / "config" / "bootstrap.env.schema.toml"
BACKEND_SETTINGS_PATH = ROOT / "backend" / "app" / "core" / "config.py"
BACKEND_CONFIG_ADAPTER_PATH = ROOT / "backend" / "app" / "adapters" / "config" / "__init__.py"
MANAGER_CONFIG_PATH = ROOT / "scripts" / "manager" / "config" / "__init__.py"
FRONTEND_STATIC_SERVER_CONFIG = ROOT / "frontend" / "static-server" / "default.conf"
LOCAL_GATEWAY_TEMPLATE = ROOT / "docker" / "nginx" / "gateway.conf.template"
FRONTEND_NODE_CONFIG_DIR = ROOT / "frontend" / "config"
FRONTEND_NODE_ENTRYPOINTS = (
    ROOT / "frontend" / "vite.config.ts",
    ROOT / "frontend" / "playwright.config.ts",
)
