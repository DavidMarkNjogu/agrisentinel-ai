"""Africa's Talking SMS client.
Endpoints/field names written from memory of the public docs and NOT live-tested
here (no network, no credentials): verify against the current Africa's Talking docs.
Pricing sources conflicted (KES ~0.4-0.8 vs USD ~0.04-0.06 per SMS): get a quote."""
from __future__ import annotations
import re
from typing import Sequence

from .http import http_json

PROD = "https://api.africastalking.com/version1/messaging"
SANDBOX = "https://api.sandbox.africastalking.com/version1/messaging"
KE_PHONE = re.compile(r"^\+254(7|1)\d{8}$")


def normalise_ke_number(raw: str) -> str:
    s = re.sub(r"[\s\-()]", "", raw)
    if s.startswith("0") and len(s) == 10:
        s = "+254" + s[1:]
    elif s.startswith("254"):
        s = "+" + s
    if not KE_PHONE.match(s):
        raise ValueError("not a valid Kenyan mobile number")
    return s


class SmsClient:
    def __init__(self, username: str, api_key: str, sender_id: str | None = None,
                 sandbox: bool = True, **http_kw):
        self.username, self.api_key, self.sender_id = username, api_key, sender_id
        self.url = SANDBOX if sandbox else PROD
        self.http_kw = http_kw

    def send(self, numbers: Sequence[str], message: str) -> list[dict]:
        to = ",".join(normalise_ke_number(n) for n in numbers)
        form = {"username": self.username, "to": to, "message": message}
        if self.sender_id:
            form["from"] = self.sender_id
        resp = http_json(self.url, method="POST", form=form,
                         headers={"apiKey": self.api_key, "Accept": "application/json"},
                         retries=0, **self.http_kw)   # NO blind retry: could double-send
        recips = resp.get("SMSMessageData", {}).get("Recipients", [])
        return [{"number": r.get("number"), "status": r.get("status"),
                 "code": r.get("statusCode"), "cost": r.get("cost")} for r in recips]
