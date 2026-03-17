"""Data normalization for clients and tenant data (email, phone, timezone)."""
import re
from zoneinfo import ZoneInfo


def normalize_email(value: str | None) -> str | None:
    """Lowercase and strip; return None for empty."""
    if value is None:
        return None
    s = value.strip().lower()
    return s if s else None


def normalize_phone(value: str | None) -> str | None:
    """Strip and remove common separators (spaces, dashes, dots, parens). Preserve + prefix for E.164."""
    if value is None:
        return None
    s = value.strip()
    if not s:
        return None
    # Keep leading + for intl
    prefix = "+" if s.startswith("+") else ""
    digits = re.sub(r"[\s\-\.\(\)]", "", s)
    if prefix and digits.startswith("+"):
        digits = digits[1:]
    return prefix + digits if digits else None


def validate_timezone(tz: str | None) -> str | None:
    """Return validated timezone string (IANA) or None. Raises ValueError if invalid and non-empty."""
    if tz is None or not tz.strip():
        return None
    s = tz.strip()
    try:
        ZoneInfo(s)
        return s
    except Exception:
        raise ValueError(f"Invalid timezone: {s}")
