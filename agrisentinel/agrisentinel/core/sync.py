"""Offline-first merge: per-field last-writer-wins with conflict reporting."""
from __future__ import annotations
from typing import Any, Mapping


def merge_records(server: Mapping[str, Any], client: Mapping[str, Any],
                  server_ts: Mapping[str, float], client_ts: Mapping[str, float],
                  last_sync: float) -> tuple[dict, dict, list[dict]]:
    """Returns (merged_values, merged_timestamps, conflicts).
    Newer timestamp wins per field; ties go to the server.
    A conflict = both sides changed the field since last_sync to different values."""
    merged, ts, conflicts = {}, {}, []
    for k in set(server) | set(client):
        sv, cv = server.get(k), client.get(k)
        st, ct = server_ts.get(k, 0.0), client_ts.get(k, 0.0)
        if k not in client:
            merged[k], ts[k] = sv, st
        elif k not in server:
            merged[k], ts[k] = cv, ct
        else:
            if sv != cv and st > last_sync and ct > last_sync:
                conflicts.append({"field": k, "server": sv, "client": cv,
                                  "winner": "client" if ct > st else "server"})
            if ct > st:
                merged[k], ts[k] = cv, ct
            else:
                merged[k], ts[k] = sv, st
    return merged, ts, conflicts
