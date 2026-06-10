from __future__ import annotations

from collections.abc import Mapping
from time import time
from typing import Any
from urllib.parse import urlsplit

from app.adapters.auth.resource_catalog import API_RESOURCES, MENU_CODE_BY_ROUTE
from app.core.exceptions import SceneMapError
from app.core.session_store import SessionSnapshot


def normalize_http_method(method: object) -> str:
    return str(method or "").strip().upper()


def normalize_route_path(route: object) -> str:
    raw = str(route or "").strip()
    if not raw:
        return ""
    if "://" in raw:
        raw = urlsplit(raw).path
    if not raw.startswith("/"):
        raw = f"/{raw}"
    if len(raw) > 1:
        raw = raw.rstrip("/")
    return raw


def api_route_aliases(route: object) -> list[str]:
    return [
        normalized
        for normalized in (
            normalize_route_path(part)
            for part in str(route or "").split(",")
        )
        if normalized
    ]


API_KEY_BY_METHOD_ROUTE = {
    (normalize_http_method(item["method"]), route): key
    for key, item in API_RESOURCES.items()
    for route in api_route_aliases(item["route"])
}


def unwrap_iam_response(payload: Any, *, endpoint: str) -> Any:
    if not isinstance(payload, Mapping):
        return payload
    if "code" not in payload and "status" not in payload:
        return payload
    code = payload.get("code")
    status = payload.get("status")
    normalized_status = str(status).lower() if status is not None else None
    if code not in (0, "0", None) or normalized_status not in ("ok", "success", None):
        message = payload.get("msg") or payload.get("message") or "认证中心接口返回失败"
        raise SceneMapError(
            "AUTH_CENTER_ERROR",
            f"{endpoint} 调用失败：{message}",
            status_code=502,
        )
    return payload.get("data")


def _is_enabled(item: Mapping[str, Any]) -> bool:
    return item.get("status", True) is not False


def _dict_items(items: Any) -> list[dict]:
    if not isinstance(items, list):
        return []
    return [dict(item) for item in items if isinstance(item, Mapping) and _is_enabled(item)]


def normalize_user_resource(user: Any) -> dict:
    if not isinstance(user, Mapping):
        return {}
    result = dict(user)
    uid = result.get("uid") or result.get("user_uid") or result.get("user_id")
    if uid:
        result.setdefault("uid", uid)
        result.setdefault("user_id", uid)
    return result


def normalize_department_names(value: Any) -> list[str]:
    if isinstance(value, list):
        return [str(item).strip() for item in value if str(item).strip()]
    if value is None:
        return []
    text = str(value).strip()
    return [text] if text else []


def normalize_application_user_resource(item: Mapping[str, Any], *, provider: str) -> dict:
    external_uid = str(
        item.get("uid")
        or item.get("user_uid")
        or item.get("user_id")
        or item.get("id")
        or item.get("name")
        or ""
    ).strip()
    username = str(item.get("name") or item.get("username") or item.get("phone") or "").strip()
    display_name = str(
        item.get("display_name")
        or item.get("real_name")
        or item.get("nick_name")
        or username
        or external_uid
    ).strip()
    return {
        "provider": provider,
        "external_uid": external_uid,
        "username": username,
        "display_name": display_name,
        "title": str(item.get("title") or "").strip(),
        "department_name": normalize_department_names(item.get("department_name")),
        "avatar": str(item.get("avatar") or "").strip(),
        "email": str(item.get("email") or "").strip(),
        "phone": str(item.get("phone") or "").strip(),
        "dingtalk_id": str(item.get("dingtalk_id") or "").strip(),
        "beisen_user_id": str(item.get("beisen_user_id") or "").strip(),
        "beisen_job_number": str(item.get("beisen_job_number") or "").strip(),
    }


def normalize_application_user_resources(users: Any, *, provider: str) -> list[dict]:
    result: list[dict] = []
    for item in _dict_items(users):
        normalized = normalize_application_user_resource(item, provider=provider)
        if normalized["external_uid"] and normalized["display_name"]:
            result.append(normalized)
    return result


def infer_internal_role_code(item: Mapping[str, Any]) -> str:
    values = [
        str(item.get(key) or "").strip()
        for key in ("code", "role_code", "uid", "name", "role_name", "title")
    ]
    for value in values:
        if not value:
            continue
        normalized = value.lower().replace("-", "_")
        if normalized in {"general", "scene_map.general", "role.scene_map.general"}:
            return "general"
        if normalized.endswith((".general", "_general")) or "通用" in value:
            return "general"
        if normalized in {"operator", "scene_map.operator", "role.scene_map.operator"}:
            return "operator"
        if normalized.endswith((".operator", "_operator")) or "运营" in value:
            return "operator"
        if normalized in {"admin", "administrator", "scene_map.admin", "role.scene_map.admin"}:
            return "admin"
        if normalized.endswith((".admin", "_admin")) or "管理员" in value:
            return "admin"
    return ""


def normalize_role_resource(item: Mapping[str, Any]) -> dict:
    result = dict(item)
    raw_code = str(result.get("code") or "").strip()
    internal_code = infer_internal_role_code(result)
    if internal_code:
        if raw_code and raw_code != internal_code:
            result.setdefault("raw_code", raw_code)
        result["code"] = internal_code
    elif raw_code:
        result["code"] = raw_code
    return result


def normalize_role_resources(roles: Any) -> list[dict]:
    return [normalize_role_resource(item) for item in _dict_items(roles)]


def normalize_menu_resource(item: Mapping[str, Any]) -> dict:
    result = dict(item)
    route = normalize_route_path(result.get("route"))
    if route:
        result["route"] = route
    code = result.get("code")
    uid = str(result.get("uid") or "")
    if not code and uid.startswith("menu."):
        code = uid
    if not code and route:
        code = MENU_CODE_BY_ROUTE.get(route)
    if code:
        result["code"] = code
    return result


def normalize_menu_resources(menus: Any) -> list[dict]:
    return [normalize_menu_resource(item) for item in _dict_items(menus)]


def normalize_button_resources(buttons: Any) -> list[dict]:
    result = _dict_items(buttons)
    for item in result:
        if "uid" not in item and item.get("code"):
            item["uid"] = item["code"]
    return result


def extract_api_items(data: Any) -> list[dict]:
    if isinstance(data, Mapping):
        data = data.get("apis", [])
    return _dict_items(data)


def explicit_api_code(item: Mapping[str, Any]) -> str:
    for key in ("code", "resource_code", "permission_code"):
        code = str(item.get(key) or "").strip()
        if code.startswith("api."):
            return code
    uid = str(item.get("uid") or "").strip()
    if uid.startswith("api."):
        return uid
    if uid.startswith("IAM-api."):
        return uid.removeprefix("IAM-")
    return ""


def normalize_api_resource(item: Mapping[str, Any]) -> dict:
    result = dict(item)
    method = normalize_http_method(result.get("method"))
    route = normalize_route_path(result.get("route"))
    if method:
        result["method"] = method
    if route:
        result["route"] = route
    code = explicit_api_code(result)
    if code:
        result["code"] = code
        for internal in API_RESOURCES.values():
            if internal["code"] == code:
                result.setdefault("name", internal["name"])
                return result
        return result
    api_key = API_KEY_BY_METHOD_ROUTE.get((method, route))
    if api_key is None:
        uid = str(result.get("uid") or "")
        if "code" not in result and uid.startswith("api."):
            result["code"] = uid
        return result
    internal = API_RESOURCES[api_key]
    result["code"] = internal["code"]
    result.setdefault("name", internal["name"])
    return result


def normalize_api_resources(data: Any) -> list[dict]:
    return [normalize_api_resource(item) for item in extract_api_items(data)]


def token_expires_at_epoch(token_data: Mapping[str, Any]) -> int | None:
    if token_data.get("expires_at_epoch") is not None:
        return int(token_data["expires_at_epoch"])
    expires_in = token_data.get("expires_in")
    if expires_in is None:
        return None
    return int(time()) + int(expires_in)


def build_session_snapshot(
    *,
    provider: str,
    token_data: Mapping[str, Any],
    user: Any,
    roles: Any,
    menus: Any,
    buttons: Any,
    apis: Any,
) -> SessionSnapshot:
    return SessionSnapshot(
        authenticated=True,
        user=normalize_user_resource(user),
        roles=normalize_role_resources(roles),
        menus=normalize_menu_resources(menus),
        buttons=normalize_button_resources(buttons),
        apis=normalize_api_resources(apis),
        provider=provider,
        access_token=token_data.get("access_token"),
        refresh_token=token_data.get("refresh_token"),
        expires_at_epoch=token_expires_at_epoch(token_data),
    )
