"""Sentinel-2 L2A discovery via Element 84 Earth Search (STAC).
Endpoint https://earth-search.aws.element84.com/v1 and collection id
'sentinel-2-l2a' confirmed in public docs (Nov 2026). Asset key names
(red, nir, scl) follow Earth Search v1 conventions: confirm on a real item."""
from __future__ import annotations
from typing import Any, Sequence

from .http import http_json

BASE = "https://earth-search.aws.element84.com/v1"


def search_scenes(bbox: Sequence[float], start: str, end: str, max_cloud: float = 40.0,
                  limit: int = 20, base_url: str = BASE, **kw) -> list[dict]:
    body = {"collections": ["sentinel-2-l2a"], "bbox": list(bbox),
            "datetime": f"{start}T00:00:00Z/{end}T23:59:59Z", "limit": limit,
            "query": {"eo:cloud_cover": {"lt": max_cloud}},
            "sortby": [{"field": "properties.datetime", "direction": "desc"}]}
    data = http_json(f"{base_url}/search", method="POST", json_body=body, **kw)
    return parse_items(data)


def parse_items(data: dict[str, Any]) -> list[dict]:
    out = []
    for it in data.get("features", []):
        assets = it.get("assets", {})
        out.append({"id": it["id"], "datetime": it["properties"]["datetime"],
                    "cloud_cover": it["properties"].get("eo:cloud_cover"),
                    "red": assets.get("red", {}).get("href"),
                    "nir": assets.get("nir", {}).get("href"),
                    "scl": assets.get("scl", {}).get("href")})
    return out
