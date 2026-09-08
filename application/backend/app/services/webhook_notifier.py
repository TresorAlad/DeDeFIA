"""Notifications webhook signees HMAC."""

from __future__ import annotations

import hashlib
import hmac
import json
import urllib.request
from typing import Any


def send_audit_webhook(
    url: str,
    secret: str | None,
    payload: dict[str, Any],
) -> bool:
    if not url:
        return False
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    headers = {"Content-Type": "application/json"}
    if secret:
        signature = hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()
        headers["X-DeDeFIA-Signature"] = signature
    request = urllib.request.Request(url, data=body, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(request, timeout=10):
            return True
    except Exception:
        return False
