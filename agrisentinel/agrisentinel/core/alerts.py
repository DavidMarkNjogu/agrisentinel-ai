"""Alert decision logic: hysteresis, cooldown, quiet hours, SMS formatting."""
from __future__ import annotations
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta
from typing import Optional

from .risk import LEVELS

SEND_FROM = "HIGH"   # MEDIUM stays on dashboard only (policy decision)


def _rank(level: str) -> int:
    return LEVELS.index(level)


@dataclass(frozen=True)
class AlertState:
    current_level: str = "LOW"
    lower_streak: int = 0
    last_sent: tuple[tuple[str, datetime], ...] = field(default_factory=tuple)

    def last_sent_at(self, level: str) -> Optional[datetime]:
        for lv, ts in self.last_sent:
            if lv == level:
                return ts
        return None


def decide(state: AlertState, new_level: str, now: datetime,
           cooldown_h: int = 24, deescalate_after: int = 2) -> tuple[AlertState, str]:
    """Return (new_state, action) with action in
    {'send','suppress_cooldown','none','deescalated','holding'}."""
    if new_level not in LEVELS:
        return state, "none"          # UNKNOWN / INSUFFICIENT_DATA never alert
    cur, new = _rank(state.current_level), _rank(new_level)
    if new > cur:
        st = replace(state, current_level=new_level, lower_streak=0)
        if new < _rank(SEND_FROM):
            return st, "none"
        last = state.last_sent_at(new_level)
        if last and now - last < timedelta(hours=cooldown_h):
            return st, "suppress_cooldown"
        sent = tuple((lv, ts) for lv, ts in state.last_sent if lv != new_level) + ((new_level, now),)
        return replace(st, last_sent=sent), "send"
    if new < cur:
        streak = state.lower_streak + 1
        if streak >= deescalate_after:
            return replace(state, current_level=new_level, lower_streak=0), "deescalated"
        return replace(state, lower_streak=streak), "holding"
    return replace(state, lower_streak=0), "none"


def in_quiet_hours(local_now: datetime, start_hour: int = 21, end_hour: int = 6) -> bool:
    h = local_now.hour
    return h >= start_hour or h < end_hour


GSM_SAFE = {"\u2019": "'", "\u2018": "'", "\u201c": '"', "\u201d": '"', "\u2013": "-", "\u2014": "-"}


def to_gsm_ascii(text: str) -> str:
    for k, v in GSM_SAFE.items():
        text = text.replace(k, v)
    return text.encode("ascii", "replace").decode("ascii")


def format_sms(level: str, hazard: str, action_text: str, limit: int = 160) -> str:
    """Single-segment SMS (<=160 GSM-7 chars). Truncates the action at a word boundary."""
    head = to_gsm_ascii(f"AgriSentinel: {level} {hazard.replace('_', ' ')} risk on your maize. ")
    tail = " Reply HELP."
    room = limit - len(head) - len(tail)
    body = to_gsm_ascii(action_text).strip()
    if len(body) > room:
        body = body[:max(0, room - 1)].rsplit(" ", 1)[0].rstrip(",;:. ") + "."
    msg = head + body + tail
    assert len(msg) <= limit, "SMS exceeds limit"
    return msg
