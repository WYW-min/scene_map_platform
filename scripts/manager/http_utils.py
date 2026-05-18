from __future__ import annotations

from urllib.error import URLError
from urllib.request import urlopen


def check_url(url: str, timeout: float = 3.0) -> bool:
    try:
        with urlopen(url, timeout=timeout) as resp:
            return 200 <= resp.status < 500
    except (TimeoutError, URLError):
        return False
