from __future__ import annotations

import argparse
import json
import os
import sys
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


def _get_json(url: str, timeout: float) -> dict:
    request = Request(url, headers={"Accept": "application/json"})
    with urlopen(request, timeout=timeout) as response:
        raw = response.read().decode("utf-8")
    payload = json.loads(raw)
    if not isinstance(payload, dict):
        raise RuntimeError(f"{url} returned non-object JSON")
    return payload


def _api_data(payload: dict, url: str) -> dict:
    if payload.get("code") != "OK":
        raise RuntimeError(f"{url} returned business code {payload.get('code')}")
    data = payload.get("data")
    if not isinstance(data, dict):
        raise RuntimeError(f"{url} returned invalid data")
    return data


def run(
    base_url: str,
    timeout: float,
    *,
    service_only: bool = False,
    dependencies_only: bool = False,
) -> int:
    base_url = base_url.rstrip("/")
    checks = []
    if not dependencies_only:
        checks.append(("service", f"{base_url}/api/health"))
    if not service_only:
        checks.append(("dependencies", f"{base_url}/api/health/dependencies"))
    failed: list[str] = []
    for name, url in checks:
        try:
            data = _api_data(_get_json(url, timeout), url)
            status = data.get("status")
            if status not in {"ok", "healthy"}:
                raise RuntimeError(f"{url} returned unhealthy status {status}")
            print(f"[external] {name}: PASS {url}")
            if name == "dependencies":
                for dependency_name, item in sorted(data.get("items", {}).items()):
                    print(
                        "[external] "
                        f"  {dependency_name}: {item.get('status')} "
                        f"provider={item.get('provider', '-')}"
                    )
        except (HTTPError, URLError, TimeoutError, json.JSONDecodeError, RuntimeError) as exc:
            failed.append(f"{name}: {exc}")
            print(f"[external] {name}: FAIL {url} ({exc})")
    if failed:
        print("[external] overall: FAIL")
        return 1
    print("[external] overall: PASS")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Scene Map external connectivity check")
    parser.add_argument("--base-url", default=os.getenv("PW_BASE_URL") or os.getenv("APP_PUBLIC_BASE_URL"))
    parser.add_argument("--timeout", type=float, default=10.0)
    parser.add_argument("--service-only", action="store_true")
    parser.add_argument("--dependencies-only", action="store_true")
    args = parser.parse_args()
    if args.service_only and args.dependencies_only:
        print("[external] --service-only and --dependencies-only are mutually exclusive", file=sys.stderr)
        return 2
    if not args.base_url:
        print("[external] missing --base-url or APP_PUBLIC_BASE_URL", file=sys.stderr)
        return 2
    return run(
        args.base_url,
        args.timeout,
        service_only=args.service_only,
        dependencies_only=args.dependencies_only,
    )


if __name__ == "__main__":
    raise SystemExit(main())
