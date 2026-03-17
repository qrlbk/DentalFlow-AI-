"""PII masking for logs and responses (compliance)."""
import re
from typing import Any


PII_KEYS = frozenset({"email", "phone", "full_name", "password", "password_hash"})


def mask_email(s: str | None) -> str:
    if not s or "@" not in s:
        return "***"
    local, _, domain = s.partition("@")
    if len(local) <= 2:
        m = "**"
    else:
        m = local[0] + "*" * (len(local) - 2) + local[-1]
    return f"{m}@{domain}"


def mask_phone(s: str | None) -> str:
    if not s:
        return "***"
    digits = re.sub(r"\D", "", s)
    if len(digits) < 4:
        return "***"
    return "*" * (len(digits) - 4) + digits[-4:]


def mask_value(key: str, value: Any) -> Any:
    if value is None or key not in PII_KEYS:
        return value
    s = str(value).strip()
    if not s:
        return value
    if "email" in key.lower() or key == "email":
        return mask_email(s)
    if "phone" in key.lower() or key == "phone":
        return mask_phone(s)
    if "name" in key.lower() or key == "full_name":
        return s[0] + "***" if len(s) > 1 else "***"
    return "***"


def mask_pii_dict(d: dict[str, Any] | None) -> dict[str, Any]:
    """Return a copy with PII keys masked for logging."""
    if d is None:
        return {}
    out = {}
    for k, v in d.items():
        out[k] = mask_value(k, v) if isinstance(v, str) else v
    return out
