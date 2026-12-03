"""Tiny resilient JSON HTTP helper: timeouts, retries with backoff, injectable for tests."""
from __future__ import annotations
import json
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Callable, Mapping, Optional

RETRY_STATUS = {429, 500, 502, 503, 504}


class HttpFailure(RuntimeError):
    pass


def http_json(url: str, *, method: str = "GET", params: Optional[Mapping[str, Any]] = None,
              json_body: Optional[Any] = None, form: Optional[Mapping[str, str]] = None,
              headers: Optional[Mapping[str, str]] = None, timeout: float = 15.0,
              retries: int = 3, backoff: float = 0.5,
              opener: Callable = urllib.request.urlopen,
              sleep: Callable[[float], None] = time.sleep) -> Any:
    if params:
        url = f"{url}?{urllib.parse.urlencode(params, doseq=True)}"
    data = None
    hdrs = dict(headers or {})
    if json_body is not None:
        data = json.dumps(json_body).encode()
        hdrs.setdefault("Content-Type", "application/json")
    elif form is not None:
        data = urllib.parse.urlencode(form).encode()
        hdrs.setdefault("Content-Type", "application/x-www-form-urlencoded")
    last: Optional[Exception] = None
    for attempt in range(retries + 1):
        try:
            req = urllib.request.Request(url, data=data, method=method, headers=hdrs)
            with opener(req, timeout=timeout) as resp:
                return json.loads(resp.read().decode())
        except urllib.error.HTTPError as e:
            last = e
            if e.code not in RETRY_STATUS:
                raise HttpFailure(f"HTTP {e.code} for {url}") from e
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            last = e
        if attempt < retries:
            sleep(backoff * (2 ** attempt))
    raise HttpFailure(f"gave up after {retries + 1} attempts: {last}")
